import { HttpException, Inject, Injectable } from "@nestjs/common";
import { and, desc, eq, isNull } from "drizzle-orm";
import { drizzle } from "drizzle-orm/node-postgres";
import { createHash } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { join } from "node:path";
import type {
  CreateReviewComment,
  ReviewComment,
  ReviewDecision,
  ReviewError,
  ReviewExportResult,
} from "@semproj/contracts";
import { REVIEW_STATUSES } from "@semproj/contracts";
import type { Config } from "../../config";
import * as schema from "../../database/schema";
import { DatasetService } from "../dataset/dataset.service";
import { SuspectsService } from "./suspects.service";

type Db = ReturnType<typeof drizzle>;
type Row = typeof schema.reviewComments.$inferSelect;
type Who = { id: string; email: string; displayName: string };

const md5 = (text: string) => createHash("md5").update(text).digest("hex");

// A proposed graph is only kept as a proposal. This is a cheap syntax check so obvious paste
// mistakes are caught on save; the real gate (structure, loops, PropBank inventory) runs on the
// dataset side before anything is integrated.
function plausiblePenman(text: string): boolean {
  const t = text.trim();
  if (!t.startsWith("(") || !/^\(\s*[^\s()]+\s*\//.test(t)) return false;
  let depth = 0;
  let inString = false;
  for (const ch of t) {
    if (ch === '"') inString = !inString;
    if (inString) continue;
    if (ch === "(") depth += 1;
    if (ch === ")" && --depth < 0) return false;
  }
  return depth === 0 && !inString;
}

@Injectable()
export class ReviewService {
  constructor(
    @Inject("DB") private readonly db: Db,
    @Inject("CONFIG") private readonly config: Config,
    private readonly suspects: SuspectsService,
    private readonly dataset: DatasetService,
  ) {}

  async create(userId: string, input: CreateReviewComment): Promise<ReviewComment> {
    const hasContent =
      input.errors.length > 0 || input.comment.length > 0 || Boolean(input.proposedGraph);
    if (!hasContent) {
      throw new HttpException(
        { code: "EMPTY_COMMENT", message: "Mark at least one problem or write a comment" },
        400,
      );
    }
    if (input.proposedGraph && !plausiblePenman(input.proposedGraph)) {
      throw new HttpException(
        {
          code: "BAD_GRAPH",
          message:
            "The proposed graph is not valid PENMAN: check the parentheses and the first node",
        },
        400,
      );
    }
    // A proposed graph must pass the project gate here too, not only in the browser: it is checked as a
    // replacement of the graph the sentence has now.
    if (input.proposedGraph) {
      const current = this.dataset.sentenceGraph(input.docId, input.sentenceId);
      if (!current) {
        throw new HttpException(
          {
            code: "UNKNOWN_SENTENCE",
            message: "That sentence is not in the data, so the graph cannot be checked",
          },
          422,
        );
      }
      const result = await this.suspects.gate({
        oldGraph: current,
        newGraph: input.proposedGraph,
        text: input.sentenceText,
        docId: input.docId,
      });
      if (!result.ok) {
        throw new HttpException(
          {
            code: "GATE_FAILED",
            message: "The corrected graph does not pass the project gate",
            detail: { reason: result.reason, issues: result.issues },
          },
          422,
        );
      }
    }
    const inserted = await this.db
      .insert(schema.reviewComments)
      .values({
        userId,
        datasetVersion: input.datasetVersion,
        set: input.set,
        docId: input.docId,
        sentenceId: input.sentenceId,
        sentenceText: input.sentenceText,
        graphMd5: input.graph ? md5(input.graph) : null,
        errors: input.errors,
        comment: input.comment,
        proposedGraph: input.proposedGraph || null,
        suspectId: input.suspectId ?? null,
      })
      .returning({ id: schema.reviewComments.id });
    return this.one(inserted[0]!.id);
  }

  async mine(userId: string, sentenceId?: string): Promise<ReviewComment[]> {
    const where = sentenceId
      ? and(
          eq(schema.reviewComments.userId, userId),
          eq(schema.reviewComments.sentenceId, sentenceId),
        )
      : eq(schema.reviewComments.userId, userId);
    return this.list(where);
  }

  async all(status?: string): Promise<ReviewComment[]> {
    if (status && !(REVIEW_STATUSES as readonly string[]).includes(status)) {
      throw new HttpException({ code: "BAD_STATUS", message: "Unknown status" }, 400);
    }
    return this.list(status ? eq(schema.reviewComments.status, status) : undefined);
  }

  // Only the author, and only while nobody has decided on it.
  async removeOwn(userId: string, id: string): Promise<void> {
    const rows = await this.db
      .delete(schema.reviewComments)
      .where(
        and(
          eq(schema.reviewComments.id, id),
          eq(schema.reviewComments.userId, userId),
          eq(schema.reviewComments.status, "open"),
        ),
      )
      .returning({ id: schema.reviewComments.id });
    if (!rows[0]) {
      throw new HttpException(
        { code: "NOT_FOUND", message: "No open comment of yours with that id" },
        404,
      );
    }
  }

  async decide(adminId: string, id: string, input: ReviewDecision): Promise<ReviewComment> {
    const rows = await this.db
      .update(schema.reviewComments)
      .set({
        status: input.decision === "accept" ? "accepted" : "rejected",
        decidedById: adminId,
        decidedAt: new Date(),
        decisionNote: input.note ?? null,
      })
      // a comment that already went out in a batch is closed
      .where(and(eq(schema.reviewComments.id, id), isNull(schema.reviewComments.exportedBatch)))
      .returning({ id: schema.reviewComments.id });
    if (!rows[0]) {
      throw new HttpException(
        { code: "NOT_FOUND", message: "No such comment, or it was already exported" },
        404,
      );
    }
    return this.one(id);
  }

  // The accepted comments that have not gone out yet, as one jsonl batch. The record shape is the
  // one agreed with the dataset side (snake_case, one record per comment).
  async exportAccepted(): Promise<ReviewExportResult> {
    const pending = (
      await this.list(
        and(
          eq(schema.reviewComments.status, "accepted"),
          isNull(schema.reviewComments.exportedBatch),
        ),
      )
    ).reverse(); // oldest first
    const batch = new Date()
      .toISOString()
      .replace(/[-:]/g, "")
      .replace(/\..*/, "")
      .replace("T", "_");
    // "It is fine" answers to the "To check" list go out in the same batch, one line each.
    const answers = await this.db
      .select({
        d: schema.suspectDecisions,
        email: schema.users.email,
        s: schema.reviewSuspects,
      })
      .from(schema.suspectDecisions)
      .innerJoin(schema.users, eq(schema.users.id, schema.suspectDecisions.userId))
      .innerJoin(
        schema.reviewSuspects,
        eq(schema.reviewSuspects.id, schema.suspectDecisions.suspectId),
      )
      .where(isNull(schema.suspectDecisions.exportedBatch));
    const lines = [
      ...pending.map((c) => JSON.stringify(toRecord(c))),
      ...answers.map((a) =>
        JSON.stringify({
          type: "decision",
          suspect_id: a.d.suspectId,
          user: a.email,
          created_at: a.d.createdAt.toISOString(),
          decision: a.d.decision,
          graph_md5: a.d.graphMd5,
          sentence_id: a.s.sentenceId,
          doc_id: a.s.docId,
          dataset_version: a.s.datasetVersion,
        }),
      ),
    ];
    const total = lines.length;
    const content = lines.join("\n") + (total ? "\n" : "");
    let file: string | null = null;
    if (total > 0 && this.config.REVIEW_EXPORT_DIR) {
      await mkdir(this.config.REVIEW_EXPORT_DIR, { recursive: true });
      file = join(this.config.REVIEW_EXPORT_DIR, `${batch}.jsonl`);
      // "wx": never overwrite an earlier batch
      await writeFile(file, content, { flag: "wx" });
    }
    for (const c of pending) {
      await this.db
        .update(schema.reviewComments)
        .set({ exportedBatch: batch })
        .where(eq(schema.reviewComments.id, c.id));
    }
    for (const a of answers) {
      await this.db
        .update(schema.suspectDecisions)
        .set({ exportedBatch: batch })
        .where(eq(schema.suspectDecisions.id, a.d.id));
    }
    return { batch, count: total, file, content };
  }

  private async one(id: string): Promise<ReviewComment> {
    const rows = await this.list(eq(schema.reviewComments.id, id));
    return rows[0]!;
  }

  private async list(where?: ReturnType<typeof eq>): Promise<ReviewComment[]> {
    const rows = await this.db
      .select({
        c: schema.reviewComments,
        email: schema.users.email,
        name: schema.users.displayName,
      })
      .from(schema.reviewComments)
      .innerJoin(schema.users, eq(schema.users.id, schema.reviewComments.userId))
      .where(where)
      .orderBy(desc(schema.reviewComments.createdAt))
      .limit(1000);
    const adminIds = [...new Set(rows.map((r) => r.c.decidedById).filter(Boolean))] as string[];
    const admins = new Map<string, string>();
    for (const id of adminIds) {
      const a = await this.db
        .select({ email: schema.users.email })
        .from(schema.users)
        .where(eq(schema.users.id, id))
        .limit(1);
      if (a[0]) admins.set(id, a[0].email);
    }
    return rows.map((r) =>
      view(r.c, { id: r.c.userId, email: r.email, displayName: r.name }, admins),
    );
  }
}

function view(row: Row, user: Who, admins: Map<string, string>): ReviewComment {
  return {
    id: row.id,
    user,
    createdAt: row.createdAt.toISOString(),
    datasetVersion: row.datasetVersion,
    set: row.set,
    docId: row.docId,
    sentenceId: row.sentenceId,
    sentenceText: row.sentenceText,
    graphMd5: row.graphMd5,
    errors: row.errors as ReviewError[],
    comment: row.comment,
    proposedGraph: row.proposedGraph,
    suspectId: row.suspectId,
    status: row.status as ReviewComment["status"],
    admin: row.decidedAt
      ? {
          email: row.decidedById ? (admins.get(row.decidedById) ?? null) : null,
          decidedAt: row.decidedAt.toISOString(),
          note: row.decisionNote,
        }
      : null,
    exportedBatch: row.exportedBatch,
  };
}

// One line of an exported batch. `targets` is the union of what the marks point at; each mark
// keeps its own `target` too, and `suggested_frame` for sense marks.
function toRecord(c: ReviewComment) {
  const targets = c.errors.flatMap((e) => (e.target ? [e.target] : []));
  return {
    id: c.id,
    user: c.user.email,
    created_at: c.createdAt,
    dataset_version: c.datasetVersion,
    set: c.set,
    doc_id: c.docId,
    sentence_id: c.sentenceId,
    text: c.sentenceText,
    graph_md5: c.graphMd5,
    targets: targets.map((t) => ({
      type: t.type,
      var: t.var,
      concept: t.concept,
      role: t.role,
      target_var: t.targetVar,
      tokens: t.tokens,
    })),
    errors: c.errors.map((e) => ({
      kind: e.kind,
      severity: e.severity,
      rule: e.rule,
      what: e.what,
      suggested_frame: e.suggestedFrame,
      target: e.target
        ? {
            type: e.target.type,
            var: e.target.var,
            concept: e.target.concept,
            role: e.target.role,
            target_var: e.target.targetVar,
            tokens: e.target.tokens,
          }
        : undefined,
    })),
    comment: c.comment,
    proposed_graph: c.proposedGraph,
    suspect_id: c.suspectId ?? undefined,
    status: c.status,
    admin: c.admin
      ? { user: c.admin.email, decided_at: c.admin.decidedAt, note: c.admin.note }
      : null,
  };
}
