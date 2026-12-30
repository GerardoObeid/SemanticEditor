import { HttpException, Inject, Injectable } from "@nestjs/common";
import { and, asc, eq, inArray, isNull } from "drizzle-orm";
import { drizzle } from "drizzle-orm/node-postgres";
import { createHash } from "node:crypto";
import type { GateInput, GateResult, Suspect, SuspectList } from "@semproj/contracts";
import type { Config } from "../../config";
import * as schema from "../../database/schema";
import { DatasetService } from "../dataset/dataset.service";

type Db = ReturnType<typeof drizzle>;
type Row = typeof schema.reviewSuspects.$inferSelect;

const md5 = (text: string) => createHash("md5").update(text, "utf8").digest("hex");

// The "To check" list. A suspect is raised on one version of a sentence graph (its md5). If the graph
// is different now, the suspect is outdated and nobody can answer it any more; otherwise it is open,
// or decided by the person asking ("it is fine", or a fix they sent as a comment).
@Injectable()
export class SuspectsService {
  constructor(
    @Inject("DB") private readonly db: Db,
    @Inject("CONFIG") private readonly config: Config,
    private readonly dataset: DatasetService,
  ) {}

  async list(userId: string, priority: number): Promise<SuspectList> {
    const rows = await this.db
      .select()
      .from(schema.reviewSuspects)
      .where(eq(schema.reviewSuspects.priority, priority))
      .orderBy(asc(schema.reviewSuspects.docId), asc(schema.reviewSuspects.sentenceId));
    const ids = rows.map((r) => r.id);
    const decisions = ids.length
      ? await this.db
          .select()
          .from(schema.suspectDecisions)
          .where(
            and(
              eq(schema.suspectDecisions.userId, userId),
              inArray(schema.suspectDecisions.suspectId, ids),
            ),
          )
      : [];
    const fixes = ids.length
      ? await this.db
          .select({
            suspectId: schema.reviewComments.suspectId,
            graphMd5: schema.reviewComments.graphMd5,
          })
          .from(schema.reviewComments)
          .where(
            and(
              eq(schema.reviewComments.userId, userId),
              inArray(schema.reviewComments.suspectId, ids),
            ),
          )
      : [];
    // a correction counts only if it was written against the graph the suspect is about
    const fixed = new Set(fixes.map((f) => `${f.suspectId}:${f.graphMd5}`));
    const okBy = new Map(decisions.map((d) => [`${d.suspectId}:${d.graphMd5}`, d]));

    const items = rows.map((r): Suspect => {
      const current = this.dataset.sentenceGraph(r.docId, r.sentenceId);
      const outdated = current === null || md5(current) !== r.graphMd5;
      const ok = okBy.has(`${r.id}:${r.graphMd5}`);
      const isFixed = fixed.has(`${r.id}:${r.graphMd5}`);
      const answered = ok || isFixed;
      return {
        id: r.id,
        sentenceId: r.sentenceId,
        docId: r.docId,
        datasetVersion: r.datasetVersion,
        text: r.text,
        source: r.source,
        kind: r.kind,
        severity: r.severity,
        what: r.what,
        targets: r.targets as Suspect["targets"],
        suggestions: r.suggestions as Suspect["suggestions"],
        opinions: r.opinions as Suspect["opinions"],
        proposals: r.proposals as Suspect["proposals"],
        evidence: r.evidence,
        heldBecause: r.heldBecause,
        priority: r.priority,
        state: outdated ? "outdated" : answered ? "decided" : "open",
        myAnswer: answered ? (isFixed ? "fixed" : "ok") : null,
        currentGraph: current,
        tokens: this.dataset.sentenceInfo(r.docId, r.sentenceId)?.tokens ?? null,
      };
    });
    const bySource: Record<string, number> = {};
    for (const i of items)
      if (i.state === "open") bySource[i.source] = (bySource[i.source] ?? 0) + 1;
    return {
      items,
      counts: {
        total: items.length,
        open: items.filter((i) => i.state === "open").length,
        decided: items.filter((i) => i.state === "decided").length,
        outdated: items.filter((i) => i.state === "outdated").length,
        bySource,
      },
    };
  }

