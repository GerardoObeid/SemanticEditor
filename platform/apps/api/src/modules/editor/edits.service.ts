import { HttpException, Inject, Injectable } from "@nestjs/common";
import { and, asc, desc, eq, gte, isNull } from "drizzle-orm";
import { drizzle } from "drizzle-orm/node-postgres";
import { randomUUID } from "node:crypto";
import type {
  ApplyEditsInput,
  ApplyEditsResult,
  DocumentDetail,
  EditRecord,
  EditSummary,
} from "@semproj/contracts";
import type { Config } from "../../config";
import * as schema from "../../database/schema";
import { EditorService } from "./editor.service";
import { projectPenman } from "./domain/project-penman";
import type { GraphParser } from "./ports/graph-parser.port";

type Db = ReturnType<typeof drizzle>;
type EditRow = typeof schema.documentEdits.$inferSelect;

// A whole document as it is stored: enough to put it back exactly (an undo).
interface Snapshot {
  text: string;
  sentences: Array<{
    id: string;
    text: string;
    status: string;
    penman: string | null;
    nodes: unknown[];
    edges: unknown[];
    words: string[];
    alignment: Record<string, number[]>;
  }>;
  analysis: {
    analyzedAt: string;
    annotation: unknown;
    problems: string[];
    leftOut: number[];
    umrText: string;
    seconds: number;
  } | null;
}

// What the editor service returns from /apply and /insert (snake_case kept).
interface EditorState {
  sentences: Array<{
    index: number;
    id: string;
    text: string;
    penman: string;
    words: string[];
    alignment: Record<string, number[]>;
  }>;
  analysis: Record<string, unknown>;
  document_hash: string;
  review?: Array<Record<string, unknown>>;
  warnings?: string[];
  reparse?: number[];
}

const notFound = () => new HttpException({ code: "NOT_FOUND", message: "No such document" }, 404);

// Applying what the person accepted, keeping a history, and undoing a step. The editor service is
// stateless: it takes the document and the accepted changes and returns the new state. This class
// saves that state in one transaction and keeps the document as it was, so a step can be undone.
@Injectable()
export class EditsService {
  constructor(
    @Inject("DB") private readonly db: Db,
    @Inject("CONFIG") private readonly config: Config,
    @Inject("GRAPH_PARSER") private readonly parser: GraphParser,
    private readonly editor: EditorService,
  ) {}

