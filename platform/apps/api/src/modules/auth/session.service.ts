import { Inject, Injectable } from "@nestjs/common";
import { and, eq, isNull } from "drizzle-orm";
import { createHash, randomBytes } from "node:crypto";
import { drizzle } from "drizzle-orm/node-postgres";
import * as schema from "../../database/schema";
import type { RequestUser } from "../../http/request-user";
import { SESSION_ABSOLUTE_HOURS, SESSION_IDLE_MINUTES } from "../../http/cookies";

const IDLE_MS = SESSION_IDLE_MINUTES * 60 * 1000;
const TOUCH_INTERVAL_MS = 60 * 1000; // last-seen updates at most once a minute

@Injectable()
export class SessionService {
  constructor(@Inject("DB") private readonly db: ReturnType<typeof drizzle>) {}

  async create(
    userId: string,
    idToken: string | null,
  ): Promise<{ token: string; csrfToken: string }> {
    const token = randomBytes(32).toString("base64url");
    const csrfToken = randomBytes(24).toString("base64url");
    const tokenHash = sha256(token);
    const absoluteExpiresAt = new Date(Date.now() + SESSION_ABSOLUTE_HOURS * 3600 * 1000);
    await this.db
      .insert(schema.sessions)
      .values({ userId, tokenHash, csrfToken, idToken, absoluteExpiresAt });
    return { token, csrfToken };
  }

  async validate(token: string): Promise<RequestUser | null> {
    const tokenHash = sha256(token);
    const rows = await this.db
      .select({ session: schema.sessions, user: schema.users })
      .from(schema.sessions)
      .innerJoin(schema.users, eq(schema.sessions.userId, schema.users.id))
      .where(and(eq(schema.sessions.tokenHash, tokenHash), isNull(schema.sessions.revokedAt)))
      .limit(1);
    const row = rows[0];
    if (!row) return null;
    const now = Date.now();
    if (row.session.absoluteExpiresAt.getTime() < now) return null;
    if (row.session.lastSeenAt.getTime() + IDLE_MS < now) return null;
    if (row.user.isDisabled) return null;

    if (now - row.session.lastSeenAt.getTime() > TOUCH_INTERVAL_MS) {
      await this.db
        .update(schema.sessions)
        .set({ lastSeenAt: new Date(now) })
        .where(eq(schema.sessions.id, row.session.id));
    }

    const permissions = await this.db
      .select({ permission: schema.userPermissions.permission })
      .from(schema.userPermissions)
      .where(eq(schema.userPermissions.userId, row.user.id));

    return {
      id: row.user.id,
      email: row.user.email,
      displayName: row.user.displayName,
      permissions: permissions.map((p) => p.permission),
      csrfToken: row.session.csrfToken,
      sessionId: row.session.id,
    };
  }

  // Revokes the session and returns the IdP id token stored at sign-in (may be
  // null for sessions created before the column existed).
  async destroy(token: string): Promise<string | null> {
    const tokenHash = sha256(token);
    const updated = await this.db
      .update(schema.sessions)
      .set({ revokedAt: new Date() })
      .where(and(eq(schema.sessions.tokenHash, tokenHash), isNull(schema.sessions.revokedAt)))
      .returning({ idToken: schema.sessions.idToken });
    return updated[0]?.idToken ?? null;
  }
}

function sha256(value: string): string {
  return createHash("sha256").update(value).digest("hex");
}
