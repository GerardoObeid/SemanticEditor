"""What an edit changed, so the graph can show it.

`graph_diff(before, after)` compares two PENMAN graphs of the same sentence by variable (an edit never
renames a variable) and says which nodes were removed or added, what changed on the nodes that stayed
(a name, a concept, an attribute such as `:polarity` or `:modal-strength`) and which edges appeared or
went. The `name` nodes are not listed: the name of an entity is reported as a change of the entity.
"""

import penman

from graph_editing.graph.graph_ops import MODEL


def _read(graph):
    parsed = penman.decode(graph, model=MODEL)
    concepts = {s: t for s, r, t in parsed.triples if r == ":instance"}
    name_nodes = {v for v, c in concepts.items() if c == "name"}
    owner = {t: s for s, r, t in parsed.triples if r == ":name" and t in name_nodes}
    names = {}
    for source, role, target in parsed.triples:
        if source in name_nodes and role.startswith(":op"):
            names.setdefault(owner.get(source, source), []).append(
                (int(role[3:] or 0), str(target).strip('"'))
            )
    attributes = {}
    edges = set()
    for source, role, target in parsed.triples:
        if role == ":instance" or source in name_nodes:
            continue
        if target in concepts and target not in name_nodes:
            edges.add((source, role, target))
        elif target not in concepts:
            attributes.setdefault(source, {}).setdefault(role, str(target).strip('"'))
    return {
        "concepts": {v: c for v, c in concepts.items() if v not in name_nodes},
        "names": {v: " ".join(w for _, w in sorted(words)) for v, words in names.items()},
        "attributes": attributes,
        "edges": edges,
    }


def graph_diff(before, after):
    """{removed_nodes: [var], added_nodes: [{var, concept}], changed: [{var, what, from, to}],
    removed_edges: [{src, role, tgt}], added_edges: [...]}; `what` is name, concept or the attribute.
    """
    old, new = _read(before), _read(after)
    changed = []
    for var in old["concepts"].keys() & new["concepts"].keys():
        if old["concepts"][var] != new["concepts"][var]:
            changed.append(
                {
                    "var": var,
                    "what": "concept",
                    "from": old["concepts"][var],
                    "to": new["concepts"][var],
                }
            )
        if old["names"].get(var) != new["names"].get(var):
            changed.append(
                {
                    "var": var,
                    "what": "name",
                    "from": old["names"].get(var),
                    "to": new["names"].get(var),
                }
            )
        before_attributes, after_attributes = old["attributes"].get(var, {}), new["attributes"].get(
            var, {}
        )
        for role in sorted(before_attributes.keys() | after_attributes.keys()):
            if before_attributes.get(role) != after_attributes.get(role):
                changed.append(
                    {
                        "var": var,
                        "what": role,
                        "from": before_attributes.get(role),
                        "to": after_attributes.get(role),
                    }
                )
    removed_edges, added_edges = old["edges"] - new["edges"], new["edges"] - old["edges"]
    for source, role, target in sorted(removed_edges):  # the same two nodes joined by another role
        for _, other_role, other_target in sorted(added_edges):
            if other_target == target and (source, other_role, target) in added_edges:
                changed.append(
                    {
                        "var": target,
                        "what": "role",
                        "from": role,
                        "to": other_role,
                        "parent": source,
                    }
                )
                break

    def edge(e):
        return {"src": e[0], "role": e[1], "tgt": e[2]}

    return {
        "removed_nodes": sorted(old["concepts"].keys() - new["concepts"].keys()),
        "added_nodes": [
            {"var": v, "concept": new["concepts"][v]}
            for v in sorted(new["concepts"].keys() - old["concepts"].keys())
        ],
        "changed": sorted(changed, key=lambda c: (c["var"], c["what"])),
        "removed_edges": [edge(e) for e in sorted(removed_edges)],
        "added_edges": [edge(e) for e in sorted(added_edges)],
    }
