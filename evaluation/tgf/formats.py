"""Format detection and profiles for TGF.

A PROFILE says how a graph format writes the things the metric looks for. Today the content categories (names, numbers,
negations, events, dates) read any PENMAN graph, so a profile only changes the RELATION markers (how `because`, `if` ... are
written) and the report. A format that is not PENMAN needs an adapter that turns it into PENMAN first (see api.py).

    detect_format(graphs) -> (name, evidence)   name in "umr", "umr-release", "amr", "penman", "unknown"
"""
from dataclasses import dataclass, field

import penman
from penman.models.noop import model as NOOP


@dataclass
class Profile:
    name: str
    description: str
    # relation family -> edge labels and concepts that express it
    rel_edges: dict = field(default_factory=dict)
    rel_concepts: dict = field(default_factory=dict)


def with_inverse(d):
    return {k: set(v) | {x + "-of" for x in v} for k, v in d.items()}


EDGES = with_inverse({"cause": {":cause"}, "condition": {":condition"}, "concession": {":concession"}, "purpose": {":purpose"}, "temporal": {":temporal"}})
RELEASE_EDGES = with_inverse({"cause": {":cause", ":reason"}, "condition": {":condition"}, "concession": {":concession"}, "purpose": {":purpose"}, "temporal": {":temporal"}})
AMR_CONCEPTS = {"cause": {"cause-01", "result-01"}, "condition": {"have-condition-91"}, "concession": {"have-concession-91"}, "purpose": {"purpose-01"}}

PROFILES = {
    "umr": Profile("umr", "UMR sentence graph as written by our guidelines: relations are edges (:cause, :condition ...), inverse forms accepted.", EDGES, {}),
    "umr-release": Profile("umr-release", "UMR release layout: as umr, and :reason is the cause label.", RELEASE_EDGES, {}),
    "amr": Profile("amr", "AMR or AMR-derived graph: the same relation may be an edge or a concept (cause-01, have-condition-91 ...).", EDGES, AMR_CONCEPTS),
    "penman": Profile("penman", "Unknown PENMAN dialect: both forms are accepted.", EDGES, AMR_CONCEPTS),
}


def detect_format(graphs, sample=300):
    """Guess the format of a list of graph strings. Returns (name, evidence). `unknown` means most graphs are not PENMAN."""
    graphs = [g for g in graphs if g][:sample]
    if not graphs:
        return "unknown", {"graphs": 0}
    ok = aspect = modal = wiki = refer = 0
    for g in graphs:
        try:
            tr = penman.decode(g, model=NOOP)
        except Exception:
            continue
        ok += 1
        roles = {r for _, r, _ in tr.triples}
        aspect += ":aspect" in roles
        modal += ":modal-strength" in roles
        refer += ":refer-number" in roles or ":refer-person" in roles
        wiki += ":wiki" in roles
    ev = {"graphs": len(graphs), "readable": ok, "share_aspect": round(aspect / len(graphs), 3), "share_modal_strength": round(modal / len(graphs), 3),
          "share_refer": round(refer / len(graphs), 3), "share_wiki": round(wiki / len(graphs), 3)}
    if ok < 0.8 * len(graphs):
        return "unknown", ev
    if ev["share_aspect"] >= 0.3 or ev["share_modal_strength"] >= 0.3:
        return ("umr-release" if ev["share_wiki"] >= 0.05 else "umr"), ev
    return ("amr" if ev["share_wiki"] > 0 or ev["share_aspect"] < 0.1 else "penman"), ev
