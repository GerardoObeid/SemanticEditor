// The port the editor depends on. The real UMR parser (SEMPROJ's BART model and
// later pipeline) will implement it behind an HTTP adapter; today a fixture
// adapter keeps the whole platform working without the models.
import type { DocumentAnalysis, GraphEdge, GraphNode } from "@semproj/contracts";

export interface ParserSentenceResult {
  index: number;
  penman: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  // Optional: false when the parser found no valid graph for this sentence.
  valid?: boolean;
  // Optional: word alignment of a whole-document analysis (see the contract).
  words?: string[];
  alignment?: Record<string, number[]>;
}

export interface ParserInput {
  text: string;
  sentences: string[];
}

export interface ParserOutput {
  results: ParserSentenceResult[];
}

export interface GraphParser {
  readonly name: string;
  parse(input: ParserInput): Promise<ParserOutput>;
  // Optional: whole-document analysis (graphs, alignments, document-level links).
  analyzeDocument?(input: DocumentAnalysisInput): Promise<DocumentAnalysis>;
}

export interface DocumentAnalysisInput {
  text: string;
  sentences: string[];
}

// The parser refused the request (for example 413 too long, 422 invalid input); its status is kept.
export class ParserRejectedError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = "ParserRejectedError";
  }
}

export class ParserUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ParserUnavailableError";
  }
}
