"""Convert a PENMAN graph between label conventions so datasets can be compared on equal terms.

    to_ours(graph)     release labels -> ours:  :reason :cause, :poss :possessor, :destination :goal, :list-item :li, :wiki dropped
    to_release(graph)  ours -> release labels:  :cause :reason, :possessor :poss, :goal :destination, :li :list-item
Inverse forms follow (:reason-of <-> :cause-of). Nothing else is changed. A graph that does not parse is returned as it was.
"""
import penman
from penman.models.noop import model as NOOP

RELEASE_TO_OURS = {":reason": ":cause", ":poss": ":possessor", ":destination": ":goal", ":list-item": ":li"}
OURS_TO_RELEASE = {v: k for k, v in RELEASE_TO_OURS.items()}


def _convert(graph, mapping, drop=()):
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return graph
    full = dict(mapping)
    full.update({k + "-of": v + "-of" for k, v in mapping.items()})
    triples = []
    for s, r, t in g.triples:
        if r in drop:
            continue
        triples.append((s, full.get(r, r), t))
    return penman.encode(penman.Graph(triples, top=g.top), model=NOOP, indent=4)


def to_ours(graph):
    return _convert(graph, RELEASE_TO_OURS, drop=(":wiki",))


def to_release(graph):
    return _convert(graph, OURS_TO_RELEASE)
