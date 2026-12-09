import { Inject, Injectable } from "@nestjs/common";
import { drizzle } from "drizzle-orm/node-postgres";
import { asc, eq, inArray } from "drizzle-orm";
import * as schema from "../../database/schema";
import { PERMISSIONS, type Permission } from "@semproj/contracts";

type Db = ReturnType<typeof drizzle>;
type UserRow = typeof schema.users.$inferSelect;

// All database access for user administration lives here. The service works on
// rows and contract types only.
@Injectable()
export class UsersRepository {
  constructor(@Inject("DB") private readonly db: Db) {}

  async listAll(): Promise<Array<{ user: UserRow; permissions: Permission[] }>> {
    const users = (await this.db
      .select()
      .from(schema.users)
      .orderBy(asc(schema.users.createdAt))) as UserRow[];
    const permissions = await this.permissionsFor(users.map((u) => u.id));
    return users.map((user) => ({ user, permissions: permissions.get(user.id) ?? [] }));
  }

  // Returns null when the email already has an account (unique index).
  async create(input: {
    oidcIssuer: string;
    oidcSubject: string;
    email: string;
    displayName: string;
    permissions: Permission[];
  }): Promise<{ user: UserRow; permissions: Permission[] } | null> {
    return this.db.transaction(async (tx) => {
      const inserted = await tx
        .insert(schema.users)
        .values({
          oidcIssuer: input.oidcIssuer,
          oidcSubject: input.oidcSubject,
          email: input.email,
          displayName: input.displayName,
        })
        .onConflictDoNothing({ target: schema.users.email })
        .returning();
      const user = inserted[0];
      if (!user) return null;
      const permissions = input.permissions.length
        ? (
            await tx
              .insert(schema.userPermissions)
              .values(input.permissions.map((permission) => ({ userId: user.id, permission })))
              .returning()
          ).map((p) => p.permission as Permission)
        : [];
      return { user, permissions };
    });
  }

  // Applies the patch and replaces the permission set in one transaction.
  // Disabling also revokes every live session, so the change bites at once.
  async update(
    userId: string,
    input: { displayName?: string; permissions?: Permission[]; isDisabled?: boolean },
  ): Promise<{ user: UserRow; permissions: Permission[] } | null> {
    return this.db.transaction(async (tx) => {
      const patch: Record<string, unknown> = {};
      if (input.displayName !== undefined) patch.displayName = input.displayName;
      if (input.isDisabled !== undefined) patch.isDisabled = input.isDisabled;
      let updated: UserRow | undefined;
      if (Object.keys(patch).length > 0) {
        const rows = await tx
          .update(schema.users)
          .set(patch)
          .where(eq(schema.users.id, userId))
          .returning();
        updated = rows[0];
      } else {
        const rows = await tx
          .select()
          .from(schema.users)
          .where(eq(schema.users.id, userId))
          .limit(1);
        updated = rows[0];
      }
      if (!updated) return null;
      if (input.isDisabled) {
        await tx
          .update(schema.sessions)
          .set({ revokedAt: new Date() })
          .where(eq(schema.sessions.userId, userId));
      }
      let permissions: Permission[];
      if (input.permissions !== undefined) {
        await tx.delete(schema.userPermissions).where(eq(schema.userPermissions.userId, userId));
        permissions = input.permissions.filter((p) =>
          (PERMISSIONS as readonly string[]).includes(p),
        );
        if (permissions.length > 0) {
          const rows = await tx
            .insert(schema.userPermissions)
            .values(permissions.map((permission) => ({ userId, permission })))
            .returning();
          permissions = rows.map((p) => p.permission as Permission);
        }
      } else {
        const rows = await tx
          .select({ permission: schema.userPermissions.permission })
          .from(schema.userPermissions)
          .where(eq(schema.userPermissions.userId, userId));
        permissions = rows.map((p) => p.permission as Permission);
      }
      return { user: updated, permissions };
    });
  }

  private async permissionsFor(userIds: string[]): Promise<Map<string, Permission[]>> {
    const map = new Map<string, Permission[]>();
    if (userIds.length === 0) return map;
    const rows = await this.db
      .select({
        userId: schema.userPermissions.userId,
        permission: schema.userPermissions.permission,
      })
      .from(schema.userPermissions)
      .where(inArray(schema.userPermissions.userId, userIds));
    for (const row of rows) {
      const list = map.get(row.userId) ?? [];
      if ((PERMISSIONS as readonly string[]).includes(row.permission))
        list.push(row.permission as Permission);
      map.set(row.userId, list);
    }
    return map;
  }
}
