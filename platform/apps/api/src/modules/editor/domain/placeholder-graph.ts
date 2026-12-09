// Deterministic placeholder graphs so the platform is usable before the models
// exist. NOT a parser: it draws a toy structure from the words so the editor,
// the visualization and the debug mode can be developed end to end. The trace
// marks every graph it produces as placeholder.
import type { GraphEdge, GraphNode } from "@semproj/contracts";
import type { ParserInput, ParserOutput, ParserSentenceResult } from "../ports/graph-parser.port";

const STOPWORDS = new Set([
  "the",
  "a",
  "an",
  "and",
  "or",
  "but",
  "of",
  "to",
  "in",
  "on",
  "at",
  "for",
  "with",
  "by",
  "from",
  "is",
  "are",
  "was",
  "were",
  "be",
  "been",
  "it",
  "this",
  "that",
  "these",
  "those",
  "as",
  "not",
]);

export function placeholderSentenceGraph(sentence: string, index: number): ParserSentenceResult {
  const nodes: GraphNode[] = [];
  const edges: GraphEdge[] = [];
  const varName = `s${index + 1}`;

  nodes.push({ id: "d", label: "document", kind: "root" });
  nodes.push({
    id: varName,
    label: "event-01",
    kind: "event",
    meta: { placeholder: true, sentence: index + 1 },
  });
  edges.push({ from: "d", to: varName, role: `:snt${index + 1}` });

  const words = sentence
    .replace(/[^\p{L}\p{N}\s'-]/gu, " ")
    .split(/\s+/)
    .filter((w) => w.length > 2 && !STOPWORDS.has(w.toLowerCase()));
  const seen = new Map<string, string>();
  words.slice(0, 6).forEach((word, i) => {
    const key = word.toLowerCase();
    let id = seen.get(key);
    if (!id) {
      id = `c${index + 1}_${i + 1}`;
      seen.set(key, id);
      nodes.push({
        id,
        label: key,
        kind: /^[A-Z]/.test(word) ? "entity" : "concept",
        meta: { placeholder: true },
      });
    }
    edges.push({ from: varName, to: id, role: i === 0 ? ":ARG0" : ":ARG1" });
  });

  return {
    index,
    penman: `(${varName} / placeholder :text ${JSON.stringify(sentence)})`,
    nodes,
    edges,
  };
}

export function placeholderParse(input: ParserInput): ParserOutput {
  return {
    results: input.sentences.map((sentence, index) => placeholderSentenceGraph(sentence, index)),
  };
}
