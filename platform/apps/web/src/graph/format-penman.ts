// Display-only PENMAN pretty-printer: top-down, one role per line, three spaces
// per level, as in the PENMAN literature. Small graphs stay on one line. The
// stored PENMAN is never changed; if the text does not parse, it is shown as is.

type Value = string | PenmanNode;
interface PenmanNode {
  variable: string;
  concept?: string;
  pairs: Array<{ role: string; value: Value }>;
}

const TOKEN = /\(|\)|\/|"(?:[^"\\]|\\.)*"|:[^\s()/]+|[^\s()/]+/g;

export function formatPenman(penman: string | undefined): string {
  if (!penman) return "";
  const tokens = penman.match(TOKEN) ?? [];
  let pos = 0;

  const peek = () => tokens[pos];
  const next = () => tokens[pos++];

  function parseNode(): PenmanNode {
    if (next() !== "(") throw new Error("expected (");
    const variable = next();
    if (variable === undefined || variable === ")" || variable === "(")
      throw new Error("expected variable");
    const node: PenmanNode = { variable, pairs: [] };
    if (peek() === "/") {
      next();
      const concept = next();
      if (concept === undefined) throw new Error("expected concept");
      node.concept = concept;
    }
    while (peek() !== undefined && peek() !== ")") {
      const role = next()!;
      if (!role.startsWith(":")) throw new Error("expected role");
      if (peek() === "(") {
        node.pairs.push({ role, value: parseNode() });
      } else {
        const value = next();
        if (value === undefined || value === ")") throw new Error("expected value");
        node.pairs.push({ role, value });
      }
    }
    if (next() !== ")") throw new Error("expected )");
    return node;
  }

  try {
    const root = parseNode();
    if (pos !== tokens.length) return penman;
    return render(root, 0);
  } catch {
    return penman;
  }
}

function head(node: PenmanNode): string {
  return `(${node.variable}${node.concept !== undefined ? ` / ${node.concept}` : ""}`;
}

// One relation per line, one indent step (four spaces) per level.
function render(node: PenmanNode, depth: number): string {
  if (node.pairs.length === 0) return head(node) + ")";
  const pad = "    ".repeat(depth + 1);
  const lines = node.pairs.map((p) => {
    const value = typeof p.value === "string" ? p.value : render(p.value, depth + 1);
    return `${pad}${p.role} ${value}`;
  });
  return `${head(node)}\n${lines.join("\n")})`;
}

// The same text with a narrower indent: every nesting level moves in by `step` spaces instead of
// the layout's own width. For narrow columns, where the full layout runs off the edge.
export function compactPenman(text: string, step = 2): string {
  const lines = text.split("\n");
  const widths = [
    ...new Set(lines.filter((l) => l.trim()).map((l) => l.length - l.trimStart().length)),
  ].sort((a, b) => a - b);
  const level = new Map(widths.map((w, i) => [w, i]));
  return lines
    .map((l) => {
      if (!l.trim()) return l;
      return " ".repeat((level.get(l.length - l.trimStart().length) ?? 0) * step) + l.trimStart();
    })
    .join("\n");
}
