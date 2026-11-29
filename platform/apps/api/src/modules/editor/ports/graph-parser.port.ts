// The port the editor depends on. The real UMR parser (SEMPROJ's BART model and
// later pipeline) will implement it behind an HTTP adapter; today a fixture
// adapter keeps the whole platform working without the models.
import type { GraphEdge, GraphNode } from "@semproj/contracts";

export interface ParserSentenceResult {
  index: number;
  penman: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  // Optional: false when the parser found no valid graph for this sentence.
  valid?: boolean;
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
}

export class ParserUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ParserUnavailableError";
  }
}
