import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { GraphEdge, GraphNode } from "@semproj/contracts";
import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type Simulation,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";
import { LINK_TYPES, type DocLink } from "./document-graph";
import { useFrames } from "../lib/hooks";

// SVG graph view. The layout is a tidy tree from the root: each node sits centred above its
// children, so lines cross little. Click a node to focus it: its neighbourhood stays bright and
// the rest fades. Click the background to clear the focus. Drag to pan. Nodes glide to their new
// positions when the graph changes. The geometry is authored at 2x so the 50% view stays readable.
const NODE_W = 240;
const NODE_H = 104;
const LEVEL_H = 220;
const GAP_X = 60;
const TOP = 40;
// Widest row of siblings inside one sentence's tree. The sentences of a document are packed
// separately (see measure): they wrap like text, left to right and then down, in the number of
// columns that makes the whole graph closest to a screen's proportions.
const MAX_ROW_W = 6 * (NODE_W + GAP_X);
const DOC_ASPECT = 1.8;
const SEED_SQUEEZE = 0.6;

// 50% is the default zoom (the geometry is authored at 2x).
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
function exitPoint(
  cx: number,
  cy: number,
  tx: number,
  ty: number,
  scale = 1,
): { x: number; y: number } {
  const dx = tx - cx;
  const dy = ty - cy;
  if (dx === 0 && dy === 0) return { x: cx, y: cy };
  const gap = 6;
  const sx = dx !== 0 ? ((NODE_W / 2) * scale + gap) / Math.abs(dx) : Infinity;
  const sy = dy !== 0 ? ((NODE_H / 2) * scale + gap) / Math.abs(dy) : Infinity;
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
): {
  positions: Map<string, { x: number; y: number }>;
  root: string;
  // Edges not drawn because they would cross the sentences between two rows ("from>to").
  hidden: Set<string>;
  // One frame per sentence of a document, behind its anchor and its tree.
  groups: Array<{ id: string; x: number; y: number; w: number; h: number }>;
} {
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
    const pack = (limit: number): string[][] => {
      const packed: string[][] = [];
      let current: string[] = [];
      let currentW = 0;
      for (const kid of kids) {
        const w = box.get(kid)!.w;
        if (current.length > 0 && currentW + w > limit) {
          packed.push(current);
          current = [];
          currentW = 0;
        }
        current.push(kid);
        currentW += w;
      }
      packed.push(current);
      return packed;
    };
    const sizeOf = (packed: string[][]) => ({
      w: Math.max(...packed.map((row) => row.reduce((sum, k) => sum + box.get(k)!.w, 0))),
      h: packed.reduce((sum, row) => sum + Math.max(...row.map((k) => box.get(k)!.h)), 0),
    });
    for (const kid of kids) measure(kid);
    let rows: string[][];
    if (kids.every((k) => k.startsWith("sent-")) && kids.length > 1) {
      // The document: try every column count and keep the arrangement whose width/height is
      // closest to DOC_ASPECT (compared on a log scale, so too wide and too tall weigh the same).
      let best: string[][] = pack(Infinity);
      let bestScore = Infinity;
      for (let columns = 1; columns <= kids.length; columns++) {
        const widest = Math.max(...kids.slice(0, kids.length).map((k) => box.get(k)!.w));
        const candidate = pack(columns * Math.max(widest, slot));
        const size = sizeOf(candidate);
        const score = Math.abs(Math.log(size.w / (size.h + LEVEL_H) / DOC_ASPECT));
        if (score < bestScore) {
          best = candidate;
          bestScore = score;
        }
      }
      rows = best;
    } else {
      rows = pack(MAX_ROW_W);
    }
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
  const groups: Array<{ id: string; x: number; y: number; w: number; h: number }> = [];
  const place = (id: string, left: number, top: number) => {
    const b = box.get(id)!;
    if (id.startsWith("sent-")) {
      groups.push({
        id,
        x: left + 6,
        y: top - 24,
        w: b.w - 12,
        h: b.h - (LEVEL_H - NODE_H) + 48,
      });
    }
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

  // Sentences that wrap onto a later row: no line from the document root (it would cut through
  // the rows above) and no :next line across the break; reading order is the row order.
  const hidden = new Set<string>();
  const docRows = rowsOf.get(root) ?? [];
  if (docRows.length > 1) {
    docRows.forEach((row, r) => {
      if (r === 0) return;
      for (const kid of row) hidden.add(`${root}>${kid}`);
      const before = docRows[r - 1]!;
      hidden.add(`${before[before.length - 1]}>${row[0]}`);
    });
  }

  // Nodes the root cannot reach go in a row below the whole tree.
  const bottom = TOP + rootBox.h + LEVEL_H;
  const orphans = nodes.filter((n) => !depth.has(n.id));
  orphans.forEach((node, i) => {
    positions.set(node.id, { x: i * slot, y: bottom });
  });
  return { positions, root, hidden, groups };
}

// Physics layout: nodes repel, edges pull, and the tidy tree is only a gentle hint. Positions
// are node centres here; the view draws top-left corners like the tree layout does.
interface SimNode extends SimulationNodeDatum {
  id: string;
  seedX: number;
  seedY: number;
  size: number;
  // The sentence this node belongs to (null for the document root).
  cluster: string | null;
}
type SimLink = SimulationLinkDatum<SimNode> & { role: string };
type Point = { x: number; y: number };

// Frames around each sentence of a document graph, sized to wherever its nodes are now.
function clusterOf(id: string): string | null {
  const m = /^s(\d+):/.exec(id) ?? /^sent-(\d+)$/.exec(id);
  return m ? m[1]! : null;
}

// Keeps each sentence's nodes together and the sentences apart: nodes drift toward their
// sentence's centre, and two sentences whose areas overlap are pushed away from each other.
function clusterForce(strength: number, space: number) {
  let list: SimNode[] = [];
  const force = (alpha: number) => {
    const cells = new Map<string, { x: number; y: number; n: number; nodes: SimNode[] }>();
    for (const n of list) {
      if (n.cluster === null) continue;
      const c = cells.get(n.cluster) ?? { x: 0, y: 0, n: 0, nodes: [] };
      c.x += n.x ?? 0;
      c.y += n.y ?? 0;
      c.n += 1;
      c.nodes.push(n);
      cells.set(n.cluster, c);
    }
    const all = [...cells.values()];
    for (const c of all) {
      c.x /= c.n;
      c.y /= c.n;
    }
    for (const c of all) {
      for (const n of c.nodes) {
        n.vx = (n.vx ?? 0) + (c.x - (n.x ?? 0)) * strength * alpha;
        n.vy = (n.vy ?? 0) + (c.y - (n.y ?? 0)) * strength * alpha;
      }
    }
    for (let i = 0; i < all.length; i++) {
      for (let j = i + 1; j < all.length; j++) {
        const a = all[i]!;
        const b = all[j]!;
        const dx = b.x - a.x || 0.01;
        const dy = b.y - a.y || 0.01;
        const dist = Math.hypot(dx, dy);
        const need = space * (Math.sqrt(a.n) + Math.sqrt(b.n));
        if (dist >= need) continue;
        const push = ((need - dist) / dist) * 0.5 * alpha;
        for (const n of a.nodes) {
          n.vx = (n.vx ?? 0) - dx * push;
          n.vy = (n.vy ?? 0) - dy * push;
        }
        for (const n of b.nodes) {
          n.vx = (n.vx ?? 0) + dx * push;
          n.vy = (n.vy ?? 0) + dy * push;
        }
      }
    }
  };
  force.initialize = (nodes: SimNode[]) => {
    list = nodes;
  };
  return force;
}

function groupsAround(nodes: GraphNode[], positions: Map<string, Point>) {
  const bounds = new Map<string, { x0: number; y0: number; x1: number; y1: number }>();
  for (const n of nodes) {
    const cluster = clusterOf(n.id);
    const p = positions.get(n.id);
    if (cluster === null || !p) continue;
    const key = `sent-${cluster}`;
    const b = bounds.get(key) ?? { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
    b.x0 = Math.min(b.x0, p.x);
    b.y0 = Math.min(b.y0, p.y);
    b.x1 = Math.max(b.x1, p.x + NODE_W);
    b.y1 = Math.max(b.y1, p.y + NODE_H);
    bounds.set(key, b);
  }
  return [...bounds].map(([id, b]) => ({
    id,
    x: b.x0 - 32,
    y: b.y0 - 32,
    w: b.x1 - b.x0 + 64,
    h: b.y1 - b.y0 + 64,
  }));
}

export function GraphView({
  nodes,
  edges,
  zoom,
  links = [],
  highlight,
  centerOn,
  onFit,
  fitKey = 0,
  overlay,
  physics = false,
  resetKey = 0,
  corner,
  onZoom,
}: {
  nodes: GraphNode[];
  edges: GraphEdge[];
  zoom: number;
  links?: DocLink[];
  // When given, only these node ids are lit (the rest fade); used to pick a sentence.
  highlight?: string[];
  // When given, the view moves so this node is in the middle.
  centerOn?: string;
  // When given, the graph is centred and scaled to fit the view whenever its nodes change
  // (or fitKey changes); the chosen zoom is reported here.
  onFit?: (zoom: number) => void;
  fitKey?: number;
  // Controls drawn on top of the graph, in its top-left corner.
  overlay?: ReactNode;
  // Free layout: the nodes move under forces and can be dragged; a dragged node stays where it
  // was dropped until it is double-clicked. resetKey starts the arrangement over.
  physics?: boolean;
  resetKey?: number;
  // A control drawn on top of the graph, in its top-right corner.
  corner?: ReactNode;
  // When given, the wheel (or a pinch) zooms at the pointer and reports the new zoom here.
  onZoom?: (zoom: number) => void;
}) {
  const [pan, setPan] = useState({ x: 24, y: 24 });
  const [dragging, setDragging] = useState(false);
  const [focus, setFocus] = useState<string | null>(null);
  const viewport = useRef<HTMLDivElement | null>(null);
  const drag = useRef<{ px: number; py: number; x: number; y: number; moved: boolean } | null>(
    null,
  );

  const [simPos, setSimPos] = useState<Map<string, Point> | null>(null);
  const [pinned, setPinned] = useState<Set<string>>(new Set());
  const simPosRef = useRef<Map<string, Point> | null>(null);
  const sim = useRef<Simulation<SimNode, SimLink> | null>(null);
  const simNodes = useRef<Map<string, SimNode>>(new Map());
  const lastReset = useRef(resetKey);
  const pendingFit = useRef(false);
  const fitRef = useRef<() => void>(() => undefined);
  const nodeDrag = useRef<{
    id: string;
    moved: boolean;
    px: number;
    py: number;
    pointer: number;
  } | null>(null);
  const justDragged = useRef(false);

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

  // Centre the whole graph and zoom out until it fits.
  const signature = nodes.map((n) => n.id).join("|");
  const edgeSignature = edges.map((e) => `${e.from}>${e.to}`).join("|");
  // Nodes with more document-level links (coreference, temporal, modal…) are drawn bigger.
  const linkSignature = links.map((l) => `${l.from}>${l.to}`).join("|");
  const sizes = useMemo(() => {
    const count = new Map<string, number>();
    for (const l of links) {
      count.set(l.from, (count.get(l.from) ?? 0) + 1);
      count.set(l.to, (count.get(l.to) ?? 0) + 1);
    }
    const out = new Map<string, number>();
    for (const [id, n] of count) out.set(id, 1 + Math.min(0.9, 0.18 * n));
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [linkSignature]);
  const sizeOf = (id: string) => sizes.get(id) ?? 1;
  fitRef.current = () => {
    const box = viewport.current?.getBoundingClientRect();
    if (!onFit || centerOn || !box || nodes.length === 0) return;
    const pos = [...(simPosRef.current ?? layoutTree(nodes, edges).positions).values()];
    if (pos.length === 0) return;
    const minX = Math.min(...pos.map((p) => p.x));
    const maxX = Math.max(...pos.map((p) => p.x)) + NODE_W;
    const minY = Math.min(...pos.map((p) => p.y));
    const maxY = Math.max(...pos.map((p) => p.y)) + NODE_H;
    const margin = 48;
    const fit = Math.min(
      (box.width - margin * 2) / (maxX - minX),
      (box.height - margin * 2) / (maxY - minY),
      1,
    );
    const z = Math.max(0.1, Math.round(fit * 100) / 100);
    onFit(z);
    setPan({
      x: box.width / 2 - ((minX + maxX) / 2) * z,
      y: box.height / 2 - ((minY + maxY) / 2) * z,
    });
  };
  useEffect(() => {
    fitRef.current();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature, fitKey]);

  // A clicked node comes into view: zoomed in if the graph is tiny, and placed in the part of
  // the canvas the details panel leaves free.
  const lastFocus = useRef<string | null>(null);
  useEffect(() => {
    const was = lastFocus.current;
    lastFocus.current = focus;
    const box = viewport.current?.getBoundingClientRect();
    if (!focus || focus === was || !box || nodeDrag.current?.moved) return;
    const at = (simPosRef.current ?? layoutTree(nodes, edges).positions).get(focus);
    if (!at) return;
    const z = zoom < 0.4 && onFit ? 0.45 : zoom;
    if (z !== zoom) onFit?.(z);
    const free = Math.max(160, box.width - (window.innerWidth > 700 ? 320 : 0));
    setPan({
      x: free / 2 - (at.x + NODE_W / 2) * z,
      y: box.height / 2 - (at.y + NODE_H / 2) * z,
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus]);

  // Wheel or pinch: zoom around the pointer, so the point under it stays put. A listener added
  // by hand because React's wheel handlers are passive and could not stop the page scrolling.
  useEffect(() => {
    const el = viewport.current;
    if (!el || !onZoom) return;
    const onWheel = (e: WheelEvent) => {
      if ((e.target as Element).closest(".graph-detail")) return;
      e.preventDefault();
      const box = el.getBoundingClientRect();
      const px = e.clientX - box.left;
      const py = e.clientY - box.top;
      const speed = e.ctrlKey ? 0.01 : 0.0012; // a trackpad pinch arrives as ctrl + wheel
      const next = Math.min(2, Math.max(0.05, zoom * Math.exp(-e.deltaY * speed)));
      if (next === zoom) return;
      const k = next / zoom;
      pendingFit.current = false;
      setPan((p) => ({ x: px - (px - p.x) * k, y: py - (py - p.y) * k }));
      onZoom(next);
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, [zoom, onZoom, nodes.length === 0]);

  // Escape clears the focus.
  useEffect(() => {
    if (!focus) return;
    // Capture phase and preventDefault: the first Escape closes the details; only a second one
    // may leave the full-size view (the editor ignores handled keys).
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.preventDefault();
      setFocus(null);
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [focus]);

  // The physics simulation. It restarts when the graph changes; nodes that survive keep their
  // place (and pin), new ones start where the tidy tree would put them.
  useEffect(() => {
    if (!physics || nodes.length === 0) {
      sim.current?.stop();
      sim.current = null;
      simPosRef.current = null;
      setSimPos(null);
      return;
    }
    if (lastReset.current !== resetKey) {
      lastReset.current = resetKey;
      simNodes.current = new Map();
      setPinned(new Set());
    }
    const start = layoutTree(nodes, edges);
    const previous = simNodes.current;
    const next = new Map<string, SimNode>();
    for (const n of nodes) {
      const p = start.positions.get(n.id) ?? { x: 0, y: 0 };
      // The tidy tree is only a starting point: squeezed, so the sentences begin close together.
      const seedX = (p.x + NODE_W / 2) * SEED_SQUEEZE;
      const seedY = (p.y + NODE_H / 2) * SEED_SQUEEZE;
      const old = previous.get(n.id);
      next.set(
        n.id,
        old
          ? Object.assign(old, { seedX, seedY, size: sizeOf(n.id) })
          : {
              id: n.id,
              x: seedX,
              y: seedY,
              seedX,
              seedY,
              size: sizeOf(n.id),
              cluster: clusterOf(n.id),
            },
      );
    }
    simNodes.current = next;
    const list = [...next.values()];
    const simLinks: SimLink[] = edges
      .filter((e) => next.has(e.from) && next.has(e.to))
      .map((e) => ({ source: e.from, target: e.to, role: e.role }))
      .concat(
        links
          .filter((l) => next.has(l.from) && next.has(l.to))
          .map((l) => ({ source: l.from, target: l.to, role: "doc" })),
      );
    const pull = (role: string) =>
      role === "doc" ? 0.03 : role === ":next" ? 0.12 : role === ":sentence" ? 0.06 : 0.9;
    const reach = (role: string) =>
      role === "doc"
        ? 600
        : role === ":next"
          ? 520
          : role === ":sentence"
            ? 460
            : role === ":root"
              ? 210
              : 250;

    sim.current?.stop();
    const simulation = forceSimulation<SimNode>(list)
      .force(
        "link",
        forceLink<SimNode, SimLink>(simLinks)
          .id((d) => d.id)
          .distance((l) => reach(l.role))
          .strength((l) => pull(l.role)),
      )
      .force("charge", forceManyBody<SimNode>().strength(-1500).distanceMax(900))
      .force("collide", forceCollide<SimNode>((d) => 135 * d.size).strength(0.9))
      .force("cluster", clusterForce(0.35, 95))
      .force("x", forceX<SimNode>((d) => d.seedX).strength(0.02))
      .force("y", forceY<SimNode>((d) => d.seedY).strength(0.05))
      .alpha(1)
      .alphaDecay(0.035);
    sim.current = simulation as unknown as Simulation<SimNode, SimLink>;

    let frame = 0;
    const publish = () => {
      frame = 0;
      const map = new Map<string, Point>();
      for (const n of list)
        map.set(n.id, { x: (n.x ?? 0) - NODE_W / 2, y: (n.y ?? 0) - NODE_H / 2 });
      simPosRef.current = map;
      setSimPos(map);
    };
    simulation.on("tick", () => {
      if (frame === 0) frame = requestAnimationFrame(publish);
    });
    simulation.on("end", () => {
      if (pendingFit.current) {
        pendingFit.current = false;
        fitRef.current();
      }
    });
    pendingFit.current = true;
    publish();
    return () => {
      simulation.stop();
      if (frame) cancelAnimationFrame(frame);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [physics, signature, edgeSignature, linkSignature, resetKey]);

  if (nodes.length === 0)
    return <p className="graph-empty">No graph yet — write text and press Analyze.</p>;

  const tree = layoutTree(nodes, edges);
  const free = physics && simPos !== null;
  const positions = free ? simPos : tree.positions;
  const hidden = free ? new Set<string>() : tree.hidden;
  const groups = free ? groupsAround(nodes, simPos) : tree.groups;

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
  const nodeById = new Map(nodes.map((n) => [n.id, n]));
  const highlighted = highlight ? new Set(highlight) : null;
  const lit = (id: string) => (highlighted ? highlighted.has(id) : !focus || neighbours.has(id));
  const edgeLit = (from: string, to: string) =>
    highlighted
      ? highlighted.has(from) && highlighted.has(to)
      : !focus || from === focus || to === focus;

  const endDrag = () => {
    const grabbed = nodeDrag.current;
    if (grabbed) {
      nodeDrag.current = null;
      sim.current?.alphaTarget(0);
      if (grabbed.moved) {
        justDragged.current = true;
        // The click that follows a drag is ignored; if none follows, do not swallow the next one.
        setTimeout(() => (justDragged.current = false), 0);
        setPinned((prev) => new Set(prev).add(grabbed.id));
      }
    }
    drag.current = null;
    setDragging(false);
  };
  const unpin = (id: string) => {
    const n = simNodes.current.get(id);
    if (!n) return;
    n.fx = null;
    n.fy = null;
    sim.current?.alpha(0.5).restart();
    setPinned((prev) => {
      const next = new Set(prev);
      next.delete(id);
      return next;
    });
  };

  return (
    <div
      ref={viewport}
      className={
        (dragging ? "graph-viewport dragging" : "graph-viewport") + (physics ? " physics" : "")
      }
      onPointerDown={(e) => {
        // Panning must not start a text selection of the page.
        e.preventDefault();
        pendingFit.current = false; // the person is steering: no automatic re-fit afterwards
        drag.current = { px: e.clientX, py: e.clientY, x: pan.x, y: pan.y, moved: false };
      }}
      onPointerMove={(e) => {
        const grabbed = nodeDrag.current;
        const box = viewport.current?.getBoundingClientRect();
        if (grabbed && box) {
          // A click is not a drag: nothing moves (or pins) until the pointer travels a little.
          if (!grabbed.moved && Math.hypot(e.clientX - grabbed.px, e.clientY - grabbed.py) < 5) {
            return;
          }
          const n = simNodes.current.get(grabbed.id);
          if (n) {
            if (!grabbed.moved) viewport.current?.setPointerCapture(grabbed.pointer);
            grabbed.moved = true;
            n.fx = (e.clientX - box.left - pan.x) / zoom;
            n.fy = (e.clientY - box.top - pan.y) / zoom;
            sim.current?.alphaTarget(0.25).restart();
          }
          return;
        }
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
      onPointerUp={() => endDrag()}
      onPointerCancel={() => endDrag()}
      onClick={(e) => {
        // A click on the background clears the focus; a drag is not a click.
        if (drag.current?.moved) return;
        if (!(e.target as Element).closest("[data-node]")) setFocus(null);
      }}
    >
      {overlay && (
        <div
          className="graph-overlay"
          onPointerDown={(e) => e.stopPropagation()}
          onClick={(e) => e.stopPropagation()}
        >
          {overlay}
        </div>
      )}
      {focus && nodeById.has(focus) && (
        <NodeDetail
          node={nodeById.get(focus)!}
          nodes={nodeById}
          edges={edges}
          links={links}
          onPick={setFocus}
          onClose={() => setFocus(null)}
        />
      )}
      {corner && (
        <div
          className="graph-corner"
          onPointerDown={(e) => e.stopPropagation()}
          onClick={(e) => e.stopPropagation()}
        >
          {corner}
        </div>
      )}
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
          {groups.map((g) => (
            <rect
              key={g.id}
              className="graph-group"
              x={g.x}
              y={g.y}
              width={g.w}
              height={g.h}
              rx={28}
            />
          ))}
          {edges.map((edge, i) => {
            const from = positions.get(edge.from);
            const to = positions.get(edge.to);
            if (!from || !to || hidden.has(`${edge.from}>${edge.to}`)) return null;
            const x1 = from.x + NODE_W / 2;
            const y1 = from.y + NODE_H / 2 + (NODE_H / 2) * sizeOf(edge.from);
            const x2 = to.x + NODE_W / 2;
            const y2 = to.y + NODE_H / 2 - (NODE_H / 2) * sizeOf(edge.to);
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
            const a = exitPoint(cx1, cy1, cx2, cy2, sizeOf(link.from));
            const b = exitPoint(cx2, cy2, cx1, cy1, sizeOf(link.to));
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
            if (physics && pinned.has(node.id)) classes.push("pinned");
            return (
              <g
                key={node.id}
                className={classes.join(" ")}
                data-node={node.id}
                style={{ transform: `translate(${pos.x}px, ${pos.y}px)` }}
                onPointerDown={(e) => {
                  if (!physics) return;
                  e.preventDefault();
                  e.stopPropagation();
                  pendingFit.current = false;
                  nodeDrag.current = {
                    id: node.id,
                    moved: false,
                    px: e.clientX,
                    py: e.clientY,
                    pointer: e.pointerId,
                  };
                }}
                onDoubleClick={() => physics && unpin(node.id)}
                onClick={() => {
                  if (justDragged.current) {
                    justDragged.current = false;
                    return;
                  }
                  if (drag.current?.moved) return;
                  setFocus((current) => (current === node.id ? null : node.id));
                }}
              >
                <title>{`${node.label} (${node.kind})${values.full ? `\n${values.full}` : ""}`}</title>
                <g
                  transform={`translate(${NODE_W / 2} ${NODE_H / 2}) scale(${sizeOf(node.id)}) translate(${-NODE_W / 2} ${-NODE_H / 2})`}
                >
                  {node.id.startsWith("sent-") ? (
                    <>
                      <circle
                        cx={NODE_W / 2}
                        cy={NODE_H / 2}
                        r={NODE_H / 2}
                        className="graph-sentence-dot"
                      />
                      <text
                        x={NODE_W / 2}
                        y={NODE_H / 2 + 16}
                        textAnchor="middle"
                        className="graph-sentence-number"
                      >
                        {node.label.replace(/^sentence\s*/, "")}
                      </text>
                    </>
                  ) : (
                    <>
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
                        <text
                          x={NODE_W / 2}
                          y={92}
                          textAnchor="middle"
                          className="graph-node-value"
                        >
                          {values.short}
                        </text>
                      )}
                    </>
                  )}
                </g>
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

// PropBank check of a node's sense: the rolesets listed for its lemma, and a free search
// (a word or a phrase) over the frame index. A lemma-00 node with listed rolesets is flagged.
function FramesSection({
  concept,
  kind,
  span,
}: {
  concept: string;
  kind: GraphNode["kind"];
  span: string;
}) {
  const sense = /^(.+)-(\d{2,3})$/.exec(concept);
  const lemma = kind === "event" || sense ? (sense?.[1] ?? concept).toLowerCase() : "";
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [asked, setAsked] = useState("");
  const [showAll, setShowAll] = useState(false);
  useEffect(() => {
    setShowAll(false);
    setOpen(false);
    // the search starts from the words the node is aligned to, not from the whole sentence
    setTyped(span);
    setAsked(span);
  }, [concept, span]);
  const frames = useFrames(open ? lemma : "", open ? asked : "");
  if (!lemma && !open) return null;
  const unknownSense = sense?.[2] === "00";
  const listed = frames.data?.candidates ?? [];
  const candidateIds = new Set(listed.map((f) => f.id));
  const frameList = (
    items: NonNullable<typeof frames.data>["candidates"],
    current?: string,
    markListed = false,
  ) => (
    <ul className="frame-list">
      {items.map((f) => (
        <li key={f.id} className={f.id === current ? "current" : undefined}>
          <div>
            <strong>{f.id}</strong>
            {f.name && <span> {f.name}</span>}
            {f.score !== undefined && <em> {f.score.toFixed(2)}</em>}
            {markListed && candidateIds.has(f.id) && <em> · also listed for the lemma</em>}
          </div>
          <dl>
            {Object.entries(f.roles).map(([role, text]) => (
              <div key={role}>
                <dt>{role}</dt>
                <dd>{text}</dd>
              </div>
            ))}
          </dl>
        </li>
      ))}
    </ul>
  );
  return (
    <section className="frames-section">
      <h4>PropBank frames</h4>
      {!open ? (
        <button type="button" className="frames-open" onClick={() => setOpen(true)}>
          Check “{concept}”
        </button>
      ) : (
        <>
          {frames.isLoading && <p className="frames-note">Looking up…</p>}
          {frames.isError && (
            <p className="frames-note error">
              The frame service is not running. Start it with pnpm dev.
            </p>
          )}
          {unknownSense && listed.length > 0 && (
            <p className="frames-note warn">
              “{lemma}” has {listed.length} listed roleset{listed.length > 1 ? "s" : ""}: this
              unknown sense (-00) may have a real one.
            </p>
          )}
          {frames.data && listed.length === 0 && lemma && (
            <p className="frames-note">No roleset is listed for “{lemma}”.</p>
          )}
          <form
            className="frames-search"
            onSubmit={(e) => {
              e.preventDefault();
              setAsked(typed.trim());
            }}
          >
            <input
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder="Search a word or phrase"
              aria-label="Search PropBank frames by meaning"
            />
            <button type="submit" disabled={!typed.trim()}>
              Search
            </button>
          </form>
          {asked && frames.data && frames.data.semantic.length > 0 && (
            <>
              <p className="frames-note">Closest in meaning to “{asked}”</p>
              {frameList(frames.data.semantic, concept, true)}
            </>
          )}
          {listed.length > 0 && frameList(showAll ? listed : listed.slice(0, 4), concept)}
          {listed.length > 4 && (
            <button type="button" className="frames-more" onClick={() => setShowAll(!showAll)}>
              {showAll ? "Show fewer" : `Show all ${listed.length}`}
            </button>
          )}
        </>
      )}
    </section>
  );
}

// What a clicked node is: its sentence, its values, its roles and its document-level links.
// Every neighbour is a button that moves the focus to it.
function NodeDetail({
  node,
  nodes,
  edges,
  links,
  onPick,
  onClose,
}: {
  node: GraphNode;
  nodes: Map<string, GraphNode>;
  edges: GraphEdge[];
  links: DocLink[];
  onPick: (id: string) => void;
  onClose: () => void;
}) {
  const name = (id: string) => nodes.get(id)?.label ?? id;
  const sentence = /^s(\d+):/.exec(node.id) ?? /^sent-(\d+)$/.exec(node.id);
  const values = Object.entries(node.meta ?? {}).filter(
    ([key, value]) =>
      !HIDDEN_META.has(key) && value !== undefined && value !== null && typeof value !== "object",
  );
  const roles = [
    ...edges.filter((e) => e.from === node.id).map((e) => ({ role: e.role, id: e.to, out: true })),
    ...edges.filter((e) => e.to === node.id).map((e) => ({ role: e.role, id: e.from, out: false })),
  ].filter((r) => nodes.has(r.id));
  const linked = links
    .filter((l) => l.from === node.id || l.to === node.id)
    .map((l) => ({ ...l, other: l.from === node.id ? l.to : l.from, out: l.from === node.id }));
  return (
    <aside
      className="graph-detail"
      aria-label={`Details of ${node.label}`}
      onPointerDown={(e) => e.stopPropagation()}
      onClick={(e) => e.stopPropagation()}
      onDoubleClick={(e) => e.stopPropagation()}
    >
      <header>
        <div>
          <h3>{node.label}</h3>
          <p>
            <span className={`kind-chip kind-${node.kind}`}>{node.kind}</span>
            {sentence && <span>sentence {Number(sentence[1]) + 1}</span>}
          </p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close details" title="Close (Esc)">
          ×
        </button>
      </header>
      {values.length > 0 && (
        <dl>
          {values.map(([key, value]) => (
            <div key={key}>
              <dt>{key}</dt>
              <dd>{String(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      {linked.length > 0 && (
        <section>
          <h4>Links in the document</h4>
          <ul>
            {linked.map((l, i) => (
              <li key={i}>
                <button type="button" onClick={() => onPick(l.other)}>
                  <span className={`detail-dot ${l.type}`} aria-hidden />
                  <span className="detail-other">{name(l.other)}</span>
                  <span className="detail-rel">
                    {LINK_TYPES.find((t) => t.type === l.type)?.label ?? l.type}
                    {" · "}
                    {l.out ? "" : "← "}
                    {l.label}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      <FramesSection
        concept={node.label}
        kind={node.kind}
        span={typeof node.meta?.words === "string" ? node.meta.words : ""}
      />
      {roles.length > 0 && (
        <section>
          <h4>Roles</h4>
          <ul>
            {roles.map((r, i) => (
              <li key={i}>
                <button type="button" className="plain" onClick={() => onPick(r.id)}>
                  <span className="detail-other">{name(r.id)}</span>
                  <span className="detail-rel">
                    {r.out ? "" : "← "}
                    {r.role}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </aside>
  );
}

function truncate(label: string): string {
  return label.length > 16 ? `${label.slice(0, 15)}…` : label;
}

// The last button goes back to the default, or refits the graph when onFit is given.
export function ZoomControls({
  zoom,
  onChange,
  onFit,
}: {
  zoom: number;
  onChange: (z: number) => void;
  onFit?: () => void;
}) {
  // Zooming is done with the wheel or a pinch, at the pointer; this is the one button left.
  return onFit ? (
    <button
      type="button"
      className="button small"
      onClick={onFit}
      title="Re-arrange the graph, drop every pin, and fit it to the view"
    >
      Fit
    </button>
  ) : (
    <button
      type="button"
      className="button small"
      onClick={() => onChange(DEFAULT_ZOOM)}
      disabled={zoom === DEFAULT_ZOOM}
      title="Reset zoom"
    >
      Reset
    </button>
  );
}
