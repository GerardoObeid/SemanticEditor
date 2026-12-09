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

function inline(value: Value): string {
  if (typeof value === "string") return value;
  if (value.pairs.length === 0) return head(value) + ")";
  return head(value) + value.pairs.map((p) => ` ${p.role} ${inline(p.value)}`).join("") + ")";
}

function render(node: PenmanNode, depth: number): string {
  if (node.pairs.length === 0) return head(node) + ")";
  const nested = node.pairs.some((p) => typeof p.value !== "string" && p.value.pairs.length > 0);
  if (!nested) return inline(node);
  const pad = "   ".repeat(depth + 1);
  const lines = node.pairs.map((p) => {
    const value = typeof p.value === "string" ? p.value : render(p.value, depth + 1);
    return `${pad}${p.role} ${value}`;
  });
  return `${head(node)}\n${lines.join("\n")})`;
}
