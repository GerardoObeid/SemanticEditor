import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import * as schema from "./schema";

export type Database = ReturnType<typeof createDatabase>;

export function createDatabase(url: string) {
  const pool = new Pool({ connectionString: url, max: 10 });
  return { drizzle: drizzle(pool, { schema }), pool };
}
