import {
  Body,
  Controller,
  Get,
  HttpCode,
  HttpException,
  Inject,
  Post,
  Put,
  Req,
  Res,
  UseGuards,
} from "@nestjs/common";
import { eq, and } from "drizzle-orm";
import type { Request, Response } from "express";
import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import {
  PERMISSIONS,
  type Permission,
  profileSchema,
  registerSchema,
  updateMeSchema,
  type Profile,
  type RegisterInput,
  type UpdateMeInput,
} from "@semproj/contracts";
import type { Config } from "../../config";
import { AuthGuard, RequestUser } from "../../http/auth.guard";
import { Public } from "../../http/public.decorator";
import {
  OAUTH_TX_COOKIE,
  OAUTH_TX_MINUTES,
  SESSION_COOKIE,
  sessionCookieOptions,
} from "../../http/cookies";
import { CsrfGuard, assertSameOrigin } from "../../http/csrf.guard";
import { ZodValidationPipe } from "../../http/zod-validation.pipe";
import { CurrentUser } from "../../http/current-user.decorator";
import { OidcService, OAuthTransaction } from "./oidc.service";
import { SessionService } from "./session.service";
import * as schema from "../../database/schema";

@Controller("api/auth")
export class AuthController {
  constructor(
    private readonly oidc: OidcService,
    private readonly sessions: SessionService,
    @Inject("DB")
    private readonly db: ReturnType<typeof import("drizzle-orm/node-postgres").drizzle>,
    @Inject("CONFIG") private readonly config: Config,
  ) {}

  // Starts the OIDC dance. The transaction (verifier/state/nonce) travels in a
  // short-lived HttpOnly cookie bound to this browser; nothing else is honored.
  @Get("sign-in")
  @Public()
  async signIn(@Req() request: Request, @Res() response: Response) {
    const transaction: OAuthTransaction = {
      verifier: randomBytes(32).toString("base64url"),
      state: randomBytes(16).toString("base64url"),
      nonce: randomBytes(16).toString("base64url"),
      createdAt: Date.now(),
    };
    const redirectUri = `${this.config.API_PUBLIC_ORIGIN}/api/auth/callback`;
    const url = await this.oidc.authorizationUrl(transaction, redirectUri);
    response.cookie(OAUTH_TX_COOKIE, signTx(transaction, this.config.SESSION_SECRET), {
      ...sessionCookieOptions(this.config.NODE_ENV === "production"),
      maxAge: OAUTH_TX_MINUTES * 60 * 1000,
    });
    response.redirect(url.toString());
  }

  @Get("callback")
  @Public()
  async callback(@Req() request: Request, @Res() response: Response) {
    const raw = request.cookies?.[OAUTH_TX_COOKIE];
    response.clearCookie(OAUTH_TX_COOKIE);
    const transaction = raw ? verifyTx(raw, this.config.SESSION_SECRET) : null;
    if (!transaction) {
      throw new HttpException(
        { code: "OAUTH_TX", message: "Sign-in transaction expired, try again" },
        400,
      );
    }
    const redirectUri = `${this.config.API_PUBLIC_ORIGIN}/api/auth/callback`;
    const identity = await this.oidc.exchange(
      new URL(request.url, this.config.API_PUBLIC_ORIGIN),
      transaction,
      redirectUri,
    );

    // OIDC proves (issuer, subject); email is display data, not an authorization key.
    const issuer = this.config.OIDC_ISSUER;
    const found = await this.db
      .select()
      .from(schema.users)
      .where(
        and(eq(schema.users.oidcIssuer, issuer), eq(schema.users.oidcSubject, identity.subject)),
      )
      .limit(1);
    let user = found[0];
    // Only the accounts the operator allows may sign in (production: set the domains).
    const domains = (this.config.AUTH_ALLOWED_EMAIL_DOMAINS ?? "")
      .split(",")
      .map((d) => d.trim().toLowerCase())
      .filter(Boolean);
    if (domains.length > 0) {
      const domain = identity.email.split("@")[1]?.toLowerCase() ?? "";
      if (!domains.includes(domain) || !identity.emailVerified) {
        throw new HttpException(
          { code: "DOMAIN_NOT_ALLOWED", message: "This account is not allowed to sign in" },
          403,
        );
      }
    }
    if (!user && identity.emailVerified) {
      // An administrator may have created the account by email before the first sign-in: it
      // holds the email as a placeholder subject. The provider vouches for the email, so bind
      // the account to the real subject once; from then on the subject is the key.
      const placeholder = await this.db
        .select()
        .from(schema.users)
        .where(
          and(eq(schema.users.oidcIssuer, issuer), eq(schema.users.oidcSubject, identity.email)),
        )
        .limit(1);
      if (placeholder[0]) {
        await this.db
          .update(schema.users)
          .set({ oidcSubject: identity.subject })
          .where(eq(schema.users.id, placeholder[0].id));
        user = { ...placeholder[0], oidcSubject: identity.subject };
      }
    }
    if (!user) {
      // A new account starts with the permissions the operator configured (default: the editor).
      const starting = this.config.AUTH_NEW_ACCOUNT_PERMISSIONS.split(",")
        .map((p) => p.trim())
        .filter((p): p is Permission => (PERMISSIONS as readonly string[]).includes(p));
      user = await this.db.transaction(async (tx) => {
        const inserted = await tx
          .insert(schema.users)
          .values({
            oidcIssuer: issuer,
            oidcSubject: identity.subject,
            email: identity.email,
            displayName: identity.name,
          })
          .returning();
        const created = inserted[0]!;
        for (const permission of starting) {
          await tx.insert(schema.userPermissions).values({ userId: created.id, permission });
        }
        return created;
      });
    }
    if (user.isDisabled) {
      throw new HttpException(
        { code: "ACCOUNT_DISABLED", message: "This account is disabled" },
        403,
      );
    }

    const { token, csrfToken } = await this.sessions.create(user.id, identity.idToken);
    response.cookie(SESSION_COOKIE, token, {
      ...sessionCookieOptions(this.config.NODE_ENV === "production"),
      maxAge: 8 * 3600 * 1000,
    });
    // Always the configured origin; no return URL from the request is honored.
    response.redirect(this.config.API_PUBLIC_ORIGIN + "/");
  }

