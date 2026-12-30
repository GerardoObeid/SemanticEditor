// Loads the "To check" list into the database: pnpm --filter @semproj/api queue:import <file.jsonl>
// One suspect per line (the file the dataset team produces). Run it again after each round: rows are
// updated by id, and rows that are no longer in the file are removed only if nobody answered them.
// Suspects are opinions of models and rules; the file is read-only input and is never modified.
import dotenv from "dotenv";
import { resolve } from "node:path";
import { readFileSync } from "node:fs";
dotenv.config({ path: resolve(process.cwd(), "../../.env") });
import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import { inArray } from "drizzle-orm";
import * as schema from "../src/database/schema";

async function main() {
  const file = process.argv[2];
  if (!file) {
    console.error("usage: tsx tools/import-queue.ts <queue.jsonl>");
    process.exit(1);
  }
  const url = process.env.MIGRATION_DATABASE_URL ?? process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL missing");
  const rows = readFileSync(file, "utf8")
    .split("\n")
    .filter((l) => l.trim())
    .map((l) => JSON.parse(l) as Record<string, unknown>);
  const pool = new Pool({ connectionString: url });
  const db = drizzle(pool, { schema });
  try {
    const ids: string[] = [];
    for (const r of rows) {
      const values = {
        id: String(r.id),
        sentenceId: String(r.sentence_id),
        docId: String(r.doc_id),
        datasetVersion: String(r.dataset_version),
        text: String(r.text),
        graphMd5: String(r.graph_md5),
        source: String(r.source),
        kind: String(r.kind),
        severity: r.severity == null ? null : String(r.severity),
        what: String(r.what ?? ""),
        targets: (r.targets as unknown[]) ?? [],
        suggestions: (r.suggestions as unknown[]) ?? [],
        opinions: (r.opinions as unknown[]) ?? [],
        proposals: (r.proposals as unknown[]) ?? [],
        evidence: r.evidence == null ? null : String(r.evidence),
        heldBecause: r.held_because == null ? null : String(r.held_because),
        priority: Number(r.priority ?? 1),
        importedAt: new Date(),
      };
      ids.push(values.id);
      await db
        .insert(schema.reviewSuspects)
        .values(values)
        .onConflictDoUpdate({ target: schema.reviewSuspects.id, set: values });
    }
    // Rows gone from the file: remove them unless someone answered them.
    const answered = new Set<string>();
    for (const d of await db
      .select({ id: schema.suspectDecisions.suspectId })
      .from(schema.suspectDecisions))
      answered.add(d.id);
    for (const c of await db
      .select({ id: schema.reviewComments.suspectId })
      .from(schema.reviewComments))
      if (c.id) answered.add(c.id);
    const stale = (await db.select({ id: schema.reviewSuspects.id }).from(schema.reviewSuspects))
      .map((x) => x.id)
      .filter((id) => !ids.includes(id) && !answered.has(id));
    if (stale.length > 0)
      await db.delete(schema.reviewSuspects).where(inArray(schema.reviewSuspects.id, stale));
    const byPriority: Record<string, number> = {};
    for (const r of rows)
      byPriority[String(r.priority)] = (byPriority[String(r.priority)] ?? 0) + 1;
    console.log(
      `imported ${rows.length} suspects`,
      byPriority,
      `removed ${stale.length} that left the file`,
    );
  } finally {
    await pool.end();
  }
}
main().catch((e) => {
  console.error(e);
  process.exit(1);
});
