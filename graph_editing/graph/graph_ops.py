"""Primitive edit operations on ONE sentence graph (PENMAN string in, PENMAN string out), built on
penman triples.
Every op returns (new_graph, report): report = {"ok": bool, "notes": [...]} and never raises on a
bad request (ok=False, graph unchanged).
The result is always re-parsed and checked: all variables defined once, every node reachable from
the top.
These are the node-level tools of `tools.py`; the planner (later) decides WHICH op and with WHAT
arguments, these only execute.
"""

import re

import penman
from penman.models.noop import NoOpModel

FRAME_RE = re.compile(r"-\d\d$")
# date-entity parts
ATTR_VALUES = {
    ":polarity": {"-"},
    ":aspect": None,
    ":quant": None,
    ":refer-person": {"1st", "2nd", "3rd"},
    ":refer-number": {"singular", "plural"},
    ":mode": None,
    ":modal-strength": None,
    ":value": None,
    ":year": None,
    ":month": None,
    ":day": None,
    ":decade": None,
    ":century": None,
}


MODEL = (
    NoOpModel()
    # keep roles as written: the default model rewrites :ARG1-of into the opposite edge, which breaks
    # tree walking
)


def _decode(graph):
    return penman.decode(graph, model=MODEL)


def _encode(g):
    return penman.encode(g, indent=4, model=MODEL)


def _nodes(g):
    return {s: t for s, r, t in g.triples if r == ":instance"}


def _children(g):
    nodes, ch = _nodes(g), {}
    for s, r, t in g.triples:
        if r != ":instance" and t in nodes:
            ch.setdefault(s, []).append((r, t))
    return ch


def _reach(g, start, avoid=None):
    ch, seen, todo = _children(g), set(), [start]
    while todo:
        v = todo.pop()
        if v in seen or v == avoid:
            continue
        seen.add(v)
        todo += [t for _, t in ch.get(v, [])]
    return seen


def _check(g):
    nodes = [s for s, r, t in g.triples if r == ":instance"]
    if len(nodes) != len(set(nodes)):
        return "duplicate variable"
    if set(_reach(g, g.top)) != set(nodes):
        return "unreachable node"
    return ""


def _result(g, notes, old):
    err = _check(g)
    return (
        (old, {"ok": False, "notes": notes + [err]})
        if err
        else (_encode(g), {"ok": True, "notes": notes})
    )


def _fail(graph, why):
    return graph, {"ok": False, "notes": [why]}


def _fresh(existing, base):
    v, i = base, 2
    while v in existing:
        v, i = f"{base}{i}", i + 1
    return v


def remove_subgraph(graph, var):
    """Delete `var` and everything below it that is not also reachable from elsewhere (re-entrant
    nodes survive)."""
    g = _decode(graph)
    if var not in _nodes(g):
        return _fail(graph, f"no node {var}")
    if var == g.top:
        return _fail(graph, "cannot remove the root; delete the sentence instead")
    doomed = _reach(g, var) - _reach(g, g.top, avoid=var)
    lost = sorted({_nodes(g)[v] for v in doomed})
    triples = [t for t in g.triples if t[0] not in doomed and t[2] not in doomed]
    return _result(
        penman.Graph(triples, top=g.top), [f"removed {len(doomed)} nodes: {', '.join(lost)}"], graph
    )


def add_subgraph(graph, parent, role, subgraph):
    """Attach `subgraph` (a PENMAN string; its variables are renamed to avoid clashes) under
    `parent` with `role` (e.g. ':location')."""
    g = _decode(graph)
    if parent not in _nodes(g):
        return _fail(graph, f"no node {parent}")
    try:
        sub = _decode(subgraph)
    except Exception as e:
        return _fail(graph, f"subgraph does not parse: {e}")
    taken, ren = set(_nodes(g)), {}
    for v in _nodes(sub):
        ren[v] = _fresh(taken, v)
        taken.add(ren[v])
    add = [(ren.get(s, s), r, ren.get(t, t) if r != ":instance" else t) for s, r, t in sub.triples]
    role = role if role.startswith(":") else ":" + role
    return _result(
        penman.Graph(g.triples + [(parent, role, ren[sub.top])] + add, top=g.top),
        [f"added {len(ren)} nodes under {parent} {role}"],
        graph,
    )


def change_concept(graph, var, new_concept):
    """Swap the concept/frame of a node (kill-01 -> murder-01, dog -> cat). Roles are kept;
    role/frame mismatches are reported, not fixed."""
    g = _decode(graph)
    old = _nodes(g).get(var)
    if old is None:
        return _fail(graph, f"no node {var}")
    notes = [f"{old} -> {new_concept}"]
    args = sorted(
        {r for s, r, t in g.triples if s == var and r.startswith(":ARG") and not r.endswith("-of")}
    )
    if args and not FRAME_RE.search(new_concept):
        notes.append(f"node has {args} but {new_concept} is not a frame")
    if FRAME_RE.search(new_concept) and not FRAME_RE.search(old):
        notes.append("noun became a frame: its :aspect and arguments need review")
    return _result(
        penman.Graph(
            [
                (s, r, new_concept if (s == var and r == ":instance") else t)
                for s, r, t in g.triples
            ],
            top=g.top,
        ),
        notes,
        graph,
    )


