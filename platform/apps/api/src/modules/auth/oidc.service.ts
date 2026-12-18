import { Inject, Injectable } from "@nestjs/common";
import * as oidc from "openid-client";
import type { Config } from "../../config";

// OIDC with a short-lived signed transaction cookie: verifier, state and nonce
// leave the server only inside an HMAC-bound HttpOnly cookie, and the callback
// consumes it atomically. No return URL is honored from the request.
export interface OAuthTransaction {
  verifier: string;
  state: string;
  nonce: string;
  createdAt: number;
}

@Injectable()
export class OidcService {
  private configuration?: oidc.Configuration;
  private discoveryPromise?: Promise<oidc.Configuration>;

  constructor(@Inject("CONFIG") private readonly config: Config) {}

  private async conf(): Promise<oidc.Configuration> {
    if (this.configuration) return this.configuration;
    // The local mock provider speaks plain HTTP on loopback; deployed
    // environments use an HTTPS issuer where this flag changes nothing.
    this.discoveryPromise ??= oidc.discovery(
      new URL(this.config.OIDC_ISSUER),
      this.config.OIDC_CLIENT_ID,
      { client_secret: this.config.OIDC_CLIENT_SECRET },
      undefined,
      { execute: [oidc.allowInsecureRequests] },
    );
    this.configuration = await this.discoveryPromise;
    return this.configuration;
  }

  async authorizationUrl(transaction: OAuthTransaction, redirectUri: string): Promise<URL> {
    const conf = await this.conf();
    const codeChallenge = await oidc.calculatePKCECodeChallenge(transaction.verifier);
    return oidc.buildAuthorizationUrl(conf, {
      redirect_uri: redirectUri,
      scope: "openid profile email",
      state: transaction.state,
      nonce: transaction.nonce,
      code_challenge: codeChallenge,
      code_challenge_method: "S256",
      // Always re-authenticate: a surviving provider session (mock or real) must
      // never silently resume the previous account after a sign-out.
      prompt: "login",
    });
  }

  async exchange(currentUrl: URL, transaction: OAuthTransaction, redirectUri: string) {
    const conf = await this.conf();
    const tokens = await oidc.authorizationCodeGrant(conf, currentUrl, {
      pkceCodeVerifier: transaction.verifier,
      expectedState: transaction.state,
      expectedNonce: transaction.nonce,
    });
    const claims = tokens.claims();
    if (!claims?.sub) throw new Error("OIDC response has no subject");
    let email = String(claims.sub);
    let name = email;
    let emailVerified = false;
    try {
      const userinfo = await oidc.fetchUserInfo(conf, tokens.access_token, claims.sub);
      email = String(userinfo.email ?? claims.sub);
      name = String(userinfo.name ?? email);
      emailVerified = userinfo.email_verified === true;
    } catch {
      // claims-only fallback is fine for the local mock provider
    }
    return {
      subject: String(claims.sub),
      email,
      name,
      emailVerified,
      idToken: tokens.id_token ?? null,
    };
  }

  // RP-initiated logout: sending the id_token_hint lets the provider end its
  // session without asking the user to confirm again.
  async endSessionUrl(idToken: string | null): Promise<string> {
    const conf = await this.conf();
    const url = oidc.buildEndSessionUrl(conf, {
      client_id: this.config.OIDC_CLIENT_ID,
      post_logout_redirect_uri: this.config.API_PUBLIC_ORIGIN,
      ...(idToken ? { id_token_hint: idToken } : {}),
    });
    return url.toString();
  }
}
