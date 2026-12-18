// PENMAN -> the nodes and edges the web graph draws. The same projection as
// platform/tools/build_dataset_bundle.py (`project`): the top node is the root, a concept ending in
// -NN is an event, names and a few well-known concepts are entities, and constants (a number, a
// string, `-`, a value such as `state`) become attribute nodes.
import type { GraphEdge, GraphNode } from "@semproj/contracts";

const ENTITY_CONCEPTS = new Set([
  "person",
  "organization",
  "city",
  "country",
  "state",
  "nation",
  "continent",
  "river",
  "mountain",
  "company",
  "university",
  "date-entity",
  "monetary-quantity",
  "thing",
  "animal",
  "planet",
  "language",
  "religious-group",
  "ethnic-group",
]);
const EVENT = /-\d\d$/;
const TOKEN = /\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+/g;

export function projectPenman(penman: string): { nodes: GraphNode[]; edges: GraphEdge[] } | null {
  const tokens = penman.match(TOKEN);
  if (!tokens || tokens[0] !== "(") return null;

  // Variables are declared as `( var / concept`; a bare token that is one of them is a reference.
  const declared = new Set<string>();
  for (let i = 0; i + 2 < tokens.length; i++) {
    if (tokens[i] === "(" && tokens[i + 2] === "/") declared.add(tokens[i + 1]!);
  }

  const concepts = new Map<string, string>();
  const triples: Array<{ src: string; role: string; tgt: string; isVar: boolean }> = [];
  let pos = 0;
  let top = "";

  const node = (): string | null => {
    if (tokens[pos] !== "(") return null;
    pos += 1;
    const variable = tokens[pos++];
    if (!variable || tokens[pos++] !== "/") return null;
    const concept = tokens[pos++];
    if (!concept || concept === "(" || concept === ")") return null;
    concepts.set(variable, concept);
    while (pos < tokens.length && tokens[pos] !== ")") {
      const role = tokens[pos++]!;
      if (!role.startsWith(":")) return null;
      const next = tokens[pos];
      if (next === undefined) return null;
      if (next === "(") {
        const child = node();
        if (child === null) return null;
        triples.push({ src: variable, role, tgt: child, isVar: true });
      } else {
        pos += 1;
        triples.push({ src: variable, role, tgt: next, isVar: declared.has(next) });
      }
    }
    if (tokens[pos] !== ")") return null;
    pos += 1;
    return variable;
  };

  const first = node();
  if (first === null || pos !== tokens.length) return null;
  top = first;

  const hasName = new Set(triples.filter((t) => t.role === ":name").map((t) => t.src));
  const nodes: GraphNode[] = [];
  for (const [id, label] of concepts) {
    const kind =
      id === top
        ? "root"
        : EVENT.test(label)
          ? "event"
          : ENTITY_CONCEPTS.has(label) || hasName.has(id)
            ? "entity"
            : "concept";
    nodes.push({ id, label, kind });
  }
  const edges: GraphEdge[] = [];
  for (const t of triples) {
    if (t.isVar) {
      edges.push({ from: t.src, to: t.tgt, role: t.role });
    } else {
      const id = `${t.src}${t.role}${nodes.length}`;
      nodes.push({ id, label: t.tgt.replace(/^"|"$/g, ""), kind: "attribute" });
      edges.push({ from: t.src, to: id, role: t.role });
    }
  }
  return { nodes, edges };
}