  async apply(
    documentId: string,
    userId: string,
    input: ApplyEditsInput,
  ): Promise<ApplyEditsResult> {
    if (input.accepted.length === 0 && input.insertions.length === 0) {
      throw new HttpException(
        { code: "NOTHING_ACCEPTED", message: "Accept at least one change before applying" },
        400,
      );
    }
    const doc = await this.editor.getDocument(documentId, userId);
    if (doc.sentences.some((s) => !s.penman)) {
      throw new HttpException(
        {
          code: "NOT_ANALYZED",
          message: "Analyse the document first: every sentence needs a graph",
        },
        409,
      );
    }
    const before = snapshotOf(doc);
    let sentences = doc.sentences.map((s) => ({
      text: s.sentenceText,
      penman: s.penman as string,
      id: s.sentenceId,
      alignment: Object.keys(s.alignment).length > 0 ? s.alignment : undefined,
    }));
    let analysis: unknown = doc.analysis ? doc.analysis.annotation : undefined;
    let hash = input.documentHash;
    const review: Array<Record<string, unknown>> = [];
    const warnings: string[] = [];
    const reparsed = new Set<number>();
    let state: EditorState | null = null;

    if (input.accepted.length > 0) {
      const applied: EditorState = await this.callEditor("/apply", {
        sentences,
        analysis,
        accepted: input.accepted.map((a) => ({
          index: a.index,
          op: a.op,
          text_patches: a.text_patches ?? [],
        })),
        document_hash: hash,
      });
      state = applied;
      ({ sentences, analysis, hash } = nextState(applied));
      review.push(...(applied.review ?? []));
      warnings.push(...(applied.warnings ?? []));
      for (const i of applied.reparse ?? []) reparsed.add(i);
    }

    // Sentences whose words changed need a new graph: the platform parser makes it.
    if (state && reparsed.size > 0) {
      for (const i of reparsed) {
        const parsed = await this.parseSentence(sentences[i]!.text);
        if (parsed) sentences[i] = { ...sentences[i]!, penman: parsed, alignment: undefined };
        else
          warnings.push(
            `sentence ${i + 1}: the new words could not be parsed; analyse the document`,
          );
      }
    }

    for (const insertion of input.insertions) {
      const text = insertion.after.text;
      const graph = await this.parseSentence(text);
      if (!graph) {
        throw new HttpException(
          { code: "PARSE_FAILED", message: `The new sentence could not be parsed: “${text}”` },
          422,
        );
      }
      const result: EditorState & { new_index: number } = await this.callEditor("/insert", {
        sentences,
        analysis,
        after: insertion.op.after,
        text,
        graph,
        id: randomUUID(),
        document_hash: hash,
      });
      state = result;
      ({ sentences, analysis, hash } = nextState(result));
      review.push(...(result.review ?? []));
      warnings.push(...(result.warnings ?? []));
    }
    if (!state)
      throw new HttpException({ code: "NOTHING_ACCEPTED", message: "Nothing to apply" }, 400);

    const after = stateToSnapshot({ sentences, analysis }, doc);
    const changes = changedSentences(before, after);
    const saved = await this.db.transaction(async (tx) => {
      const updatedAt = await this.writeSnapshot(tx, documentId, userId, after);
      const inserted = await tx
        .insert(schema.documentEdits)
        .values({
          documentId,
          userId,
          prompt: input.prompt,
          accepted: [...input.accepted, ...input.insertions].map(summaryOf),
          hashBefore: input.documentHash,
          hashAfter: state!.document_hash,
          before,
          changes,
          warnings,
          docUpdatedAt: updatedAt,
        })
        .returning();
      return inserted[0]!;
    });
    return { edit: toRecord(saved), review };
  }

  async history(documentId: string, userId: string): Promise<EditRecord[]> {
    await this.assertOwner(documentId, userId);
    const rows = await this.db
      .select()
      .from(schema.documentEdits)
      .where(eq(schema.documentEdits.documentId, documentId))
      .orderBy(desc(schema.documentEdits.createdAt))
      .limit(100);
    return rows.map(toRecord);
  }

  // Goes back to the document as it was before this step, and drops the steps after it too.
  async undo(documentId: string, userId: string, editId: string): Promise<EditRecord[]> {
    await this.assertOwner(documentId, userId);
    const rows = await this.db
      .select()
      .from(schema.documentEdits)
      .where(
        and(eq(schema.documentEdits.documentId, documentId), isNull(schema.documentEdits.undoneAt)),
      )
      .orderBy(asc(schema.documentEdits.createdAt));
    const target = rows.find((r) => r.id === editId);
    if (!target) {
      throw new HttpException(
        { code: "NOT_FOUND", message: "No such step, or it was already undone" },
        404,
      );
    }
    const latest = rows[rows.length - 1]!;
    const current = await this.db
      .select({ updatedAt: schema.documents.updatedAt })
      .from(schema.documents)
      .where(eq(schema.documents.id, documentId))
      .limit(1);
    if (current[0]?.updatedAt.getTime() !== latest.docUpdatedAt.getTime()) {
      throw new HttpException(
        {
          code: "DOCUMENT_CHANGED",
          message: "The text was edited after this step, so it cannot be undone safely",
        },
        409,
      );
    }
    await this.db.transaction(async (tx) => {
      await this.writeSnapshot(tx, documentId, userId, target.before as Snapshot);
      await tx
        .update(schema.documentEdits)
        .set({ undoneAt: new Date() })
        .where(
          and(
            eq(schema.documentEdits.documentId, documentId),
            isNull(schema.documentEdits.undoneAt),
            gte(schema.documentEdits.createdAt, target.createdAt),
          ),
        );
    });
    return this.history(documentId, userId);
  }

