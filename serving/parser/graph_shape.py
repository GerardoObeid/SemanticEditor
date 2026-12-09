"""PENMAN -> the platform's contract shape (platform/packages/contracts: GraphNode
{id,label,kind,meta}, GraphEdge {from,to,role}).
Node ids are the PENMAN variables of ONE sentence (they restart at `a` in every sentence: the
platform keys them per sentence). Attributes (:aspect, :modal-strength, :polarity, :mode,
:refer-person, :refer-number, :quant...)
go in `meta` of their node, they are not nodes. kind: event = a node with :aspect, entity = a node
with a :name child, concept = the rest.
"""

import penman
from penman.models.noop import NoOpModel

EDGE_VALUE_ATTRS = None


def to_nodes_edges(graph):
    g = penman.decode(graph, model=NoOpModel())
    inst = {s: t for s, r, t in g.triples if r == ":instance"}
    meta = {v: {} for v in inst}
    edges = []
    has_name = set()
    for s, r, t in g.triples:
        if r == ":instance":
            continue
        if t in inst:
            edges.append({"from": s, "to": t, "role": r})
            if r == ":name":
                has_name.add(s)
        else:
            meta[s][r[1:]] = t.strip('"') if isinstance(t, str) else t
    nodes = [
        {
            "id": v,
            "label": c,
            "kind": "event" if "aspect" in meta[v] else ("entity" if v in has_name else "concept"),
            "meta": meta[v],
        }
        for v, c in inst.items()
    ]
    return nodes, edges
