import { and, asc, desc, eq, inArray } from "drizzle-orm";
import { Inject, Injectable } from "@nestjs/common";
import { drizzle } from "drizzle-orm/node-postgres";
import * as schema from "../../database/schema";
import type {
  DocumentAnalysis,
  GraphEdge,
  GraphNode,
  SentenceGraph,
  StoredAnalysis,
} from "@semproj/contracts";
import type { ParserOutput } from "./ports/graph-parser.port";
import { matchSentences } from "./domain/match-sentences";

type Db = ReturnType<typeof drizzle>;

export interface DocumentRow {
  id: string;
  userId: string;
  title: string;
  source: string;
  text: string;
  createdAt: Date;
  updatedAt: Date;
}

export interface SentenceRow {
  id: string;
  documentId: string;
  idx: number;
  text: string;
}

// All database access for the editor lives here; the service works on rows and
// contract types only. A document and its sentences are owned by one user; every
// query carries that predicate, so ownership is enforced in the query itself.
export class EditorRepository {
  constructor(@Inject("DB") private readonly db: Db) {}

  async createDocument(input: {
    userId: string;
    title: string;
    source: string;
    text: string;
    sentences: string[];
  }): Promise<{ document: DocumentRow; sentences: SentenceRow[] }> {
    return this.db.transaction(async (tx) => {
      const inserted = await tx
        .insert(schema.documents)
        .values({
          userId: input.userId,
          title: input.title,
          source: input.source,
          text: input.text,
        })
        .returning();
      const document = inserted[0]!;
      // An empty document has no sentences; values([]) is not a valid insert.
      const sentences = input.sentences.length
        ? await tx
            .insert(schema.sentences)
            .values(input.sentences.map((text, idx) => ({ documentId: document.id, idx, text })))
            .returning()
        : [];
      return { document: document as DocumentRow, sentences: sentences as SentenceRow[] };
    });
  }

  async updateDocument(
    documentId: string,
    userId: string,
    input: { title?: string; text?: string; sentences?: string[] },
  ): Promise<{ document: DocumentRow; sentences: SentenceRow[] } | null> {
    return this.db.transaction(async (tx) => {
      const patch: Record<string, unknown> = { updatedAt: new Date() };
      if (input.title !== undefined) patch.title = input.title;
      if (input.text !== undefined) patch.text = input.text;
      const updated = await tx
        .update(schema.documents)
        .set(patch)
        .where(and(eq(schema.documents.id, documentId), eq(schema.documents.userId, userId)))
        .returning();
      const document = updated[0];
      if (!document) return null;

      let sentences: SentenceRow[];
      if (input.sentences !== undefined) {
        // Text changed: sentences whose text is unchanged keep their row (and graph);
        // removed or edited sentences lose theirs, so only those need a new parse.
        const old = (await tx
          .select()
          .from(schema.sentences)
          .where(eq(schema.sentences.documentId, documentId))
          .orderBy(asc(schema.sentences.idx))) as SentenceRow[];
        const match = matchSentences(old, input.sentences);
        if (match.removedIds.length > 0) {
          await tx.delete(schema.sentences).where(inArray(schema.sentences.id, match.removedIds));
        }
        // Move every surviving row out of the way first: (documentId, idx) is unique.
        const survivors = old.filter((s) => !match.removedIds.includes(s.id));
        if (survivors.length > 0) {
          await tx
            .update(schema.sentences)
            .set({ idx: sql`-1 - ${schema.sentences.idx}` })
            .where(
              inArray(
                schema.sentences.id,
                survivors.map((s) => s.id),
              ),
            );
        }
        for (let newIdx = 0; newIdx < input.sentences.length; newIdx++) {
          const keptId = match.keptIds[newIdx];
          if (keptId) {
            await tx
              .update(schema.sentences)
              .set({ idx: newIdx })
              .where(eq(schema.sentences.id, keptId));
          }
        }
        const fresh = input.sentences
          .map((text, idx) => ({ documentId, idx, text }))
          .filter((_, idx) => !match.keptIds[idx]);
        if (fresh.length > 0) await tx.insert(schema.sentences).values(fresh);
        sentences = (await tx
          .select()
          .from(schema.sentences)
          .where(eq(schema.sentences.documentId, documentId))
          .orderBy(asc(schema.sentences.idx))) as SentenceRow[];
      } else {
        sentences = (await tx
          .select()
          .from(schema.sentences)
          .where(eq(schema.sentences.documentId, documentId))
          .orderBy(asc(schema.sentences.idx))) as SentenceRow[];
      }
      return { document: document as DocumentRow, sentences };
    });
  }

  async listDocuments(userId: string): Promise<Array<DocumentRow & { sentenceCount: number }>> {
    const rows = await this.db
      .select({
        document: schema.documents,
        sentenceCount: sqlCount(),
      })
      .from(schema.documents)
      .leftJoin(schema.sentences, eq(schema.sentences.documentId, schema.documents.id))
      .where(eq(schema.documents.userId, userId))
      .groupBy(schema.documents.id)
      .orderBy(desc(schema.documents.updatedAt));
    return rows.map((r) => ({
      ...(r.document as DocumentRow),
      sentenceCount: Number(r.sentenceCount),
    }));
  }