  private async assertOwner(documentId: string, userId: string) {
    const found = await this.db
      .select({ id: schema.documents.id })
      .from(schema.documents)
      .where(and(eq(schema.documents.id, documentId), eq(schema.documents.userId, userId)))
      .limit(1);
    if (!found[0]) throw notFound();
  }

  // Puts a whole document state in place (sentences, graphs, links) inside the caller's
  // transaction and returns the document's new updated_at.
  private async writeSnapshot(
    tx: Parameters<Parameters<Db["transaction"]>[0]>[0],
    documentId: string,
    userId: string,
    snap: Snapshot,
  ): Promise<Date> {
    const updatedAt = new Date();
    const updated = await tx
      .update(schema.documents)
      .set({ text: snap.text, updatedAt })
      .where(and(eq(schema.documents.id, documentId), eq(schema.documents.userId, userId)))
      .returning({ id: schema.documents.id });
    if (!updated[0]) throw notFound();
    await tx.delete(schema.sentences).where(eq(schema.sentences.documentId, documentId));
    for (const [idx, s] of snap.sentences.entries()) {
      await tx.insert(schema.sentences).values({ id: s.id, documentId, idx, text: s.text });
      await tx.insert(schema.sentenceGraphs).values({
        sentenceId: s.id,
        status: s.status,
        parser: "editor",
        penman: s.penman,
        nodes: s.nodes,
        edges: s.edges,
        words: s.words,
        alignment: s.alignment,
        parsedAt: updatedAt,
      });
    }
    if (snap.analysis) {
      const values = {
        analyzedAt: new Date(snap.analysis.analyzedAt),
        annotation: snap.analysis.annotation,
        problems: snap.analysis.problems,
        leftOut: snap.analysis.leftOut,
        umrText: snap.analysis.umrText,
        seconds: String(snap.analysis.seconds),
      };
      await tx
        .insert(schema.documentAnalyses)
        .values({ documentId, ...values })
        .onConflictDoUpdate({ target: schema.documentAnalyses.documentId, set: values });
    } else {
      await tx
        .delete(schema.documentAnalyses)
        .where(eq(schema.documentAnalyses.documentId, documentId));
    }
    return updatedAt;
  }

  private async parseSentence(text: string): Promise<string | null> {
    try {
      const out = await this.parser.parse({ text, sentences: [text] });
      const first = out.results[0];
      return first && first.valid !== false && first.penman ? first.penman : null;
    } catch {
      return null;
    }
  }

  private async callEditor<T = EditorState>(path: string, body: unknown): Promise<T> {
    let response: Response;
    try {
      response = await fetch(new URL(path, this.config.EDITOR_SERVICE_URL), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
        signal: AbortSignal.timeout(120_000),
      });
    } catch (error) {
      throw new HttpException(
        {
          code: "EDITOR_UNAVAILABLE",
          message: `The editor service is not reachable: ${(error as Error).message}`,
        },
        503,
      );
    }
    if (response.status === 409) {
      throw new HttpException(
        {
          code: "DOCUMENT_CHANGED",
          message: "The document changed since the preview: preview the edit again",
        },
        409,
      );
    }
    if (response.status === 422) {
      const detail = (await response.json().catch(() => ({}))) as { detail?: unknown };
      throw new HttpException(
        {
          code: "APPLY_REJECTED",
          message: "The editor service could not apply this",
          detail: detail.detail ?? null,
        },
        422,
      );
    }
    if (!response.ok) {
      throw new HttpException(
        { code: "EDITOR_UNAVAILABLE", message: `The editor service answered ${response.status}` },
        503,
      );
    }
    return (await response.json()) as T;
  }
}

