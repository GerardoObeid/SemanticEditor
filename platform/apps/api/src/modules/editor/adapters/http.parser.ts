// HTTP adapter for the future model server: POST /parse with { text, sentences },
// answer { results: [{ index, penman, nodes, edges }] } (see the port). Any
// failure outside that shape becomes ParserUnavailableError, mapped to
// 503 PARSER_UNAVAILABLE by the controller.
import type { GraphNode } from "@semproj/contracts";
import type { GraphParser, ParserInput, ParserOutput, ParserSentenceResult } from "../ports/graph-parser.port";
import { ParserUnavailableError } from "../ports/graph-parser.port";
import { placeholderSentenceGraph } from "../domain/placeholder-graph";

export class HttpParser implements GraphParser {
  readonly name: string;

  constructor(private readonly baseUrl: string) {
    this.name = `http(${baseUrl})`;
  }

  async parse(input: ParserInput): Promise<ParserOutput> {
    let response: Response;
    try {
      response = await fetch(new URL("/parse", this.baseUrl), {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(input),
        signal: AbortSignal.timeout(600_000),
      });
    } catch (error) {
      throw new ParserUnavailableError(`parser server unreachable: ${(error as Error).message}`);
    }
    if (!response.ok) {
      throw new ParserUnavailableError(`parser server answered ${response.status}`);
    }
    const body = (await response.json()) as { results?: unknown };
    if (!Array.isArray(body.results)) {
      throw new ParserUnavailableError("parser server response has no results array");
    }
    const results: ParserSentenceResult[] = [];
    for (const item of body.results) {
      const r = item as Partial<ParserSentenceResult>;
      if (typeof r.index !== "number" || typeof r.penman !== "string" || !Array.isArray(r.nodes) || !Array.isArray(r.edges)) {
        throw new ParserUnavailableError("parser server response has an invalid result entry");
      }
      // valid === false (or an empty penman) is a failed sentence, not a parsed one:
      // the editor marks it failed; it is never stored as a graph.
      const valid = r.valid !== false && r.penman !== "";
      results.push({ index: r.index, penman: r.penman, nodes: valid ? markRoot(r.penman, r.nodes) : r.nodes, edges: r.edges, valid });
    }
    // Every sentence must come back; missing ones fall back to the placeholder
    // so the editor never silently loses a sentence (marked placeholder: true).
    for (let index = 0; index < input.sentences.length; index += 1) {
      if (!results.some((r) => r.index === index)) {
        results.push(placeholderSentenceGraph(input.sentences[index] ?? "", index));
      }
    }
    return { results: results.sort((a, b) => a.index - b.index) };
  }
}

// PENMAN's top variable is the graph's root. The parser does not mark it, so the
// adapter does: the node becomes kind "root" and keeps its own kind in meta.
function markRoot(penman: string, nodes: GraphNode[]): GraphNode[] {
  const top = /^\(\s*([^\s/()]+)\s*\//.exec(penman)?.[1];
  if (!top) return nodes;
  return nodes.map((node) =>
    node.id === top && node.kind !== "root"
      ? { ...node, kind: "root" as const, meta: { ...node.meta, parsedKind: node.kind } }
      : node,
  );
}