  async getDocument(
    documentId: string,
    userId: string,
  ): Promise<{ document: DocumentRow; sentences: SentenceRow[] } | null> {
    const found = await this.db
      .select()
      .from(schema.documents)
      .where(and(eq(schema.documents.id, documentId), eq(schema.documents.userId, userId)))
      .limit(1);
    const document = found[0];
    if (!document) return null;
    const sentences = (await this.db
      .select()
      .from(schema.sentences)
      .where(eq(schema.sentences.documentId, documentId))
      .orderBy(asc(schema.sentences.idx))) as SentenceRow[];
    return { document: document as DocumentRow, sentences };
  }

  async deleteDocument(documentId: string, userId: string): Promise<boolean> {
    const deleted = await this.db
      .delete(schema.documents)
      .where(and(eq(schema.documents.id, documentId), eq(schema.documents.userId, userId)))
      .returning({ id: schema.documents.id });
    return deleted.length > 0;
  }

  async upsertGraphs(
    sentenceIdsByIndex: Map<number, string>,
    output: ParserOutput,
    adapterName: string,
    failures: Map<number, { status: string; error: string }>,
  ): Promise<void> {
    // A sentence edited while its parse was running has a new row (or none): its
    // result must be dropped, not written against a deleted id.
    const candidateIds = [...sentenceIdsByIndex.values()];
    const existing = new Set(
      candidateIds.length
        ? (
            await this.db
              .select({ id: schema.sentences.id })
              .from(schema.sentences)
              .where(inArray(schema.sentences.id, candidateIds))
          ).map((r) => r.id)
        : [],
    );
    for (const result of output.results) {
      const sentenceId = sentenceIdsByIndex.get(result.index);
      if (!sentenceId || !existing.has(sentenceId)) continue;
      await this.db
        .insert(schema.sentenceGraphs)
        .values({
          sentenceId,
          status: "parsed",
          parser: adapterName,
          penman: result.penman,
          nodes: result.nodes,
          edges: result.edges,
          words: [],
          alignment: {},
          parsedAt: new Date(),
        })
        .onConflictDoUpdate({
          target: schema.sentenceGraphs.sentenceId,
          set: {
            status: "parsed",
            parser: adapterName,
            penman: result.penman,
            nodes: result.nodes,
            edges: result.edges,
            words: [],
            alignment: {},
            error: null,
            parsedAt: new Date(),
          },
        });
    }
    for (const [index, failure] of failures) {
      const sentenceId = sentenceIdsByIndex.get(index);
      if (!sentenceId || !existing.has(sentenceId)) continue;
      await this.db
        .insert(schema.sentenceGraphs)
        .values({
          sentenceId,
          status: failure.status,
          parser: adapterName,
          nodes: [],
          edges: [],
          error: failure.error,
          parsedAt: new Date(),
        })
        .onConflictDoUpdate({
          target: schema.sentenceGraphs.sentenceId,
          set: {
            status: failure.status,
            parser: adapterName,
            nodes: [],
            edges: [],
            error: failure.error,
            parsedAt: new Date(),
          },
        });
    }
  }

  async getGraphs(documentId: string): Promise<Map<number, SentenceGraph>> {
    const rows = await this.db
      .select({ graph: schema.sentenceGraphs, sentence: schema.sentences })
      .from(schema.sentenceGraphs)
      .innerJoin(schema.sentences, eq(schema.sentenceGraphs.sentenceId, schema.sentences.id))
      .where(eq(schema.sentences.documentId, documentId));
    const byIndex = new Map<number, SentenceGraph>();
    for (const row of rows) {
      byIndex.set(row.sentence.idx, {
        sentenceId: row.sentence.id,
        sentenceIndex: row.sentence.idx,
        sentenceText: row.sentence.text,
        status: row.graph.status as SentenceGraph["status"],
        parser: row.graph.parser,
        penman: row.graph.penman ?? undefined,
        nodes: (row.graph.nodes as GraphNode[]) ?? [],
        edges: (row.graph.edges as GraphEdge[]) ?? [],
        words: (row.graph.words as string[]) ?? [],
        alignment: (row.graph.alignment as Record<string, number[]>) ?? {},
        error: row.graph.error ?? undefined,
        parsedAt: row.graph.parsedAt.toISOString(),
      });
    }
    return byIndex;
  }

  async recordRun(input: {
    documentId: string;
    adapter: string;
    steps: unknown[];
  }): Promise<string> {
    const inserted = await this.db
      .insert(schema.parseRuns)
      .values({ documentId: input.documentId, adapter: input.adapter, steps: input.steps })
      .returning({ id: schema.parseRuns.id });
    return inserted[0]!.id;
  }