  async decideOk(userId: string, suspectId: string): Promise<void> {
    const found = await this.db
      .select()
      .from(schema.reviewSuspects)
      .where(eq(schema.reviewSuspects.id, suspectId))
      .limit(1);
    const row: Row | undefined = found[0];
    if (!row) throw new HttpException({ code: "NOT_FOUND", message: "No such suspect" }, 404);
    const current = this.dataset.sentenceGraph(row.docId, row.sentenceId);
    if (current === null || md5(current) !== row.graphMd5) {
      throw new HttpException(
        {
          code: "OUTDATED",
          message: "The graph changed since this was raised; it cannot be answered",
        },
        409,
      );
    }
    await this.db
      .insert(schema.suspectDecisions)
      .values({ suspectId, userId, graphMd5: row.graphMd5, decision: "ok" })
      .onConflictDoNothing();
  }

  // Takes back your own "it is fine" while it has not gone out in an export.
  async undoOk(userId: string, suspectId: string): Promise<void> {
    const removed = await this.db
      .delete(schema.suspectDecisions)
      .where(
        and(
          eq(schema.suspectDecisions.suspectId, suspectId),
          eq(schema.suspectDecisions.userId, userId),
          isNull(schema.suspectDecisions.exportedBatch),
        ),
      )
      .returning({ id: schema.suspectDecisions.id });
    if (!removed[0]) {
      throw new HttpException(
        {
          code: "NOT_FOUND",
          message: "No answer of yours to take back (it may have been exported)",
        },
        404,
      );
    }
  }

  // The project gate, through the read-only Python service (serving/frames): would `newGraph` be accepted
  // as a replacement of `oldGraph`, and which issues does it have?
  async gate(input: GateInput): Promise<GateResult> {
    let response: Response;
    try {
      response = await fetch(new URL("/gate", this.config.FRAMES_SERVICE_URL), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          old_graph: input.oldGraph,
          new_graph: input.newGraph,
          text: input.text,
        }),
        signal: AbortSignal.timeout(15_000),
      });
    } catch (error) {
      throw new HttpException(
        {
          code: "GATE_UNAVAILABLE",
          message: `The gate service is not reachable: ${(error as Error).message}`,
        },
        503,
      );
    }
    if (!response.ok) {
      throw new HttpException(
        { code: "GATE_UNAVAILABLE", message: `The gate service answered ${response.status}` },
        503,
      );
    }
    const answer = (await response.json()) as Omit<GateResult, "removedVariables" | "lostLinks">;
    const before = variablesOf(input.oldGraph);
    const after = new Set(variablesOf(input.newGraph));
    const removed = before.filter((v) => !after.has(v));
    const annotation =
      input.docId && removed.length ? this.dataset.documentAnnotation(input.docId) : null;
    const lostLinks = annotation
      ? removed
          .map((variable) => ({ variable, links: linkKindsNaming(annotation, variable) }))
          .filter((x) => x.links.length > 0)
      : [];
    return { ...answer, removedVariables: removed, lostLinks };
  }
}

// The variables a PENMAN graph declares: "(s1h / hunt-01" declares s1h.
function variablesOf(penman: string): string[] {
  return [...penman.matchAll(/\(\s*([^\s()]+)\s*\//g)].map((m) => m[1]!);
}

// Which kinds of document-level link (temporal, modal, coref ...) name this variable.
function linkKindsNaming(annotation: Record<string, unknown>, variable: string): string[] {
  const found: string[] = [];
  const has = (value: unknown): boolean => {
    if (typeof value === "string") return value === variable;
    if (Array.isArray(value)) return value.some(has);
    if (value && typeof value === "object") return Object.values(value).some(has);
    return false;
  };
  for (const [kind, value] of Object.entries(annotation)) {
    if (kind === "notes" || kind === "anchor_overrides") continue;
    if (has(value)) found.push(kind);
  }
  return found;
}
