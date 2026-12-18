import type { GraphEdge, GraphNode, SentenceGraph, StoredAnalysis } from "@semproj/contracts";
import { formatPenman } from "./format-penman";

// The whole document as one graph. Each sentence gets an anchor node; the
// document root points at every anchor (:sentence) and the anchors are chained
// in reading order (:next), so every sentence is connected. A parsed sentence's
// own graph hangs off its anchor (:root), with node ids prefixed per sentence.
export function buildDocumentGraph(
  title: string,
  sentences: Array<{
    nodes: GraphNode[];
    edges: GraphEdge[];
    status?: string;
    // the aligned words of each node, from either the editor's or the dataset's form
    words?: string[];
    alignment?: Record<string, number[]>;
    alignments?: Array<{ node: string; words: string }> | null;
  }>,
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
    for (const node of sentence.nodes) {
      const span = alignedWords(sentence, node.id);
      nodes.push({
        ...node,
        id: prefix + node.id,
        ...(span ? { meta: { ...node.meta, words: span } } : {}),
      });
    }
    for (const edge of sentence.edges) {
      edges.push({ from: prefix + edge.from, to: prefix + edge.to, role: edge.role });
    }
    edges.push({ from: anchor, to: prefix + sentenceRoot.id, role: ":root" });
  });

  return { nodes, edges };
}

// The document in the layout of the UMR files: per sentence its words, its graph (one relation per
// line), its word alignments and its document-level block. A link sits in the sentence of its
// newer end and is written (parent :rel child); temporal links {event, rel, other} become
// (other :rel event), as in the release. Discourse relations (cause, condition, contrast) have no
// place in the UMR block and are not written here.
export function documentPenman(
  sentences: SentenceGraph[],
  annotation?: StoredAnalysis["annotation"] | null,
): string {
  const sentenceOf = new Map<string, number>();
  sentences.forEach((s, i) => {
    for (const node of s.nodes) sentenceOf.set(node.id, i + 1);
  });
  const of = (v: string) => sentenceOf.get(v) ?? Number(/^s(\d+)/.exec(v)?.[1] ?? 1);
  const blocks = new Map<number, Record<"temporal" | "modal" | "coref", string[]>>();
  const put = (kind: "temporal" | "modal" | "coref", a: string, b: string, line: string) => {
    const n = Math.max(of(a), of(b));
    const entry = blocks.get(n) ?? { temporal: [], modal: [], coref: [] };
    entry[kind].push(line);
    blocks.set(n, entry);
  };
  if (annotation) {
    for (const t of annotation.temporal ?? [])
      put("temporal", t.other, t.event, `(${t.other} :${t.rel} ${t.event})`);
    for (const m of annotation.modal ?? [])
      put("modal", m.source, m.event, `(${m.source} :${m.strength} ${m.event})`);
    const chains: Array<[string, string[][]]> = [
      ["same-entity", annotation.coref ?? []],
      ["same-event", annotation.sameEvent ?? []],
    ];
    for (const [rel, list] of chains) {
      for (const chain of list) {
        const ordered = [...chain].sort((x, y) => of(x) - of(y));
        for (let k = 1; k < ordered.length; k++) {
          put("coref", ordered[k - 1]!, ordered[k]!, `(${ordered[k - 1]} :${rel} ${ordered[k]})`);
        }
      }
    }
  }
  return sentences
    .map((s, i) => {
      const n = i + 1;
      const out = [`# :: snt${n}${s.status === "parsed" ? "" : ` (${s.status})`}`];
      if (s.words.length > 0) {
        out.push(`Index: ${s.words.map((_, k) => k + 1).join(" ")}`);
        out.push(`Words: ${s.words.join(" ")}`);
      } else {
        out.push(`Text: ${s.sentenceText}`);
      }
      out.push("", "# sentence level graph:", s.penman ? formatPenman(s.penman) : "(no graph yet)");
      out.push("", "# alignment:");
      // In sentence order: by first word, then last word; nodes with no word (0-0) go last.
      const aligned = Object.entries(s.alignment).sort(([, x], [, y]) => {
        const [a1 = 0, b1 = 0] = x;
        const [a2 = 0, b2 = 0] = y;
        return a1 === 0 || a2 === 0 ? Number(a1 === 0) - Number(a2 === 0) : a1 - a2 || b1 - b2;
      });
      out.push(
        ...(aligned.length > 0
          ? aligned.map(([v, [a, b]]) => `${v}: ${a}-${b}`)
          : ["(not computed: analyse the document)"]),
      );
      out.push("", "# document level annotation:");
      if (!annotation) {
        out.push("(not computed: analyse the document)");
      } else {
        const block = blocks.get(n);
        const body = [`(s${n}s0 / sentence`];
        for (const kind of ["temporal", "modal", "coref"] as const) {
          const items = block?.[kind] ?? [];
          if (items.length > 0) body.push(`    :${kind} (${items.join("\n            ")})`);
        }
        out.push(body.join("\n") + ")");
      }
      return out.join("\n");
    })
    .join("\n\n\n");
}

// The words a node is aligned to, as text; "" when it has none.
function alignedWords(
  sentence: {
    words?: string[];
    alignment?: Record<string, number[]>;
    alignments?: Array<{ node: string; words: string }> | null;
  },
  node: string,
): string {
  const stored = sentence.alignments?.find((a) => a.node === node);
  if (stored) return stored.words;
  const [start = 0, end = 0] = sentence.alignment?.[node] ?? [];
  return start > 0 && sentence.words ? sentence.words.slice(start - 1, end).join(" ") : "";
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
