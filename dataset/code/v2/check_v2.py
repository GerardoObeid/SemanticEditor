"""The v2 gate: the v1 checker (dataset/code/gate/check.py) plus the rules of guidelines v1.1.

    from check_v2 import check, flags
    check(graph)        -> sorted hard issues (a graph with any is not accepted)
    flags(graph, text)  -> sorted items a person or a model must look at (not failures by themselves)

    venv/bin/python dataset/code/v2/check_v2.py FILE.jsonl   # counts over a file with "graph" (and "text")

The v1 checker is left unchanged because other parts of the project still use it. Two things it
does differently from v1.1 are handled here: it knows `:poss` (v1.1 writes `:possessor`), and it
accepts any `-91/-92` concept as an event without checking the name.
"""

import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gate"))
import check as V1  # noqa: E402

ABSTRACT = V1.ABSTRACT | {
    "have-degree-91",
    "have-quant-91",
    "include-91",
    "rate-entity-91",
    "but-91",
    "contrast-91",
    "unexpected-co-occurrence-91",
}
# last numbered role of each predicate (table 3.5); the coordinators and rate-entity-91 have no limit here
LAST_ARG = {"have-91": 2, "belong-91": 2, "exist-91": 2, "have-place-91": 2, "have-mod-91": 2, "identity-91": 2,
            "have-role-91": 3, "include-91": 3, "have-org-role-92": 4, "have-rel-role-92": 5,
            "have-degree-91": 5, "have-quant-91": 5}
LEMMAS = {f.rsplit("-", 1)[0] for f in V1.FRAMES}
OLD_TYPES = {"nationality": "country", "city": "human-settlement"}
ARTICLES = {"the", "a", "an", "The", "A", "An"}
GENERIC = {"person", "thing"}
SPEECH_CUE = re.compile(r"\b(said|says|say|told|tells|tell|asked|asks|added|adds|replied|explained|stated|announced|claimed|wrote)\b", re.I)
SPEECH_FRAME = re.compile(r"/ (say|tell|ask|add|reply|explain|state|announce|claim|write|report)-\d\d\b")


def plain(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def _decode(graph):
    return penman.decode(graph, model=NOOP)


def check(graph):
    """Hard issues of v1.1 (the v1 issues included)."""
    out = set(V1.check(re.sub(r":possessor(?=(?:-of)?\s)", ":poss", graph)))
    bare = re.sub(r'"[^"]*"', "", graph)  # penman ignores what follows the graph, so an extra ")" decodes
    if bare.count("(") != bare.count(")"):
        out.add("unbalanced_parentheses")
    if re.search(r":poss(?=\s)", graph):
        out.add("v11_poss_spelling")
    try:
        g = _decode(graph)
    except Exception:
        return sorted(out | {"decode_error"})
    if any(t is None for _, _, t in g.triples):
        out.add("role_without_value")
    inst = {v: c for v, _, c in g.instances()}
    for v, c in inst.items():
        if not isinstance(c, str):
            continue
        if re.search(r"-9[12]$", c) and c not in ABSTRACT:
            out.add(f"v11_abstract_unknown:{c}")
        m = re.match(r"(.+)-00$", c)
        if m and m.group(1) in LEMMAS:
            out.add(f"v11_frame_exists:{c}")
        if c == "amr-unknown":  # forbidden like umr-unknown (amendment 2026-11-29)
            out.add("umr_unknown")
        if c == "have-03":  # possession is have-91 (C23; 2026-12-17)
            out.add("have03_possession")
        if c in OLD_TYPES:
            out.add(f"v11_type:{c}")
    # table 3.5: the roles of the abstract predicates start at ARG1 (2026-12-17)
    for s, r, t in g.triples:
        v = s if r == ":ARG0" else t if r == ":ARG0-of" else None
        if v in inst and re.search(r"-9[12]$", str(inst[v])):
            out.add(f"abstract_arg0:{inst[v]}")
        m = re.match(r":ARG(\d)(-of)?$", r)
        c = inst.get(t if m and m.group(2) else s)
        if m and int(m.group(1)) > LAST_ARG.get(c, 9):
            out.add(f"abstract_role_unknown:{c}:ARG{m.group(1)}")
    attrs = {}
    for v, r, val in g.attributes():
        attrs.setdefault(v, {})[r] = val
    for v, a in attrs.items():
        # A9: a negated event carries a negative modal strength
        if a.get(":polarity") == "-" and str(a.get(":modal-strength", "")).endswith("-affirmative"):
            out.add("v11_negated_affirmative")
    for v, r, val in g.attributes():
        if r == ":refer-number" and val == "singular" and inst.get(v) not in GENERIC:
            out.add(f"v11_singular_on_noun:{inst.get(v)}")
        # C20: only a LEADING article is suspect; one inside a title ("Down in a Hole") is part of the name
        if r == ":op1" and inst.get(v) == "name" and val.strip('"') in {"the", "a", "an"}:
            out.add("v11_name_article")
    return sorted(out)


def flags(graph, text):
    """Items that need a judgement (queued for the workflow), not failures."""
    out = set()
    try:
        g = _decode(graph)
    except Exception:
        return []
    inst = {v: c for v, _, c in g.instances()}
    ptext = plain(text)
    for v, r, val in g.attributes():
        if r.startswith(":op") and inst.get(v) == "name":
            w = val.strip('"')
            if w in {"The", "A", "An"}:
                out.add(f"name_capital_article:{w}")
            elif w and w not in text:
                if plain(w) in ptext:
                    out.add(f"name_accent:{w}")
                else:
                    out.add(f"name_not_in_text:{w}")
    if SPEECH_CUE.search(text) and not SPEECH_FRAME.search(graph):
        out.add("speech_cue_without_speech_event")
    return sorted(out)


if __name__ == "__main__":
    rows = [json.loads(line) for line in open(sys.argv[1])]
    hard, soft, ok = collections.Counter(), collections.Counter(), 0
    for r in rows:
        h = check(r["graph"]) if r.get("graph") else []
        ok += not h
        for i in h:
            hard[i.split(":")[0]] += 1
        for i in flags(r.get("graph", ""), r.get("text", "")) if r.get("graph") else []:
            soft[i.split(":")[0]] += 1
    print(f"{ok} of {len(rows)} graphs pass the v1.1 gate")
    print("hard:", dict(hard.most_common()))
    print("flags:", dict(soft.most_common()))
