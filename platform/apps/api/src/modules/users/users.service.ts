import { Inject, Injectable } from "@nestjs/common";
import { HttpException } from "@nestjs/common";
import { drizzle } from "drizzle-orm/node-postgres";
import type { Permission, UserAdmin } from "@semproj/contracts";
import type { Config } from "../../config";
import type * as schema from "../../database/schema";
import { UsersRepository } from "./users.repository";

type Db = ReturnType<typeof drizzle>;
type UserRow = typeof schema.users.$inferSelect;

// Account management. Accounts reach the platform two ways: self-registered from
// the landing page (no capabilities) or created here with permissions. The row is
// keyed on (issuer, subject); the mock provider's subject is the email, so
// provisioning by email matches the identity its sign-in will assert. A real IdP
// must provision by its real subject.
@Injectable()
export class UsersService {
  constructor(
    @Inject("DB") private readonly db: Db,
    @Inject("CONFIG") private readonly config: Config,
    private readonly repository: UsersRepository,
  ) {}

  async listUsers(): Promise<UserAdmin[]> {
    const rows = await this.repository.listAll();
    return rows.map(toAdmin);
  }

  async createUser(input: {
    email: string;
    displayName: string;
    permissions: Permission[];
  }): Promise<UserAdmin> {
    const created = await this.repository.create({
      oidcIssuer: this.config.OIDC_ISSUER,
      oidcSubject: input.email,
      email: input.email,
      displayName: input.displayName,
      permissions: input.permissions,
    });
    if (!created) {
      throw new HttpException(
        { code: "ACCOUNT_EXISTS", message: "That email already has an account on the platform" },
        409,
      );
    }
    return toAdmin(created);
  }

  async updateUser(
    userId: string,
    actor: { id: string },
    input: {
      displayName?: string;
      permissions?: Permission[];
      isDisabled?: boolean;
    },
  ): Promise<UserAdmin | null> {
    if (userId === actor.id && input.isDisabled) {
      // A manager cannot lock themselves out of account administration.
      throw new HttpException(
        { code: "SELF_DISABLE", message: "You cannot disable your own account" },
        409,
      );
    }
    const updated = await this.repository.update(userId, input);
    if (!updated) return null;
    return toAdmin(updated);
  }
}

function toAdmin(row: { user: UserRow; permissions: Permission[] }): UserAdmin {
  return {
    id: row.user.id,
    email: row.user.email,
    displayName: row.user.displayName,
    isDisabled: row.user.isDisabled,
    permissions: row.permissions,
    createdAt: row.user.createdAt.toISOString(),
  };
}
