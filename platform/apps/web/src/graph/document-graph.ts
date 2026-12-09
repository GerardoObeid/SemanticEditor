import type { GraphEdge, GraphNode, SentenceGraph } from "@semproj/contracts";
import { formatPenman } from "./format-penman";

// The whole document as one graph. Each sentence gets an anchor node; the
// document root points at every anchor (:sentence) and the anchors are chained
// in reading order (:next), so every sentence is connected. A parsed sentence's
// own graph hangs off its anchor (:root), with node ids prefixed per sentence.
export function buildDocumentGraph(
  title: string,
  sentences: SentenceGraph[],
): { nodes: GraphNode[]; edges: GraphEdge[] } {
  const nodes: GraphNode[] = [{ id: "doc", label: title || "document", kind: "root" }];
  const edges: GraphEdge[] = [];
  let previous: string | null = null;

  sentences.forEach((sentence, i) => {
    const anchor = `sent-${i}`;
    nodes.push({
      id: anchor,
      label: `sentence ${i + 1}`,
      kind: "concept",
      meta: { status: sentence.status },
    });
    edges.push({ from: "doc", to: anchor, role: ":sentence" });
    if (previous) edges.push({ from: previous, to: anchor, role: ":next" });
    previous = anchor;

    const sentenceRoot = sentence.nodes.find((n) => n.kind === "root") ?? sentence.nodes[0];
    if (!sentenceRoot) return;
    const prefix = `s${i}:`;
    for (const node of sentence.nodes) nodes.push({ ...node, id: prefix + node.id });
    for (const edge of sentence.edges) {
      edges.push({ from: prefix + edge.from, to: prefix + edge.to, role: edge.role });
    }
    edges.push({ from: anchor, to: prefix + sentenceRoot.id, role: ":root" });
  });

  return { nodes, edges };
}

// PENMAN for the document: each sentence's own PENMAN, in order. Sentences
// without a graph say so instead of being dropped.
export function documentPenman(sentences: SentenceGraph[]): string {
  return sentences
    .map((s, i) => {
      const header = `# Sentence ${i + 1}${s.status === "parsed" ? "" : ` (${s.status})`}`;
      return `${header}\n${s.penman ? formatPenman(s.penman) : "(no graph yet)"}`;
    })
    .join("\n\n");
}
