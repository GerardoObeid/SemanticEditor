#!/usr/bin/env node
// Applies the checked-in Drizzle migrations to DATABASE_URL as the migration role.
// A one-shot task run by hand or by the deploy; holds an advisory lock so two
// concurrent runners cannot apply the same migration twice.
import { readdir, readFile } from "node:fs/promises";
import { createHash } from "node:crypto";
import { createRequire } from "node:module";

// The tool lives at the repo root but its dependencies belong to the api package.
const requireApi = createRequire(new URL("../apps/api/package.json", import.meta.url));
const pg = requireApi("pg");

const url = process.env.MIGRATION_DATABASE_URL ?? process.env.DATABASE_URL;
if (!url) throw new Error("MIGRATION_DATABASE_URL or DATABASE_URL is required");

const migrationsDir = new URL("../apps/api/drizzle/", import.meta.url);
const files = (await readdir(migrationsDir)).filter((f) => f.endsWith(".sql")).sort();
if (files.length === 0) throw new Error("no migrations found in apps/api/drizzle");

// The journal records the order; enforce it so a hand-renamed file cannot skip ahead.
const journal = JSON.parse(await readFile(new URL("meta/_journal.json", migrationsDir), "utf8"));
const expected = journal.entries.map((e) => `${e.tag}.sql`);
const same = expected.length === files.length && expected.every((f, i) => f === files[i]);
if (!same)
  throw new Error(
    `migration files do not match the journal:\n  journal: ${expected.join(", ")}\n  files:   ${files.join(", ")}`,
  );

const client = new pg.Client({ connectionString: url });
await client.connect();
try {
  await client.query("BEGIN");
  await client.query("SELECT pg_advisory_xact_lock(72401)"); // platform migrations lock
  await client.query(
    `CREATE TABLE IF NOT EXISTS migrations (tag text PRIMARY KEY, hash text NOT NULL, applied_at timestamptz NOT NULL DEFAULT now())`,
  );

  const applied = new Set(
    (await client.query("SELECT tag, hash FROM migrations")).rows.map((r) => `${r.tag}:${r.hash}`),
  );
  for (const file of files) {
    const tag = file.replace(/\.sql$/, "");
    const sql = await readFile(new URL(file, migrationsDir), "utf8");
    const hash = createHash("sha256").update(sql).digest("hex").slice(0, 16);
    if (applied.has(`${tag}:${hash}`)) continue;
    const stale = [...applied].some((a) => a.startsWith(`${tag}:`));
    if (stale) throw new Error(`migration ${tag} changed after it was applied (hash mismatch)`);
    process.stdout.write(`applying ${tag}\n`);
    await client.query(sql);
    await client.query("INSERT INTO migrations (tag, hash) VALUES ($1, $2)", [tag, hash]);
  }
  await client.query("COMMIT");
  console.log("migrations up to date");
} catch (err) {
  await client.query("ROLLBACK").catch(() => {});
  throw err;
} finally {
  await client.end();
}
