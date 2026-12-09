import { useRef, useState } from "react";
import type { GraphEdge, GraphNode } from "@semproj/contracts";

// SVG graph view: layered layout by BFS depth from the root node, drawn in a
// fixed-size viewport at a fixed 50% zoom and panned by dragging. The geometry
// is authored at 2x so that the 50% view keeps readable node labels.
const NODE_W = 240;
const NODE_H = 104;
const LEVEL_H = 220;
const GAP_X = 60;
const ROW_MIN_W = 1200;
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

export function GraphView({
  nodes,
  edges,
  zoom,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  zoom: number;
}) {
  const [pan, setPan] = useState({ x: 24, y: 24 });
  const [dragging, setDragging] = useState(false);
  const drag = useRef<{ px: number; py: number; x: number; y: number } | null>(null);

  if (nodes.length === 0)
    return <p className="graph-empty">No graph yet — write text and press Analyze.</p>;

  const children = new Map<string, string[]>();
  for (const e of edges) {
    children.set(e.from, [...(children.get(e.from) ?? []), e.to]);
  }
  const root = nodes.find((n) => n.kind === "root") ?? nodes[0]!;
  const depth = new Map<string, number>([[root.id, 0]]);
  const queue: string[] = [root.id];
  while (queue.length > 0) {
    const current = queue.shift()!;
    const d = depth.get(current) ?? 0;
    for (const child of children.get(current) ?? []) {
      if (!depth.has(child)) {
        depth.set(child, d + 1);
        queue.push(child);
      }
    }
  }
  // Nodes unreachable from the root still get a level, below the deepest reached.
  let maxDepth = Math.max(0, ...depth.values());
  for (const node of nodes) {
    if (!depth.has(node.id)) depth.set(node.id, maxDepth + 1);
  }
  maxDepth = Math.max(0, ...depth.values());

  const byLevel = new Map<number, GraphNode[]>();
  for (const node of nodes) {
    const level = depth.get(node.id) ?? 0;
    byLevel.set(level, [...(byLevel.get(level) ?? []), node]);
  }

  const positions = new Map<string, { x: number; y: number }>();
  for (const [level, levelNodes] of byLevel) {
    const rowWidth = levelNodes.length * NODE_W + (levelNodes.length - 1) * GAP_X;
    const startX = Math.max(0, (ROW_MIN_W - rowWidth) / 2);
    levelNodes.forEach((node, i) => {
      positions.set(node.id, { x: startX + i * (NODE_W + GAP_X), y: level * LEVEL_H + 40 });
    });
  }

  return (
    <div
      className={dragging ? "graph-viewport dragging" : "graph-viewport"}
      onPointerDown={(e) => {
        drag.current = { px: e.clientX, py: e.clientY, x: pan.x, y: pan.y };
        e.currentTarget.setPointerCapture(e.pointerId);
        setDragging(true);
      }}
      onPointerMove={(e) => {
        const d = drag.current;
        if (!d) return;
        setPan({ x: d.x + (e.clientX - d.px), y: d.y + (e.clientY - d.py) });
      }}
      onPointerUp={() => {
        drag.current = null;
        setDragging(false);
      }}
      onPointerCancel={() => {
        drag.current = null;
        setDragging(false);
      }}
    >
      <svg className="graph-svg" width="100%" height="100%" role="img" aria-label="sentence graph">
        <defs>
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
            const labelX = (x1 + x2) / 2;
            const labelY = (y1 + y2) / 2;
            return (
              <g key={i}>
                <line
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke="#9aa5b1"
                  strokeWidth={3}
                  markerEnd="url(#arrow)"
                />
                <text x={labelX + 12} y={labelY - 8} className="graph-edge-label">
                  {edge.role}
                </text>
              </g>
            );
          })}
          {nodes.map((node) => {
            const pos = positions.get(node.id);
            if (!pos) return null;
            const color = KIND_COLORS[node.kind];
            const values = nodeValues(node.meta);
            return (
              <g key={node.id}>
                <title>{`${node.label} (${node.kind})${values.full ? `\n${values.full}` : ""}`}</title>
                <rect
                  x={pos.x}
                  y={pos.y}
                  width={NODE_W}
                  height={NODE_H}
                  rx={16}
                  fill="#fff"
                  stroke={color}
                  strokeWidth={node.kind === "root" ? 5 : 3}
                />
                <text
                  x={pos.x + NODE_W / 2}
                  y={pos.y + 36}
                  textAnchor="middle"
                  className="graph-node-label"
                >
                  {truncate(node.label)}
                </text>
                <text
                  x={pos.x + NODE_W / 2}
                  y={pos.y + 64}
                  textAnchor="middle"
                  className="graph-node-kind"
                >
                  {node.kind}
                  {node.meta?.placeholder ? " (placeholder)" : ""}
                </text>
                {values.short && (
                  <text
                    x={pos.x + NODE_W / 2}
                    y={pos.y + 92}
                    textAnchor="middle"
                    className="graph-node-value"
                  >
                    {values.short}
                  </text>
                )}
              </g>
            );
          })}
        </g>
      </svg>
      <span className="graph-hint">Drag to pan · {Math.round(zoom * 100)}%</span>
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
