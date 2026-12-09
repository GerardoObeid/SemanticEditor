import { useEffect, useRef, useState } from "react";
import type { GraphEdge, GraphNode } from "@semproj/contracts";
import type { DocLink } from "./document-graph";

// SVG graph view. The layout is a tidy tree from the root: each node sits centred above its
// children, so lines cross little. Click a node to focus it: its neighbourhood stays bright and
// the rest fades. Click the background to clear the focus. Drag to pan. Nodes glide to their new
// positions when the graph changes. The geometry is authored at 2x so the 50% view stays readable.
const NODE_W = 240;
const NODE_H = 104;
const LEVEL_H = 220;
const GAP_X = 60;
const TOP = 40;
// Widest row of siblings inside one sentence's tree, and across the sentences of a document:
// sentences side by side, wrapping downward, so the document grows sideways more than down.
const MAX_ROW_W = 6 * (NODE_W + GAP_X);
const DOC_ROW_W = 30 * (NODE_W + GAP_X);

// Zoom ladder for the graph; 50% is the default (the geometry is authored at 2x).
export const ZOOM_LEVELS = [0.25, 0.33, 0.5, 0.75, 1] as const;
export const DEFAULT_ZOOM = 0.5;

// Node metadata that is bookkeeping, not a value to show.
const HIDDEN_META = new Set(["placeholder", "sentence", "parsedKind", "status"]);
const ATTR_SHORT_MAX = 22;

// The node's values as "key: value" pairs: a short line inside the box and the
// full list in the hover tooltip.
function nodeValues(meta: GraphNode["meta"]): { short: string; full: string } {
  const pairs = Object.entries(meta ?? {})
    .filter(
      ([key, value]) =>
        !HIDDEN_META.has(key) && value !== undefined && value !== null && typeof value !== "object",
    )
    .map(([key, value]) => `${key}: ${String(value)}`);
  const full = pairs.join(" · ");
  const short = full.length > ATTR_SHORT_MAX ? `${full.slice(0, ATTR_SHORT_MAX - 1)}…` : full;
  return { short, full };
}

const KIND_COLORS: Record<GraphNode["kind"], string> = {
  root: "#1b365d",
  event: "#c0392b",
  entity: "#1e7d46",
  concept: "#4a6fa5",
  attribute: "#8a6d3b",
};

// Where a line from a node's centre leaves its box (plus a small gap), toward (tx, ty).
function exitPoint(cx: number, cy: number, tx: number, ty: number): { x: number; y: number } {
  const dx = tx - cx;
  const dy = ty - cy;
  if (dx === 0 && dy === 0) return { x: cx, y: cy };
  const gap = 6;
  const sx = dx !== 0 ? (NODE_W / 2 + gap) / Math.abs(dx) : Infinity;
  const sy = dy !== 0 ? (NODE_H / 2 + gap) / Math.abs(dy) : Infinity;
  const t = Math.min(sx, sy);
  return { x: cx + dx * t, y: cy + dy * t };
}

const LINK_LABEL_CHARS = 6.4;
const LINK_TYPE_IDS = ["temporal", "modal", "coref", "sameEvent", "relations"] as const;