  // What the sign-in page may offer. Public: it is read before anybody is signed in.
  @Get("options")
  @Public()
  options() {
    return { selfRegister: this.selfRegister() };
  }

  private selfRegister(): boolean {
    return this.config.AUTH_SELF_REGISTER !== "false" && this.config.NODE_ENV !== "production";
  }

  // Self-registration from the landing page: the account exists before the first
  // sign-in and can use the editor straight away (the editor permission is granted
  // here). The mock provider's subject is the email, so this pre-provisioning
  // matches the identity the provider will assert; a real IdP must register by its
  // real subject.
  @Post("register")
  @Public()
  @HttpCode(201)
  async register(@Body(new ZodValidationPipe(registerSchema)) body: RegisterInput) {
    // The form only makes sense with the mock provider (subject = email). With a real provider,
    // accounts appear at the first sign-in, so the endpoint stays shut.
    if (!this.selfRegister()) {
      throw new HttpException(
        { code: "REGISTER_DISABLED", message: "Accounts are created when you sign in" },
        403,
      );
    }
    const created = await this.db.transaction(async (tx) => {
      const inserted = await tx
        .insert(schema.users)
        .values({
          oidcIssuer: this.config.OIDC_ISSUER,
          oidcSubject: body.email,
          email: body.email,
          displayName: body.displayName,
        })
        .onConflictDoNothing({ target: schema.users.email })
        .returning({ id: schema.users.id });
      const row = inserted[0];
      if (row)
        await tx.insert(schema.userPermissions).values({ userId: row.id, permission: "editor" });
      return row;
    });
    if (!created) {
      throw new HttpException(
        { code: "ACCOUNT_EXISTS", message: "That email already has an account" },
        409,
      );
    }
    return { ok: true };
  }

  // Revokes the platform session and answers with the IdP's end-session URL:
  // the browser must also sign out of the provider, or the next sign-in
  // silently re-authenticates the same identity.
  @Post("logout")
  @UseGuards(AuthGuard, CsrfGuard)
  async logout(@Req() request: Request, @Res() response: Response) {
    const token = request.cookies?.[SESSION_COOKIE];
    let idToken: string | null = null;
    if (token) idToken = await this.sessions.destroy(token);
    response.clearCookie(SESSION_COOKIE);
    const endSessionUrl = await this.oidc.endSessionUrl(idToken);
    response.json({ endSessionUrl });
  }

  // The account's own display name. Email and identity are not editable here.
  @Put("me")
  @UseGuards(AuthGuard, CsrfGuard)
  async updateMe(
    @CurrentUser() user: RequestUser,
    @Body(new ZodValidationPipe(updateMeSchema)) body: UpdateMeInput,
  ) {
    const rows = await this.db
      .update(schema.users)
      .set({ displayName: body.displayName })
      .where(eq(schema.users.id, user.id))
      .returning({ displayName: schema.users.displayName });
    return { displayName: rows[0]!.displayName };
  }

  @Get("me")
  @UseGuards(AuthGuard)
  me(@Req() request: Request) {
    const user = (request as Request & { user?: RequestUser }).user!;
    return {
      id: user.id,
      email: user.email,
      displayName: user.displayName,
      permissions: user.permissions.filter((p): p is Profile["permissions"][number] =>
        (PERMISSIONS as readonly string[]).includes(p),
      ),
      csrfToken: user.csrfToken,
    };
  }
}

function signTx(transaction: OAuthTransaction, secret: string): string {
  const payload = Buffer.from(JSON.stringify(transaction)).toString("base64url");
  const mac = createHmac("sha256", secret).update(payload).digest("base64url");
  return `${payload}.${mac}`;
}

function verifyTx(raw: string, secret: string): OAuthTransaction | null {
  const [payload, mac] = raw.split(".");
  if (!payload || !mac) return null;
  const expected = createHmac("sha256", secret).update(payload).digest("base64url");
  const a = Buffer.from(mac);
  const b = Buffer.from(expected);
  if (a.length !== b.length || !timingSafeEqual(a, b)) return null;
  try {
    const transaction = JSON.parse(
      Buffer.from(payload, "base64url").toString(),
    ) as OAuthTransaction;
    if (Date.now() - transaction.createdAt > OAUTH_TX_MINUTES * 60 * 1000) return null;
    return transaction;
  } catch {
    return null;
  }
}
