import type { GraphEdge, GraphNode, SentenceGraph, StoredAnalysis } from "@semproj/contracts";
import { formatPenman } from "./format-penman";

// The whole document as one graph. Each sentence gets an anchor node; the
// document root points at every anchor (:sentence) and the anchors are chained
// in reading order (:next), so every sentence is connected. A parsed sentence's
// own graph hangs off its anchor (:root), with node ids prefixed per sentence.
export function buildDocumentGraph(
  title: string,
  sentences: Array<{ nodes: GraphNode[]; edges: GraphEdge[]; status?: string }>,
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
      meta: { status: sentence.status ?? "parsed" },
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

// The document-level links of an analysis, drawn between the nodes of the whole-document graph.
// Variables are unique across the document, so each one maps to its prefixed node id.
export type LinkType = "temporal" | "modal" | "coref" | "sameEvent" | "relations";
export interface DocLink {
  from: string;
  to: string;
  type: LinkType;
  label: string;
}

export const LINK_TYPES: Array<{ type: LinkType; label: string }> = [
  { type: "temporal", label: "Temporal" },
  { type: "modal", label: "Modal" },
  { type: "coref", label: "Same entity" },
  { type: "sameEvent", label: "Same event" },
  { type: "relations", label: "Relations" },
];

// The document-level annotation as the editor's analysis and the dataset bundle store it. The
// dataset file writes the same-event key as same_event; both are accepted.
export interface LinkAnnotation {
  temporal?: Array<{ event: string; rel: string; other: string }>;
  modal?: Array<{ source: string; strength: string; event: string }>;
  coref?: string[][];
  sameEvent?: string[][];
  same_event?: string[][];
  relations?: Array<{ rel: string; from: string; to: string; cue?: string | null }>;
}

export function documentLinks(
  annotation: LinkAnnotation | StoredAnalysis["annotation"],
  sentences: Array<{ nodes: GraphNode[] }>,
): DocLink[] {
  const a = annotation as LinkAnnotation;
  const prefixed = new Map<string, string>();
  sentences.forEach((sentence, i) => {
    for (const node of sentence.nodes) prefixed.set(node.id, `s${i}:${node.id}`);
  });
  const out: DocLink[] = [];
  const push = (type: LinkType, a: string, b: string, label: string) => {
    const from = prefixed.get(a);
    const to = prefixed.get(b);
    if (from && to && from !== to) out.push({ from, to, type, label });
  };
  for (const t of a.temporal ?? []) push("temporal", t.event, t.other, t.rel);
  // The author is not a node: author-level modal links are listed in the panel, not drawn.
  for (const m of a.modal ?? []) {
    if (m.source !== "author") push("modal", m.source, m.event, m.strength);
  }
  for (const chain of a.coref ?? []) {
    for (let k = 1; k < chain.length; k++) push("coref", chain[k - 1]!, chain[k]!, "same entity");
  }
  for (const chain of a.sameEvent ?? a.same_event ?? []) {
    for (let k = 1; k < chain.length; k++)
      push("sameEvent", chain[k - 1]!, chain[k]!, "same event");
  }
  for (const r of a.relations ?? []) push("relations", r.from, r.to, r.rel);
  return out;
}
