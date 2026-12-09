import type { DocumentAnalysis, StoredAnalysis } from "@semproj/contracts";
import { Inject, Injectable } from "@nestjs/common";
import { HttpException } from "@nestjs/common";
import {
  documentDetailSchema,
  documentSummarySchema,
  promptRecordSchema,
  type DocumentDetail,
  type DocumentSummary,
  type ParseTrace,
  type PromptRecord,
  type SentenceGraph,
  type TraceStep,
} from "@semproj/contracts";
import { storedFrom } from "./editor.repository";
import type { Config } from "../../config";
import type { EditPreview, PreviewEditInput } from "@semproj/contracts";
import { wordCount, splitSentences } from "./domain/split-sentences";
import { isBalancedParens, validateGraph } from "./domain/validate-graph";
import {
  ParserRejectedError,
  ParserUnavailableError,
  type GraphParser,
  type ParserInput,
} from "./ports/graph-parser.port";
import { EditorRepository } from "./editor.repository";

// The use case layer. Authorization (ownership in every query), the business
// change, and the debug record happen together; the trace is written even when
// debug mode is off, the permission gates the read.
@Injectable()
export class EditorService {
  constructor(
    private readonly repository: EditorRepository,
    @Inject("GRAPH_PARSER") private readonly parser: GraphParser,
    @Inject("CONFIG") private readonly config: Config,
  ) {}

  async createDocument(
    userId: string,
    input: { title: string; text: string; source: string },
  ): Promise<DocumentSummary> {
    const { document } = await this.repository.createDocument({
      userId,
      title: input.title,
      source: input.source,
      text: input.text,
      sentences: splitSentences(input.text),
    });
    return this.toSummary(document, input.text ? splitSentences(input.text).length : 0, input.text);
  }

  async listDocuments(userId: string): Promise<DocumentSummary[]> {
    const rows = await this.repository.listDocuments(userId);
    return rows.map((r) => this.toSummary(r, r.sentenceCount, r.text));
  }

  // Whole-document analysis: graphs, word alignments and document-level links from the model
  // service. Stored, and always a prediction. Replaces what the document had, so it needs confirm.
  async analyzeDocument(
    documentId: string,
    userId: string,
    confirm: boolean,
  ): Promise<StoredAnalysis> {
    const doc = await this.getDocument(documentId, userId);
    if (doc.text.trim() === "") {
      throw new HttpException(
        { code: "NO_TEXT", message: "The document has no text to analyse" },
        422,
      );
    }
    const sentences = splitSentences(doc.text);
    if (sentences.length > MAX_ANALYSIS_SENTENCES) {
      throw new HttpException(
        {
          code: "DOCUMENT_TOO_LONG",
          message: `Whole-document analysis takes at most ${MAX_ANALYSIS_SENTENCES} sentences`,
        },
        413,
      );
    }
    const replacing = doc.analysis !== null || doc.sentences.some((s) => s.status === "parsed");
    if (replacing && !confirm) {
      throw new HttpException(
        {
          code: "ANALYSIS_EXISTS",
          message:
            "This document already has graphs or links; analysing again replaces them. Confirm it.",
        },
        409,
      );
    }
    if (!this.parser.analyzeDocument) {
      throw new HttpException(
        {
          code: "PARSER_UNAVAILABLE",
          message: "The active parser does not provide document analysis",
        },
        503,
      );
    }
    let analysis: DocumentAnalysis;
    try {
      analysis = await this.parser.analyzeDocument({ text: doc.text, sentences });
    } catch (error) {
      if (error instanceof ParserUnavailableError) {
        throw new HttpException({ code: "PARSER_UNAVAILABLE", message: error.message }, 503);
      }
      if (error instanceof ParserRejectedError) {
        const code = error.status === 413 ? "DOCUMENT_TOO_LONG" : "PARSER_REJECTED";
        throw new HttpException({ code, message: error.message }, error.status);
      }
      throw error;
    }
    if (analysis.sentences.length !== sentences.length) {
      throw new HttpException(
        {
          code: "SENTENCE_MISMATCH",
          message: "The parser split the document into a different number of sentences",
        },
        422,
      );
    }
    // The text may have been edited while the parser worked: store only if it is unchanged.
    const current = await this.repository.getDocument(documentId, userId);
    if (!current || current.document.text !== doc.text) {
      throw new HttpException(
        { code: "TEXT_CHANGED", message: "The text changed during the analysis; analyse again" },
        409,
      );
    }
    const ids = await this.repository.sentenceIdsForIndexes(
      documentId,
      sentences.map((_, i) => i),
    );
    return this.repository.storeAnalysis(documentId, analysis, ids, "pipeline");
  }