function nextState(state: EditorState) {
  return {
    sentences: state.sentences.map((s) => ({
      text: s.text,
      penman: s.penman,
      id: s.id,
      alignment: Object.keys(s.alignment ?? {}).length > 0 ? s.alignment : undefined,
    })),
    analysis: state.analysis as unknown,
    hash: state.document_hash,
  };
}

function snapshotOf(doc: DocumentDetail): Snapshot {
  return {
    text: doc.text,
    sentences: doc.sentences.map((s) => ({
      id: s.sentenceId,
      text: s.sentenceText,
      status: s.status,
      penman: s.penman ?? null,
      nodes: s.nodes,
      edges: s.edges,
      words: s.words,
      alignment: s.alignment,
    })),
    analysis: doc.analysis
      ? {
          analyzedAt: doc.analysis.analyzedAt,
          annotation: doc.analysis.annotation,
          problems: doc.analysis.problems,
          leftOut: doc.analysis.leftOut,
          umrText: doc.analysis.umrText,
          seconds: doc.analysis.seconds,
        }
      : null,
  };
}

// The state the editor service returned, in the shape that is stored. The graph projection (nodes
// and edges) is made here from the PENMAN. A sentence the editor did not change keeps its stored
// projection, words and alignment.
function stateToSnapshot(
  state: {
    sentences: Array<{
      id?: string;
      text: string;
      penman: string;
      alignment?: Record<string, number[]>;
    }>;
    analysis: unknown;
  },
  doc: DocumentDetail,
): Snapshot {
  const old = new Map(doc.sentences.map((s) => [s.sentenceId, s]));
  const sentences = state.sentences.map((s) => {
    const projection = projectPenman(s.penman);
    const previous = s.id ? old.get(s.id) : undefined;
    return {
      id: previous?.sentenceId ?? s.id ?? randomUUID(),
      text: s.text,
      status: projection ? "parsed" : "failed",
      penman: s.penman,
      nodes: projection?.nodes ?? [],
      edges: projection?.edges ?? [],
      words: s.text.split(/\s+/).filter(Boolean),
      alignment: s.alignment ?? {},
    };
  });
  const previous = doc.analysis;
  return {
    text: sentences.map((s) => s.text).join(" "),
    sentences,
    analysis: {
      analyzedAt: previous?.analyzedAt ?? new Date().toISOString(),
      annotation: state.analysis,
      problems: previous?.problems ?? [],
      leftOut: previous?.leftOut ?? [],
      umrText: previous?.umrText ?? "",
      seconds: previous?.seconds ?? 0,
    },
  };
}

// The sentences whose words or graph differ between two snapshots, matched by id (an inserted
// sentence has no "before").
function changedSentences(before: Snapshot, after: Snapshot): EditRecord["changes"] {
  const was = new Map(before.sentences.map((s) => [s.id, s]));
  const out: EditRecord["changes"] = [];
  for (const [index, s] of after.sentences.entries()) {
    const b = was.get(s.id);
    if (b && b.text === s.text && b.penman === s.penman) continue;
    out.push({
      index,
      before: { text: b?.text ?? null, penman: b?.penman ?? null },
      after: { text: s.text, penman: s.penman },
    });
  }
  return out;
}

function summaryOf(item: { summary?: EditSummary } & Record<string, unknown>): EditSummary {
  if (item.summary) return item.summary;
  return { title: "Change", change: "", why: "" };
}

function toRecord(row: EditRow): EditRecord {
  return {
    id: row.id,
    prompt: row.prompt,
    createdAt: row.createdAt.toISOString(),
    hashBefore: row.hashBefore,
    hashAfter: row.hashAfter,
    accepted: row.accepted as EditSummary[],
    changes: row.changes as EditRecord["changes"],
    warnings: row.warnings as string[],
    undone: row.undoneAt !== null,
  };
}
