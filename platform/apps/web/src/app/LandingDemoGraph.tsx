import type { ReactNode } from "react";

// Hero graph: the sentence graph of "Once upon a time there was a big green
// caterpillar." (document d0185, sentence 1). Hand-laid-out so the landing shows
// the real shape of a sentence graph. It draws once on load; with reduced motion
// the CSS shows the finished graph at once (see styles.css, "landing").

const W = 130;
const H = 42;

type HeroNode = {
  id: string;
  label: string;
  kind: "event" | "entity" | "attribute";
  x: number;
  y: number;
};

const HERO_NODES: HeroNode[] = [
  { id: "e", label: "exist-91", kind: "event", x: 175, y: 16 },
  { id: "c", label: "caterpillar", kind: "entity", x: 40, y: 140 },
  { id: "t", label: "time", kind: "entity", x: 290, y: 140 },
  { id: "b", label: "big", kind: "attribute", x: 0, y: 262 },
  { id: "g", label: "green", kind: "attribute", x: 150, y: 262 },
  { id: "p", label: "past", kind: "attribute", x: 290, y: 262 },
];

const HERO_EDGES: Array<{ from: string; to: string; role: string }> = [
  { from: "e", to: "c", role: ":ARG2" },
  { from: "e", to: "t", role: ":temporal" },
  { from: "c", to: "b", role: ":mod" },
  { from: "c", to: "g", role: ":mod" },
  { from: "t", to: "p", role: ":mod" },
];

const KIND_STROKE: Record<HeroNode["kind"], string> = {
  event: "#0a2540",
  entity: "#009de0",
  attribute: "#55606e",
};

const pos = (id: string) => HERO_NODES.find((n) => n.id === id)!;

// Each step of the draw is timed so the whole graph lands in about 1.6 s.
const EDGE_DELAY = (i: number) => `${0.35 + i * 0.22}s`;
const NODE_DELAY = (i: number) => `${0.1 + i * 0.2}s`;

export function LandingDemoGraph() {
  return (
    <svg
      viewBox="0 0 480 330"
      className="hero-graph"
      role="img"
      aria-label="Semantic graph of the sentence: once upon a time there was a big green caterpillar"
    >
      <defs>
        <marker
          id="hero-arrow"
          viewBox="0 0 10 10"
          refX="9"
          refY="5"
          markerWidth="6"
          markerHeight="6"
          orient="auto-start-reverse"
        >
          <path d="M 0 0 L 10 5 L 0 10 z" fill="#8a96a3" />
        </marker>
      </defs>
      {HERO_EDGES.map((edge, i) => {
        const from = pos(edge.from);
        const to = pos(edge.to);
        const x1 = from.x + W / 2;
        const y1 = from.y + H;
        const x2 = to.x + W / 2;
        const y2 = to.y;
        const midY = (y1 + y2) / 2;
        const d = `M ${x1} ${y1} C ${x1} ${midY}, ${x2} ${midY}, ${x2} ${y2}`;
        return (
          <g
            key={`${edge.from}-${edge.to}`}
            className="hero-edge-group"
            style={{ animationDelay: EDGE_DELAY(i) }}
          >
            <path
              d={d}
              pathLength={1}
              fill="none"
              stroke="#8a96a3"
              strokeWidth={1.5}
              markerEnd="url(#hero-arrow)"
              className="hero-edge"
            />
            <text x={(x1 + x2) / 2 + 6} y={midY - 5} className="hero-edge-label">
              {edge.role}
            </text>
          </g>
        );
      })}
      {HERO_NODES.map((node, i) => {
        const cx = node.x + W / 2;
        return (
          <g key={node.id} className="hero-node" style={{ animationDelay: NODE_DELAY(i) }}>
            <rect
              x={node.x}
              y={node.y}
              width={W}
              height={H}
              rx={8}
              fill="#fff"
              stroke={KIND_STROKE[node.kind]}
              strokeWidth={node.kind === "event" ? 2.5 : 1.5}
            />
            <text x={cx} y={node.y + 19} textAnchor="middle" className="hero-node-label">
              {node.label}
            </text>
            <text x={cx} y={node.y + 34} textAnchor="middle" className="hero-node-kind">
              {node.kind}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

// PENMAN source with syntax colours: roles, variables, concepts and values.
// Whitespace is preserved verbatim. With `onPick`, the variables and concepts of the nodes in
// `known` can be clicked (or reached with the keyboard) to pick the node.
export function PenmanView({
  code,
  onPick,
  selected,
  known,
  highlight,
}: {
  code: string;
  onPick?: (variable: string) => void;
  selected?: string | null;
  known?: Set<string>;
  highlight?: string | null; // a node to mark, without making the nodes clickable
}) {
  const tokens = code.split(/(\s+)/);
  let prevMeaningful = "";
  let lastVar = "";
  const out: ReactNode[] = [];
  tokens.forEach((token, i) => {
    if (/^\s+$/.test(token) || token === "") {
      out.push(token);
      return;
    }
    let className = "pen-term";
    let target = "";
    const parts = /^(\(*)([^()\s]+)(\)*)$/.exec(token);
    if (token === "(" || token === ")") className = "pen-punct";
    else if (token.startsWith(":")) className = "pen-role";
    else if (/^"/i.test(token) || /"$/.test(token)) className = "pen-string";
    else if (prevMeaningful === "/") {
      className = "pen-concept";
      target = lastVar;
    } else if (/^s\d/i.test(parts ? parts[2]! : token)) {
      className = "pen-var";
      if (parts) {
        lastVar = parts[2]!;
        target = lastVar;
      }
    } else if (
      /^(2nd|3rd|singular|plural|performance|imperative|habitual|state|full-affirmative|-)$/.test(
        token,
      )
    )
      className = "pen-value";
    prevMeaningful = token;
    if (onPick && target && known?.has(target) && parts) {
      const [, open, word, close] = parts;
      out.push(
        <span key={i}>
          {open}
          <span
            className={`${className} pen-pick${selected === target ? " pen-selected" : ""}`}
            role="button"
            tabIndex={0}
            onClick={() => onPick(target)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onPick(target);
              }
            }}
          >
            {word}
          </span>
          {close}
        </span>,
      );
      return;
    }
    if (highlight && target === highlight && parts) {
      const [, open, word, close] = parts;
      out.push(
        <span key={i}>
          {open}
          <span className={`${className} pen-selected`}>{word}</span>
          {close}
        </span>,
      );
      return;
    }
    out.push(
      <span key={i} className={className}>
        {token}
      </span>,
    );
  });
  return <pre className="demo-penman">{out}</pre>;
}