  // Read-only preview of a prompt on the document: the editor service proposes which sentences and
  // nodes the prompt touches and what the graph and text would become. Nothing is stored.
  async previewEdit(
    documentId: string,
    userId: string,
    input: PreviewEditInput,
  ): Promise<EditPreview> {
    const doc = await this.getDocument(documentId, userId);
    if (doc.sentences.length === 0) {
      throw new HttpException(
        { code: "NO_SENTENCES", message: "The document has no sentences" },
        422,
      );
    }
    // The editor works on graphs: every sentence needs its graph, so analyse the document first.
    const unanalysed = doc.sentences.filter((s) => !s.penman).map((s) => s.sentenceIndex);
    if (unanalysed.length > 0) {
      throw new HttpException(
        {
          code: "NOT_ANALYZED",
          message: "Analyse the document first: every sentence needs its graph for a preview",
          indexes: unanalysed,
        },
        409,
      );
    }
    const payload = {
      prompt: input.prompt,
      sentences: doc.sentences.map((s) => ({
        text: s.sentenceText,
        penman: s.penman,
        id: s.sentenceId,
        alignment: Object.keys(s.alignment).length > 0 ? s.alignment : undefined,
      })),
      analysis: doc.analysis ? doc.analysis.annotation : undefined,
      operations: input.operations,
    };
    let response: Response;
    try {
      response = await fetch(new URL("/preview", this.config.EDITOR_SERVICE_URL), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ ...payload, doc_id: documentId }),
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
    if (response.status === 422) {
      const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
      throw new HttpException(
        {
          code: "PREVIEW_REJECTED",
          message: "The editor service refused the request",
          detail: body.detail ?? null,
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
    return (await response.json()) as EditPreview;
  }

  async getDocument(documentId: string, userId: string): Promise<DocumentDetail> {
    const found = await this.repository.getDocument(documentId, userId);
    if (!found) throw notFound();
    const graphs = await this.repository.getGraphs(documentId);
    const links = await this.repository.getAnalysis(documentId);
    return documentDetailSchema.parse({
      ...this.toSummary(found.document, found.sentences.length, found.document.text),
      text: found.document.text,
      sentences: found.sentences.map((s) => graphs.get(s.idx) ?? pendingGraph(s.id, s.idx, s.text)),
      analysis: links ? storedFrom(links) : null,
    });
  }

  async updateDocument(
    documentId: string,
    userId: string,
    input: { title?: string; text?: string },
  ): Promise<DocumentDetail> {
    const sentences = input.text !== undefined ? splitSentences(input.text) : undefined;
    const updated = await this.repository.updateDocument(documentId, userId, {
      title: input.title,
      text: input.text,
      sentences,
    });
    if (!updated) throw notFound();
    const graphs = await this.repository.getGraphs(documentId);
    return documentDetailSchema.parse({
      ...this.toSummary(updated.document, updated.sentences.length, updated.document.text),
      text: updated.document.text,
      sentences: updated.sentences.map(
        (s) => graphs.get(s.idx) ?? pendingGraph(s.id, s.idx, s.text),
      ),
    });
  }

  async deleteDocument(documentId: string, userId: string): Promise<void> {
    const deleted = await this.repository.deleteDocument(documentId, userId);
    if (!deleted) throw notFound();
  }

  async parseDocument(
    documentId: string,
    userId: string,
    input: { sentenceIndexes?: number[] },
  ): Promise<{ runId: string; detail: DocumentDetail }> {
    const found = await this.repository.getDocument(documentId, userId);
    if (!found) throw notFound();
    if (found.sentences.length === 0) {
      throw new HttpException(
        { code: "NO_SENTENCES", message: "Write or paste some text first" },
        400,
      );
    }

    const indexes = input.sentenceIndexes?.length
      ? input.sentenceIndexes.filter((i) => i >= 0 && i < found.sentences.length)
      : found.sentences.map((s) => s.idx);
    const targets = found.sentences.filter((s) => indexes.includes(s.idx));
    if (targets.length === 0) {
      throw new HttpException(
        { code: "NO_SENTENCES", message: "No such sentences in this document" },
        400,
      );
    }

    const steps: TraceStep[] = [];
    const push = (stage: string, decision: string, detail: Record<string, unknown> = {}) => {
      steps.push({ step: steps.length, stage, decision, detail });
    };

    push("LOCATE", `Document has ${found.sentences.length} sentences; ${targets.length} targeted`, {
      sentenceIndexes: targets.map((s) => s.idx),
    });
    push("PLAN", `Parser adapter: ${this.parser.name}`);

    const parserInput: ParserInput = {
      text: found.document.text,
      sentences: targets.map((s) => s.text),
    };
    const startedAt = new Date();
    const failures = new Map<number, { status: string; error: string }>();
    let output: import("./ports/graph-parser.port").ParserOutput | null = null;

    try {
      output = await this.parser.parse(parserInput);
      push("EXECUTE", `Parsed ${output.results.length} sentence(s)`, {
        adapter: this.parser.name,
        indexes: output.results.map((r) => r.index),
      });
    } catch (error) {
      if (error instanceof ParserUnavailableError) {
        for (const s of targets)
          failures.set(s.idx, { status: "unavailable", error: error.message });
        push("EXECUTE", "Parser unavailable", { error: error.message });
      } else {
        for (const s of targets)
          failures.set(s.idx, { status: "failed", error: (error as Error).message });
        push("EXECUTE", "Parsing failed", { error: (error as Error).message });
      }
    }

    if (output) {
      for (const result of output.results) {
        if (result.valid === false || result.penman === "") {
          failures.set(result.index, {
            status: "failed",
            error: "parser found no valid graph for this sentence",
          });
          push("VERIFY", `Sentence ${result.index + 1}: no valid graph from the parser`, {});
          continue;
        }
        const issues = [...validateGraph(result.nodes, result.edges)];
        if (!isBalancedParens(result.penman)) {
          issues.push({ code: "PENMAN", message: "unbalanced parentheses" });
        }
        if (issues.length > 0) {
          failures.set(result.index, {
            status: "failed",
            error: issues.map((i) => `${i.code}: ${i.message}`).join("; "),
          });
          push("VERIFY", `Graph for sentence ${result.index + 1} rejected`, { issues });
        } else {
          push("VERIFY", `Graph for sentence ${result.index + 1} passed invariants`, {
            nodes: result.nodes.length,
            edges: result.edges.length,
          });
        }
      }
    }

    const adapterName = this.parser.name;
    const sentenceIds = new Map<number, string>();
    for (const s of targets) sentenceIds.set(s.idx, s.id);
    // Only successful graphs are stored; failures get their status row so the UI
    // shows why a sentence has no graph.
    const successes = output
      ? { results: output.results.filter((r) => !failures.has(r.index)) }
      : { results: [] };
    if (successes.results.length > 0 || failures.size > 0) {
      await this.repository.upsertGraphs(
        sentenceIds,
        successes as import("./ports/graph-parser.port").ParserOutput,
        adapterName,
        failures,
      );
    }

    const runId = await this.repository.recordRun({ documentId, adapter: adapterName, steps });
    push("COMMIT", "Graphs stored, run recorded", { runId });

    const detail = await this.getDocument(documentId, userId);
    return { runId, detail };
  }

  async getTrace(documentId: string, runId: string, userId: string): Promise<ParseTrace> {
    const found = await this.repository.getDocument(documentId, userId);
    if (!found) throw notFound();
    const run = await this.repository.getRun(documentId, runId);
    if (!run) throw notFound();
    return {
      documentId,
      runId,
      adapter: run.adapter,
      startedAt: run.startedAt.toISOString(),
      steps: run.steps as TraceStep[],
    };
  }

  async listRuns(
    documentId: string,
    userId: string,
  ): Promise<Array<{ id: string; adapter: string; startedAt: string }>> {
    const found = await this.repository.getDocument(documentId, userId);
    if (!found) throw notFound();
    const runs = await this.repository.listRuns(documentId);
    return runs.map((r) => ({
      id: r.id,
      adapter: r.adapter,
      startedAt: r.startedAt.toISOString(),
    }));
  }

  // The prompt bar: the request is registered and nothing more, for now. The
  // model pipeline will consume these; status stays "received" until then.
  async createPrompt(documentId: string, userId: string, text: string): Promise<PromptRecord> {
    const found = await this.repository.getDocument(documentId, userId);
    if (!found) throw notFound();
    const row = await this.repository.createPrompt({ documentId, userId, text });
    return promptRecordSchema.parse({
      id: row.id,
      documentId: row.documentId,
      text: row.text,
      status: "received",
      createdAt: row.createdAt.toISOString(),
    });
  }

  async listPrompts(documentId: string, userId: string): Promise<PromptRecord[]> {
    const found = await this.repository.getDocument(documentId, userId);
    if (!found) throw notFound();
    const rows = await this.repository.listPrompts(documentId, userId);
    return rows.map((row) =>
      promptRecordSchema.parse({
        id: row.id,
        documentId: row.documentId,
        text: row.text,
        status: "received",
        createdAt: row.createdAt.toISOString(),
      }),
    );
  }

  private toSummary(
    document: {
      id: string;
      title: string;
      source: string;
      text: string;
      createdAt: Date;
      updatedAt: Date;
    },
    sentenceCount: number,
    textForCount?: string,
  ): DocumentSummary {
    return documentSummarySchema.parse({
      id: document.id,
      title: document.title,
      source: document.source === "pasted" ? "pasted" : "written",
      sentenceCount,
      wordCount: wordCount(textForCount ?? document.text),
      createdAt: document.createdAt.toISOString(),
      updatedAt: document.updatedAt.toISOString(),
    });
  }
}

function pendingGraph(
  sentenceId: string,
  sentenceIndex: number,
  sentenceText: string,
): SentenceGraph {
  return {
    sentenceId,
    sentenceIndex,
    sentenceText,
    status: "pending",
    nodes: [],
    edges: [],
    words: [],
    alignment: {},
  };
}

const MAX_ANALYSIS_SENTENCES = 60;

function notFound(): HttpException {
  return new HttpException({ code: "NOT_FOUND", message: "No such document" }, 404);
}
