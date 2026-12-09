// Operator tool: grant or revoke a permission for a user by email.
//   tsx tools/grant.ts <email> <permission> [--revoke]
// Accounts are created deliberately (seed / operator); this only changes permissions.
import dotenv from "dotenv";
import { resolve } from "node:path";
dotenv.config({ path: resolve(process.cwd(), "../../.env") });
import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import { and, eq } from "drizzle-orm";
import * as schema from "../src/database/schema";
import { PERMISSIONS, type Permission } from "@semproj/contracts";

async function main() {
  const [email, permission, flag] = process.argv.slice(2);
  if (!email || !permission) {
    console.error(`usage: tsx tools/grant.ts <email> <${PERMISSIONS.join("|")}> [--revoke]`);
    process.exit(1);
  }
  if (!PERMISSIONS.includes(permission as Permission)) {
    console.error(`unknown permission "${permission}"; known: ${PERMISSIONS.join(", ")}`);
    process.exit(1);
  }
  const url = process.env.MIGRATION_DATABASE_URL ?? process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL missing");
  const pool = new Pool({ connectionString: url });
  const db = drizzle(pool, { schema });
  try {
    const found = await db.select().from(schema.users).where(eq(schema.users.email, email));
    const user = found[0];
    if (!user) {
      console.error(`no user with email ${email} (accounts are provisioned by the seed)`);
      process.exit(1);
    }
    if (flag === "--revoke") {
      await db
        .delete(schema.userPermissions)
        .where(
          and(
            eq(schema.userPermissions.userId, user.id),
            eq(schema.userPermissions.permission, permission),
          ),
        );
      console.log(`revoked ${permission} from ${email}`);
    } else {
      await db
        .insert(schema.userPermissions)
        .values({ userId: user.id, permission })
        .onConflictDoNothing();
      console.log(`granted ${permission} to ${email}`);
    }
  } finally {
    await pool.end();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
