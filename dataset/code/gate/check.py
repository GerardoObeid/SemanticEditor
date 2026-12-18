"""Graph-level checker for OUR_GUIDELINES.md (the V rules that matter for this pass). check(graph)
-> sorted list of issue strings. No model."""

import json, re, collections, logging
from pathlib import Path
import penman

logging.disable(logging.CRITICAL)
ROOT = Path(__file__).resolve().parents[3]
G = ROOT / "dataset/guidelines"
FRAMES = {}
for l in open(ROOT / "propbank/data/frames.jsonl"):
    r = json.loads(l)
    FRAMES[r["frame_id"]] = set(r["roles_list"])
ABSTRACT = {
    "have-91",
    "belong-91",
    "exist-91",
    "have-place-91",
    "have-mod-91",
    "have-role-91",
    "have-org-role-92",
    "have-rel-role-92",
    "identity-91",
}
COORD = {"and", "or", "but-91", "contrast-91", "unexpected-co-occurrence-91"}
NONCORE = set(
    """:temporal :duration :frequency :place :direction :path :goal :source :extent :manner :instrument :companion :affectee :material
:purpose :cause :condition :concession :mod :poss :part :age :group :topic :medium :example :name :ord :unit :scale :range :value :li :polite :other-role
:calendar :century :day :dayperiod :decade :era :month :quarter :season :time :timezone :weekday :year :year2 :quant""".split()
)
ATTRS = {
    ":aspect",
    ":modal-strength",
    ":mode",
    ":polarity",
    ":refer-person",
    ":refer-number",
    ":quant",
    ":value",
    ":degree",
}
ASPECT = {"state", "habitual", "activity", "endeavor", "performance", "process"}
DATE = {
    ":calendar",
    ":century",
    ":day",
    ":dayperiod",
    ":decade",
    ":era",
    ":month",
    ":quarter",
    ":season",
    ":time",
    ":timezone",
    ":weekday",
    ":year",
    ":year2",
}
FORBID_C = {
    "multiple",
    "very",
    "so",
    "really",
    "extremely",
    "have-condition-91",
    "have-concession-91",
    "be",
    "say-00",
}
VAGUE = {
    "many",
    "much",
    "few",
    "little",
    "several",
    "some",
    "all",
    "most",
    "any",
    "each",
    "every",
    "no",
}
APPROX = {"more-than", "less-than", "at-least", "at-most", "approximately", "range"}
MODAL_VALUES = {
    "full-affirmative",
    "partial-affirmative",
    "neutral-affirmative",
    "full-negative",
    "partial-negative",
    "neutral-negative",
    # lexicons.json modal.values; :modal-strength sits on events, beside :aspect (decision 2026-11-29)
}
NUM = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")


def is_event(c):
    if not isinstance(c, str):
        return False
    if c in ABSTRACT:
        return True
    if c in COORD or c == "rate-entity-91":
        return False
    return bool(
        re.search(r"-\d{2,3}$", c)
        # every sense id, abstract predicates -91/-92 included (A3, A5 step 3: they are states); changed
        # 2026-11-22
    )


