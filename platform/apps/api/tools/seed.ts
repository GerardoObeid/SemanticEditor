// Seed: deliberate provisioning. Nobody self-creates an account or a permission;
// this script (and `pnpm --filter api user:grant`) stand in for the operator tools.
import dotenv from "dotenv";
// Tools run from apps/api (pnpm run cwd); the environment lives at the repo root.
import { resolve } from "node:path";
dotenv.config({ path: resolve(process.cwd(), "../../.env") });
import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import { eq } from "drizzle-orm";
import * as schema from "../src/database/schema";
import type { Permission } from "@semproj/contracts";

const ISSUER = process.env.OIDC_ISSUER ?? "http://127.0.0.1:15478";
const url = process.env.MIGRATION_DATABASE_URL ?? process.env.DATABASE_URL;

const SEED_USERS: Array<{
  email: string;
  name: string;
  permissions: Permission[];
}> = [
  {
    email: "admin@semproj.dev",
    name: "Platform Admin",
    permissions: ["editor", "editor.debug", "users.manage", "developer", "review", "review.admin"],
  },
  {
    email: "writer@semproj.dev",
    name: "Writer",
    permissions: ["editor", "developer", "review"],
  },
  {
    email: "reader@semproj.dev",
    name: "Reader",
    permissions: [],
  },
];

async function main() {
  if (!url) throw new Error("DATABASE_URL missing");
  const pool = new Pool({ connectionString: url });
  const db = drizzle(pool, { schema });
  try {
    for (const seed of SEED_USERS) {
      const existing = await db
        .select()
        .from(schema.users)
        .where(eq(schema.users.email, seed.email));
      let userId = existing[0]?.id;
      if (!userId) {
        const inserted = await db
          .insert(schema.users)
          .values({
            oidcIssuer: ISSUER,
            oidcSubject: seed.email, // the mock provider uses the email as subject
            email: seed.email,
            displayName: seed.name,
          })
          .returning({ id: schema.users.id });
        userId = inserted[0]!.id;
        console.log(`created ${seed.email}`);
      }
      for (const permission of seed.permissions) {
        await db
          .insert(schema.userPermissions)
          .values({ userId, permission })
          .onConflictDoNothing();
      }
      console.log(
        `  ${seed.email}: ${seed.permissions.length ? seed.permissions.join(", ") : "no permissions (deny-by-default)"}`,
      );
    }
    console.log("seed done");
  } finally {
    await pool.end();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