def change_name(graph, var, new_name):
    """Rewrite the :name of an entity: 'Red Cross' -> :op1 "Red" :op2 "Cross"."""
    g = _decode(graph)
    nm = [t for s, r, t in g.triples if s == var and r == ":name"]
    if not nm:
        return _fail(graph, f"{var} has no :name")
    nv = nm[0]
    keep = [t for t in g.triples if not (t[0] == nv and t[1].startswith(":op"))]
    ops = [(nv, f":op{i + 1}", f'"{w}"') for i, w in enumerate(new_name.split())]
    return _result(penman.Graph(keep + ops, top=g.top), [f"name -> {new_name}"], graph)


def set_attribute(graph, var, attr, value):
    """Set (or with value=None remove) an attribute such as :polarity -, :aspect habitual, :quant
    300, :refer-person 3rd, :refer-number plural."""
    g = _decode(graph)
    attr = attr if attr.startswith(":") else ":" + attr
    if var not in _nodes(g):
        return _fail(graph, f"no node {var}")
    if attr not in ATTR_VALUES:
        return _fail(graph, f"attribute {attr} not supported ({sorted(ATTR_VALUES)})")
    if value is not None and ATTR_VALUES[attr] and str(value) not in ATTR_VALUES[attr]:
        return _fail(graph, f"{attr} takes {sorted(ATTR_VALUES[attr])}")
    nodes = _nodes(g)

    def is_attribute(
        triple,
    ):  # `:polarity -`, not a relation to a node such as `:polarity (h / help-01)`
        return triple[0] == var and triple[1] == attr and triple[2] not in nodes

    old = [t[2] for t in g.triples if is_attribute(t)]
    rest = [t for t in g.triples if not is_attribute(t)]
    if value is not None:
        rest.append((var, attr, str(value)))
    return _result(
        penman.Graph(rest, top=g.top), [f"{attr}: {old[0] if old else '(none)'} -> {value}"], graph
    )


def change_role(graph, child, new_role, parent=None):
    """Change the role of the edge into `child` (optionally only from `parent`): :ARG0 -> :ARG1,
    :location -> :source ..."""
    g = _decode(graph)
    edges = [
        t
        for t in g.triples
        if t[1] != ":instance" and t[2] == child and (parent is None or t[0] == parent)
    ]
    if len(edges) != 1:
        return _fail(
            graph,
            f"{len(edges)} edges into {child}; give `parent`" if edges else f"no edge into {child}",
        )
    new_role = new_role if new_role.startswith(":") else ":" + new_role
    return _result(
        penman.Graph(
            [(s, new_role, t) if (s, r, t) == edges[0] else (s, r, t) for s, r, t in g.triples],
            top=g.top,
        ),
        [f"{edges[0][1]} -> {new_role}"],
        graph,
    )


def replace_subgraph(graph, var, subgraph):
    """Replace the subtree at `var` by `subgraph`, keeping the incoming role. At the root: the whole
    graph is replaced."""
    g = _decode(graph)
    if var not in _nodes(g):
        return _fail(graph, f"no node {var}")
    if var == g.top:
        try:
            return _result(_decode(subgraph), ["replaced the whole graph"], graph)
        except Exception as e:
            return _fail(graph, f"subgraph does not parse: {e}")
    inc = [t for t in g.triples if t[1] != ":instance" and t[2] == var]
    if len(inc) != 1:
        return _fail(graph, "node has several parents; remove/add explicitly")
    removed, rep = remove_subgraph(graph, var)
    if not rep["ok"]:
        return removed, rep
    new, rep2 = add_subgraph(removed, inc[0][0], inc[0][1], subgraph)
    return (
        (new, {"ok": rep2["ok"], "notes": rep["notes"] + rep2["notes"]})
        if rep2["ok"]
        else (graph, rep2)
    )


# ---------------------------------------------------------------- one entry point: an edit op as
# data
def apply_op(graph, tool, node=None, **a):
    """Run one edit operation given as data (what the planner outputs and the training samples
    contain). Returns (new graph, report).
    tool -> arguments:  add_subgraph(node=parent, role, subgraph)  remove_subgraph(node)
    replace_subgraph(node, subgraph)  change_frame/change_concept(node, concept)
    change_name(node, name)  set_quantity(node, value[, attr=':quant'])  set_polarity(node,
    value='-' | None)  set_aspect(node, value)
    set_person_number(node, attr=':refer-person' | ':refer-number', value)  change_role(node=child,
    new_role[, parent])
    """
    try:
        if tool == "add_subgraph":
            return add_subgraph(graph, node, a["role"], a["subgraph"])
        if tool == "remove_subgraph":
            return remove_subgraph(graph, node)
        if tool == "replace_subgraph":
            return replace_subgraph(graph, node, a["subgraph"])
        if tool in ("change_frame", "change_concept"):
            return change_concept(graph, node, a["concept"])
        if tool == "change_name":
            return change_name(graph, node, a["name"])
        if tool == "set_quantity":
            return set_attribute(graph, node, a.get("attr", ":quant"), a["value"])
        if tool == "set_polarity":
            return set_attribute(graph, node, ":polarity", a.get("value", "-"))
        if tool == "set_aspect":
            return set_attribute(graph, node, ":aspect", a["value"])
        if tool == "set_person_number":
            return set_attribute(graph, node, a["attr"], a["value"])
        if tool == "change_role":
            return change_role(graph, node, a["new_role"], a.get("parent"))
    except KeyError as e:
        return _fail(graph, f"{tool}: missing argument {e}")
    return _fail(graph, f"{tool} has no graph operation")