  async getRun(
    documentId: string,
    runId: string,
  ): Promise<{ adapter: string; startedAt: Date; steps: unknown[] } | null> {
    const rows = await this.db
      .select()
      .from(schema.parseRuns)
      .where(and(eq(schema.parseRuns.id, runId), eq(schema.parseRuns.documentId, documentId)))
      .limit(1);
    const run = rows[0];
    if (!run) return null;
    return { adapter: run.adapter, startedAt: run.startedAt, steps: run.steps as unknown[] };
  }

  async listRuns(
    documentId: string,
    limit = 10,
  ): Promise<Array<{ id: string; adapter: string; startedAt: Date }>> {
    const rows = await this.db
      .select({
        id: schema.parseRuns.id,
        adapter: schema.parseRuns.adapter,
        startedAt: schema.parseRuns.startedAt,
      })
      .from(schema.parseRuns)
      .where(eq(schema.parseRuns.documentId, documentId))
      .orderBy(desc(schema.parseRuns.startedAt))
      .limit(limit);
    return rows;
  }

  // Stores a whole-document analysis: every sentence graph (with its words and alignment) and the
  // document-level links, replacing what was there. Returns what the API answers.
  async storeAnalysis(
    documentId: string,
    analysis: DocumentAnalysis,
    sentenceIds: Map<number, string>,
    parserName: string,
  ): Promise<StoredAnalysis> {
    const analyzedAt = new Date();
    await this.db.transaction(async (tx) => {
      for (const s of analysis.sentences) {
        const sentenceId = sentenceIds.get(s.n - 1);
        if (!sentenceId) continue;
        const values = {
          status: s.valid ? "parsed" : "failed",
          parser: parserName,
          penman: s.valid ? s.penman : null,
          nodes: s.valid ? s.nodes : [],
          edges: s.valid ? s.edges : [],
          words: s.words,
          alignment: s.alignment,
          error: s.valid ? null : "no valid graph from the parser",
          parsedAt: analyzedAt,
        };
        await tx
          .insert(schema.sentenceGraphs)
          .values({ sentenceId, ...values })
          .onConflictDoUpdate({ target: schema.sentenceGraphs.sentenceId, set: values });
      }
      const links = {
        analyzedAt,
        annotation: analysis.annotation,
        problems: analysis.problems,
        leftOut: analysis.leftOut,
        umrText: analysis.umrTxt,
        seconds: String(analysis.seconds),
      };
      await tx
        .insert(schema.documentAnalyses)
        .values({ documentId, ...links })
        .onConflictDoUpdate({ target: schema.documentAnalyses.documentId, set: links });
    });
    return storedFrom((await this.getAnalysis(documentId))!);
  }

  async getAnalysis(
    documentId: string,
  ): Promise<typeof schema.documentAnalyses.$inferSelect | null> {
    const rows = await this.db
      .select()
      .from(schema.documentAnalyses)
      .where(eq(schema.documentAnalyses.documentId, documentId))
      .limit(1);
    return rows[0] ?? null;
  }

  async sentenceIdsForIndexes(documentId: string, indexes: number[]): Promise<Map<number, string>> {
    if (indexes.length === 0) return new Map();
    const rows = await this.db
      .select({ id: schema.sentences.id, idx: schema.sentences.idx })
      .from(schema.sentences)
      .where(
        and(eq(schema.sentences.documentId, documentId), inArray(schema.sentences.idx, indexes)),
      );
    return new Map(rows.map((r) => [r.idx, r.id]));
  }

  // Prompts belong to the document's owner; ownership is a predicate of the query.
  async createPrompt(input: {
    documentId: string;
    userId: string;
    text: string;
  }): Promise<PromptRow> {
    const inserted = await this.db
      .insert(schema.documentPrompts)
      .values({ documentId: input.documentId, userId: input.userId, text: input.text })
      .returning();
    return inserted[0] as PromptRow;
  }

  async listPrompts(documentId: string, userId: string, limit = 20): Promise<PromptRow[]> {
    const rows = await this.db
      .select({ prompt: schema.documentPrompts })
      .from(schema.documentPrompts)
      .innerJoin(schema.documents, eq(schema.documentPrompts.documentId, schema.documents.id))
      .where(
        and(eq(schema.documentPrompts.documentId, documentId), eq(schema.documents.userId, userId)),
      )
      .orderBy(desc(schema.documentPrompts.createdAt))
      .limit(limit);
    return rows.map((r) => r.prompt as PromptRow);
  }
}

import { sql } from "drizzle-orm";
function sqlCount() {
  return sql<number>`count(${schema.sentences.id})`;
}

type PromptRow = typeof schema.documentPrompts.$inferSelect;

// The stored links, as the API answers them.
export function storedFrom(row: typeof schema.documentAnalyses.$inferSelect): StoredAnalysis {
  return {
    prediction: true,
    analyzedAt: row.analyzedAt.toISOString(),
    annotation: row.annotation as StoredAnalysis["annotation"],
    problems: row.problems as string[],
    leftOut: row.leftOut as number[],
    umrText: row.umrText,
    seconds: Number(row.seconds),
  };
}