// Tidy tree: BFS from the root gives each node one parent (its first arrival); a node is
// centred over its children; nodes the root cannot reach go in a row below the tree.
function layoutTree(
  nodes: GraphNode[],
  edges: GraphEdge[],
): { positions: Map<string, { x: number; y: number }>; root: string } {
  const root = (nodes.find((n) => n.kind === "root") ?? nodes[0]!).id;
  const out = new Map<string, string[]>();
  for (const e of edges) out.set(e.from, [...(out.get(e.from) ?? []), e.to]);

  const depth = new Map<string, number>([[root, 0]]);
  const tree = new Map<string, string[]>();
  const queue = [root];
  while (queue.length > 0) {
    const current = queue.shift()!;
    for (const child of out.get(current) ?? []) {
      if (depth.has(child)) continue;
      depth.set(child, depth.get(current)! + 1);
      tree.set(current, [...(tree.get(current) ?? []), child]);
      queue.push(child);
    }
  }

  // A node's children are packed, in order, into rows no wider than MAX_ROW_W (a child's box
  // is never wider than that either, since its own rows obey the same limit). Each row is centred
  // under the node. Wide subtrees therefore grow downward, not sideways.
  const slot = NODE_W + GAP_X;
  const box = new Map<string, { w: number; h: number }>();
  const rowsOf = new Map<string, string[][]>();
  const measure = (id: string): { w: number; h: number } => {
    const kids = tree.get(id) ?? [];
    if (kids.length === 0) {
      const leaf = { w: slot, h: LEVEL_H };
      box.set(id, leaf);
      return leaf;
    }
    const rows: string[][] = [];
    let current: string[] = [];
    let currentW = 0;
    // A node whose children are sentence anchors packs them across the document's width.
    const limit = kids.every((k) => k.startsWith("sent-")) ? DOC_ROW_W : MAX_ROW_W;
    for (const kid of kids) {
      const w = measure(kid).w;
      if (current.length > 0 && currentW + w > limit) {
        rows.push(current);
        current = [];
        currentW = 0;
      }
      current.push(kid);
      currentW += w;
    }
    rows.push(current);
    rowsOf.set(id, rows);
    const rowWidths = rows.map((row) => row.reduce((sum, k) => sum + box.get(k)!.w, 0));
    const rowHeights = rows.map((row) => Math.max(...row.map((k) => box.get(k)!.h)));
    const result = {
      w: Math.max(slot, ...rowWidths),
      h: LEVEL_H + rowHeights.reduce((sum, h) => sum + h, 0),
    };
    box.set(id, result);
    return result;
  };
  const rootBox = measure(root);

  const positions = new Map<string, { x: number; y: number }>();
  const place = (id: string, left: number, top: number) => {
    const b = box.get(id)!;
    positions.set(id, { x: left + b.w / 2 - NODE_W / 2, y: top });
    let rowTop = top + LEVEL_H;
    for (const row of rowsOf.get(id) ?? []) {
      const rowWidth = row.reduce((sum, k) => sum + box.get(k)!.w, 0);
      let x = left + (b.w - rowWidth) / 2;
      const rowHeight = Math.max(...row.map((k) => box.get(k)!.h));
      for (const kid of row) {
        place(kid, x, rowTop);
        x += box.get(kid)!.w;
      }
      rowTop += rowHeight;
    }
  };
  place(root, 0, TOP);

  // Nodes the root cannot reach go in a row below the whole tree.
  const bottom = TOP + rootBox.h + LEVEL_H;
  const orphans = nodes.filter((n) => !depth.has(n.id));
  orphans.forEach((node, i) => {
    positions.set(node.id, { x: i * slot, y: bottom });
  });
  return { positions, root };
}