def check(graph):
    out = set()
    try:
        g = penman.decode(graph)
    except Exception:
        return ["decode_error"]
    try:
        if penman.decode(penman.encode(g)) != g:
            out.add("round_trip")
    except Exception:
        out.add("round_trip")
    inst = {}
    for s, r, t in g.triples:
        if r == ":instance":
            if s in inst:
                out.add("two_concepts")
            inst[s] = t
    if any(n > 1 for n in collections.Counter(g.triples).values()):
        out.add("duplicate_triple")
    used = {s for s, _, _ in g.triples}
    for s, r, t in g.triples:
        if r != ":instance" and isinstance(t, str) and t in used:
            used.add(t)
    for s, r, t in g.triples:
        if r != ":instance" and isinstance(t, str) and not t.startswith('"') and t in inst:
            continue
    if used - set(inst):
        out.add("node_without_concept")
    asp = collections.defaultdict(list)
    roles = collections.defaultdict(set)
    modal_nodes = []
    for s, r, t in g.triples:
        if r == ":instance":
            continue
        base = re.sub(r"-of$", "", r) if re.match(r":ARG\d-of$", r) else r
        if r == ":aspect":
            asp[s].append(t)
            if t not in ASPECT:
                out.add(f"aspect_value:{t}")
            continue
        if r in ATTRS:
            if r == ":modal-strength":
                if t not in MODAL_VALUES:
                    out.add(f"modal_value:{t}")
                modal_nodes.append(s)
            if r == ":mode" and t not in {"imperative", "interrogative", "expressive"}:
                out.add(f"mode_value:{t}")
            if r == ":polarity" and t != "-" and t not in inst:
                out.add(f"polarity_value:{t}")
            if r == ":refer-person" and t not in {"1st", "2nd", "3rd"}:
                out.add(f"person_value:{t}")
            if r == ":refer-number" and t not in {"singular", "plural"}:
                out.add(f"number_value:{t}")
            if r == ":degree" and t not in {"intensifier", "downtoner", "equal"}:
                out.add(f"degree_value:{t}")
            if r == ":quant" and t not in inst and not NUM.match(str(t)) and t not in VAGUE:
                out.add(f"quant_value:{t}")
            if r == ":value" and not NUM.match(str(t)):
                out.add(f"value_nonnumber:{t}")
            continue
        if re.fullmatch(r":ARG[0-6](-of)?", r):
            roles[s].add(r)
            continue
        if re.fullmatch(r":op\d+", r):
            continue
        if r not in NONCORE:
            out.add(f"role_not_allowed:{r}")
        if r in DATE and inst.get(s) != "date-entity":
            out.add(f"date_role_outside_date:{r}")
        if r == ":wiki":
            out.add("wiki")
    for v, c in inst.items():
        if not isinstance(c, str):
            out.add("node_without_concept")
            continue
        if c == "umr-unknown":
            out.add(
                "umr_unknown"
                # decision 2026-11-29: umr-unknown nodes are to be removed (replacement not decided
                # yet); the gate reports them so they can be counted
            )
        if c in FORBID_C:
            out.add(f"forbidden_concept:{c}")
        if (
            c in ABSTRACT
            or c in COORD
            or c == "name"
            or c.endswith("-entity")
            or c.endswith("-quantity")
        ):
            pass
        elif re.search(r"-\d{2,3}$", c):
            if c not in FRAMES and not c.endswith(("-00", "-91", "-92")):
                out.add(
                    f"frame_unknown:{c}"
                    # -91/-92 = UMR abstract predicates (gold dev+test: 144 uses, 123 graphs; changed
                    # 2026-11-22)
                )
        elif " " in c or "_" in c or c != c.lower() and not c.startswith('"'):
            out.add(f"concept_form:{c}")
        if asp[v] and not is_event(c):
            out.add(f"aspect_on_non_event:{c}")
        if v in modal_nodes and not asp[v]:
            out.add(f"modal_on_non_event:{c}")
        if is_event(c):
            n = len(asp[v])
            if n == 0:
                out.add("aspect_missing")
            if n > 1:
                out.add("aspect_twice")
        if c in FRAMES:
            for r in roles[v]:
                a = re.sub(r"-of$", "", r)
                if a[1:] not in FRAMES[c]:
                    out.add(f"role_not_in_frame:{c}{a}")
        if c in ABSTRACT:
            for r in roles[v]:
                if r.endswith("-of"):
                    out.add(f"abstract_inverse:{c}")
        if c == "name":
            kids = [(r, t) for s, r, t in g.triples if s == v and r not in {":instance"}]
            if any(not re.fullmatch(r":op\d+", r) for r, _ in kids):
                out.add("name_non_op")

    def walk(node):
        v, edges = node
        kids = [e for e in edges if e[0] not in ("/", ":instance")]
        c = next((e[1] for e in edges if e[0] in ("/", ":instance")), None)
        if c in ("person", "thing") and not kids:
            out.add(f"bare_placeholder:{v}")
        for r, t in kids:
            if isinstance(t, tuple):
                walk(t)

    try:
        walk(penman.parse(graph).node)
    except Exception:
        pass
    for s, r, t in g.triples:
        if r == ":instance" or re.fullmatch(r":op\d+", r) or not isinstance(t, str):
            continue
        if r == ":name" and inst.get(t) != "name":
            out.add("name_child_not_name")
    return sorted(out)


if __name__ == "__main__":
    import sys

    for l in open(G / "examples.jsonl"):
        d = json.loads(l)
        i = check(d["graph"])
        if i:
            print(d["id"], i)
