import type { ReactNode } from "react";
import type { GraphEdge, GraphNode } from "@semproj/contracts";

// The PENMAN source of the same sentence (SEMPROJ d0218-s015), as the platform
// stores it: the graph view is a projection of this form.
export const DEMO_PENMAN = `(s15p / pay-01
    :ARG0 (s15p2 / person
        :refer-person 2nd
        :refer-number singular)
    :ARG1 (s15a / attention)
    :ARG2 (s15a2 / and
        :op1 (s15h / hit
            :mod (s15r / recent)
            :refer-number plural)
        :op2 (s15c / classic
            :mod (s15t / timeless)
            :refer-number plural)
        :op3 (s15g / gem
            :ARG0-of (s15s / surprise-01
                :ARG1 (s15a3 / audience)
                :aspect performance)
            :ARG0-of (s15d / delight-01
                :ARG1 s15a3
                :aspect performance)
            :mod (s15l / lesser-known)
            :refer-number plural))
    :aspect performance
    :mode imperative)`;

// Static demo graph for the landing page: the AMR-style parse of
// "Pay attention to recent hits, timeless classics, and even lesser-known gems
// that could surprise and delight the audience." (SEMPROJ d0218-s015).
// Hand-laid-out so the landing shows the real shape of a sentence graph.

const KIND_COLORS: Record<GraphNode["kind"], string> = {
  root: "#1b365d",
  event: "#c0392b",
  entity: "#1e7d46",
  concept: "#4a6fa5",
  attribute: "#8a6d3b",
};

// Nodes carry their grammatical/semantic features (aspect, mode, person, number)
// as small chips under the box: the landing shows that parsing keeps everything,
// not just the skeleton.
type DemoNode = GraphNode & { attrs?: string[] };

const DEMO_NODES: DemoNode[] = [
  { id: "pay", label: "pay-01", kind: "root", attrs: ["aspect: performance", "mode: imperative"] },
  { id: "person", label: "person", kind: "entity", attrs: ["person: 2nd", "number: singular"] },
  { id: "attention", label: "attention", kind: "concept" },
  { id: "and", label: "and", kind: "concept" },
  { id: "hit", label: "hit", kind: "entity", attrs: ["number: plural"] },
  { id: "classic", label: "classic", kind: "entity", attrs: ["number: plural"] },
  { id: "gem", label: "gem", kind: "entity", attrs: ["number: plural"] },
  { id: "recent", label: "recent", kind: "attribute" },
  { id: "timeless", label: "timeless", kind: "attribute" },
  { id: "lesser", label: "lesser-known", kind: "attribute" },
  { id: "surprise", label: "surprise-01", kind: "event", attrs: ["aspect: performance"] },
  { id: "delight", label: "delight-01", kind: "event", attrs: ["aspect: performance"] },
  { id: "audience", label: "audience", kind: "entity" },
];

const DEMO_EDGES: GraphEdge[] = [
  { from: "pay", to: "person", role: ":ARG0" },
  { from: "pay", to: "attention", role: ":ARG1" },
  { from: "pay", to: "and", role: ":ARG2" },
  { from: "and", to: "hit", role: ":op1" },
  { from: "and", to: "classic", role: ":op2" },
  { from: "and", to: "gem", role: ":op3" },
  { from: "hit", to: "recent", role: ":mod" },
  { from: "classic", to: "timeless", role: ":mod" },
  { from: "gem", to: "lesser", role: ":mod" },
  { from: "gem", to: "surprise", role: ":ARG0-of" },
  { from: "gem", to: "delight", role: ":ARG0-of" },
  { from: "surprise", to: "audience", role: ":ARG1" },
  { from: "delight", to: "audience", role: ":ARG1" },
];

const W = 116;
const H = 40;
const POSITIONS: Record<string, { x: number; y: number }> = {
  pay: { x: 380, y: 16 },
  person: { x: 60, y: 128 },
  attention: { x: 226, y: 128 },
  and: { x: 420, y: 128 },
  hit: { x: 150, y: 244 },
  classic: { x: 330, y: 244 },
  gem: { x: 520, y: 244 },
  recent: { x: 40, y: 362 },
  timeless: { x: 250, y: 362 },
  lesser: { x: 430, y: 362 },
  surprise: { x: 590, y: 362 },
  delight: { x: 760, y: 362 },
  audience: { x: 675, y: 478 },
};

export function LandingDemoGraph() {
  return (
    <svg viewBox="0 0 920 540" className="demo-graph" role="img" aria-label="Example semantic graph of a sentence">
      <defs>
        <marker id="demo-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#9aa5b1" />
        </marker>
      </defs>
      {DEMO_EDGES.map((edge) => {
        const from = POSITIONS[edge.from]!;
        const to = POSITIONS[edge.to]!;
        const x1 = from.x + W / 2;
        const y1 = from.y + H;
        const x2 = to.x + W / 2;
        const y2 = to.y;
        const midY = (y1 + y2) / 2;
        const d = `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`;
        return (
          <g key={`${edge.from}-${edge.role}-${edge.to}`}>
            <path d={d} fill="none" stroke="#9aa5b1" strokeWidth={1.5} markerEnd="url(#demo-arrow)" className="demo-edge" />
            <text x={(x1 + x2) / 2 + 6} y={midY - 5} className="demo-edge-label">
              {edge.role}
            </text>
          </g>
        );
      })}
      {DEMO_NODES.map((node) => {
        const pos = POSITIONS[node.id]!;
        const color = KIND_COLORS[node.kind];
        const cx = pos.x + W / 2;
        return (
          <g key={node.id}>
            <rect
              x={pos.x}
              y={pos.y}
              width={W}
              height={H}
              rx={10}
              fill="#fff"
              stroke={color}
              strokeWidth={node.kind === "root" ? 2.5 : 1.5}
            />
            <text x={cx} y={pos.y + 18} textAnchor="middle" className="demo-node-label">
              {node.label}
            </text>
            <text x={cx} y={pos.y + 32} textAnchor="middle" className="demo-node-kind" fill={color}>
              {node.kind}
            </text>
            {(node.attrs ?? []).map((attr, j) => {
              const w = attr.length * 5.2 + 14;
              const y = pos.y + H + 5 + j * 17;
              return (
                <g key={attr}>
                  <rect x={cx - w / 2} y={y} width={w} height={14} rx={7} fill="#faf3e0" stroke="#d9c78a" strokeWidth={1} />
                  <text x={cx} y={y + 10} textAnchor="middle" className="demo-attr">
                    {attr}
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

// Syntax-colored PENMAN view: roles in blue, variables muted, concepts bold,
// attribute values in amber. Whitespace is preserved verbatim.
export function PenmanView({ code }: { code: string }) {
  const tokens = code.split(/(\s+)/);
  let prevMeaningful = "";
  const out: ReactNode[] = [];
  tokens.forEach((token, i) => {
    if (/^\s+$/.test(token) || token === "") {
      out.push(token);
      return;
    }
    let className = "pen-term";
    if (token === "(" || token === ")") className = "pen-punct";
    else if (token.startsWith(":")) className = "pen-role";
    else if (/^"/i.test(token) || /"$/.test(token)) className = "pen-string";
    else if (prevMeaningful === "/") className = "pen-concept";
    else if (/^s\d/i.test(token)) className = "pen-var";
    else if (/^(2nd|3rd|singular|plural|performance|imperative|habitual|state|-)$/.test(token)) className = "pen-value";
    prevMeaningful = token;
    out.push(
      <span key={i} className={className}>
        {token}
      </span>,
    );
  });
  return <pre className="demo-penman">{out}</pre>;
}