export function GraphView({
  nodes,
  edges,
  zoom,
  links = [],
  highlight,
  centerOn,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  zoom: number;
  links?: DocLink[];
  // When given, only these node ids are lit (the rest fade); used to pick a sentence.
  highlight?: string[];
  // When given, the view moves so this node is in the middle.
  centerOn?: string;
}) {
  const [pan, setPan] = useState({ x: 24, y: 24 });
  const [dragging, setDragging] = useState(false);
  const [focus, setFocus] = useState<string | null>(null);
  const viewport = useRef<HTMLDivElement | null>(null);
  const drag = useRef<{ px: number; py: number; x: number; y: number; moved: boolean } | null>(
    null,
  );

  // Move the view to the chosen node (before the early return, so the hooks keep their order).
  const target = centerOn ? layoutTree(nodes, edges).positions.get(centerOn) : undefined;
  useEffect(() => {
    const box = viewport.current?.getBoundingClientRect();
    if (!target || !box) return;
    setPan({
      x: box.width / 2 - (target.x + NODE_W / 2) * zoom,
      y: box.height / 2 - (target.y + NODE_H / 2) * zoom,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [centerOn, zoom]);

  if (nodes.length === 0)
    return <p className="graph-empty">No graph yet — write text and press Analyze.</p>;

  const { positions } = layoutTree(nodes, edges);

  // The focused node and everything directly connected to it (edges and document links).
  const neighbours = new Set<string>();
  if (focus) {
    neighbours.add(focus);
    for (const e of edges) {
      if (e.from === focus) neighbours.add(e.to);
      if (e.to === focus) neighbours.add(e.from);
    }
    for (const l of links) {
      if (l.from === focus) neighbours.add(l.to);
      if (l.to === focus) neighbours.add(l.from);
    }
  }
  const highlighted = highlight ? new Set(highlight) : null;
  const lit = (id: string) => (highlighted ? highlighted.has(id) : !focus || neighbours.has(id));
  const edgeLit = (from: string, to: string) =>
    highlighted
      ? highlighted.has(from) && highlighted.has(to)
      : !focus || from === focus || to === focus;

  return (
    <div
      ref={viewport}
      className={dragging ? "graph-viewport dragging" : "graph-viewport"}
      onPointerDown={(e) => {
        drag.current = { px: e.clientX, py: e.clientY, x: pan.x, y: pan.y, moved: false };
      }}
      onPointerMove={(e) => {
        const d = drag.current;
        if (!d) return;
        const dx = e.clientX - d.px;
        const dy = e.clientY - d.py;
        if (!d.moved && Math.hypot(dx, dy) > 4) {
          d.moved = true;
          setDragging(true);
          e.currentTarget.setPointerCapture(e.pointerId);
        }
        if (d.moved) setPan({ x: d.x + dx, y: d.y + dy });
      }}
      onPointerUp={() => {
        drag.current = null;
        setDragging(false);
      }}
      onPointerCancel={() => {
        drag.current = null;
        setDragging(false);
      }}
      onClick={(e) => {
        // A click on the background clears the focus; a drag is not a click.
        if (drag.current?.moved) return;
        if (!(e.target as Element).closest("[data-node]")) setFocus(null);
      }}
    >
      <svg className="graph-svg" width="100%" height="100%" role="img" aria-label="sentence graph">
        <defs>
          {LINK_TYPE_IDS.map((type) => (
            <marker
              key={type}
              id={`arrow-${type}`}
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto"
            >
              <path d="M 0 0 L 10 5 L 0 10 z" className={`link-arrow link-arrow-${type}`} />
            </marker>
          ))}
          <marker
            id="arrow"
            viewBox="0 0 10 10"
            refX="9"
            refY="5"
            markerWidth="6"
            markerHeight="6"
            orient="auto-start-reverse"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" fill="#9aa5b1" />
          </marker>
        </defs>
        <g transform={`translate(${pan.x} ${pan.y}) scale(${zoom})`}>
          {edges.map((edge, i) => {
            const from = positions.get(edge.from);
            const to = positions.get(edge.to);
            if (!from || !to) return null;
            const x1 = from.x + NODE_W / 2;
            const y1 = from.y + NODE_H;
            const x2 = to.x + NODE_W / 2;
            const y2 = to.y;
            const lit_ = edgeLit(edge.from, edge.to);
            return (
              <g key={i} className={lit_ ? "edge" : "edge dim"}>
                <line
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke="#9aa5b1"
                  strokeWidth={2.5}
                  markerEnd="url(#arrow)"
                />
                {focus && lit_ && (
                  <g transform={`translate(${(x1 + x2) / 2} ${(y1 + y2) / 2})`}>
                    <rect
                      x={-(edge.role.length * 6.2 + 12) / 2}
                      y={-10}
                      width={edge.role.length * 6.2 + 12}
                      height={20}
                      rx={10}
                      className="edge-label-pill"
                    />
                    <text
                      textAnchor="middle"
                      dominantBaseline="central"
                      className="graph-edge-label"
                    >
                      {edge.role}
                    </text>
                  </g>
                )}
              </g>
            );
          })}
          {links.map((link, i) => {
            const from = positions.get(link.from);
            const to = positions.get(link.to);
            if (!from || !to) return null;
            const cx1 = from.x + NODE_W / 2;
            const cy1 = from.y + NODE_H / 2;
            const cx2 = to.x + NODE_W / 2;
            const cy2 = to.y + NODE_H / 2;
            const a = exitPoint(cx1, cy1, cx2, cy2);
            const b = exitPoint(cx2, cy2, cx1, cy1);
            // A gentle arc, bent to one side, so parallel links and tree edges do not overlap.
            const dx = b.x - a.x;
            const dy = b.y - a.y;
            const len = Math.hypot(dx, dy) || 1;
            const bend = Math.min(90, 20 + len * 0.12);
            const mx = (a.x + b.x) / 2 - (dy / len) * bend;
            const my = (a.y + b.y) / 2 + (dx / len) * bend;
            const lx = 0.25 * a.x + 0.5 * mx + 0.25 * b.x;
            const ly = 0.25 * a.y + 0.5 * my + 0.25 * b.y;
            const width = link.label.length * LINK_LABEL_CHARS + 14;
            const linkLit = edgeLit(link.from, link.to);
            return (
              <g key={`link-${i}`} className={`link link-${link.type}${linkLit ? "" : " dim"}`}>
                <path
                  d={`M${a.x} ${a.y} Q${mx} ${my} ${b.x} ${b.y}`}
                  markerEnd={`url(#arrow-${link.type})`}
                />
                <g transform={`translate(${lx} ${ly})`}>
                  <rect x={-width / 2} y={-10} width={width} height={20} rx={10} />
                  <text textAnchor="middle" dominantBaseline="central">
                    {link.label}
                  </text>
                </g>
              </g>
            );
          })}
          {nodes.map((node) => {
            const pos = positions.get(node.id);
            if (!pos) return null;
            const color = KIND_COLORS[node.kind];
            const values = nodeValues(node.meta);
            const classes = ["node"];
            if (!lit(node.id)) classes.push("dim");
            if (focus === node.id) classes.push("focused");
            return (
              <g
                key={node.id}
                className={classes.join(" ")}
                data-node={node.id}
                style={{ transform: `translate(${pos.x}px, ${pos.y}px)` }}
                onClick={() => {
                  if (drag.current?.moved) return;
                  setFocus((current) => (current === node.id ? null : node.id));
                }}
              >
                <title>{`${node.label} (${node.kind})${values.full ? `\n${values.full}` : ""}`}</title>
                <rect
                  width={NODE_W}
                  height={NODE_H}
                  rx={16}
                  fill="#fff"
                  stroke={color}
                  strokeWidth={node.kind === "root" ? 5 : 3}
                />
                <text x={NODE_W / 2} y={36} textAnchor="middle" className="graph-node-label">
                  {truncate(node.label)}
                </text>
                <text x={NODE_W / 2} y={64} textAnchor="middle" className="graph-node-kind">
                  {node.kind}
                  {node.meta?.placeholder ? " (placeholder)" : ""}
                </text>
                {values.short && (
                  <text x={NODE_W / 2} y={92} textAnchor="middle" className="graph-node-value">
                    {values.short}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>
      <span className="graph-hint">
        {focus ? "Click the background to clear · " : "Click a node to focus · "}Drag to pan ·{" "}
        {Math.round(zoom * 100)}%
      </span>
    </div>
  );
}

function truncate(label: string): string {
  return label.length > 16 ? `${label.slice(0, 15)}…` : label;
}

// Zoom buttons: step along ZOOM_LEVELS; reset returns to the default.
export function ZoomControls({ zoom, onChange }: { zoom: number; onChange: (z: number) => void }) {
  const index = ZOOM_LEVELS.indexOf(zoom as (typeof ZOOM_LEVELS)[number]);
  const current =
    index === -1 ? ZOOM_LEVELS.indexOf(DEFAULT_ZOOM as (typeof ZOOM_LEVELS)[number]) : index;
  return (
    <div className="graph-zoom" role="toolbar" aria-label="Graph zoom">
      <button
        className="button small"
        onClick={() => onChange(ZOOM_LEVELS[Math.max(0, current - 1)]!)}
        disabled={current <= 0}
        aria-label="Zoom out"
        title="Zoom out"
      >
        −
      </button>
      <span className="graph-zoom-level" aria-live="polite">
        {Math.round(zoom * 100)}%
      </span>
      <button
        className="button small"
        onClick={() => onChange(ZOOM_LEVELS[Math.min(ZOOM_LEVELS.length - 1, current + 1)]!)}
        disabled={current >= ZOOM_LEVELS.length - 1}
        aria-label="Zoom in"
        title="Zoom in"
      >
        +
      </button>
      <button
        className="button small"
        onClick={() => onChange(DEFAULT_ZOOM)}
        disabled={zoom === DEFAULT_ZOOM}
        title="Reset zoom"
      >
        Reset
      </button>
    </div>
  );
}
