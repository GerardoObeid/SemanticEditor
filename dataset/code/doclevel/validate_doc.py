"""Structure check of a document-level annotation (rules DL1-DL4, DL7, DL8 of OUR_GUIDELINES.md; the
judgement part is not checked).
Annotation = {"temporal": [{"event","rel","other"}], "modal": [{"source","strength","event"}],
"coref": [[var,...]],
              "relations": [{"rel","from","to","cue"}], "same_event": [[var,...]]}.
              validate(doc_id, ann) -> list of problems (empty = ok).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import doc_view as V

REL_T = {"before", "after", "overlap", "contained"}
STRENGTH = {
    "full-affirmative",
    "partial-affirmative",
    "neutral-affirmative",
    "full-negative",
    "partial-negative",
    "neutral-negative",
}
REL_D = {"cause", "condition", "contrast"}


def sent_of(v):
    return (
        v.split("s", 1)[1].rstrip("abcdefghijklmnopqrstuvwxyz0123456789")
        if False
        else int("".join(__import__("itertools").takewhile(str.isdigit, v[1:])))
    )


def validate(doc_id, ann):
    P = []
    sents = V.load_doc(doc_id)
    text = {n: t.lower() for n, t, g in sents}
    nodes = {}
    for n, t, g in sents:
        for v, c, ev, name, a, at in V.nodes_of(g):
            nodes[v] = (c, ev, n)
    events = {v for v, (c, ev, n) in nodes.items() if ev}

    def need(v, kind, where):
        if v not in nodes:
            P.append(f"{where}: unknown node {v}")
            return False
        if kind == "event" and v not in events:
            P.append(f"{where}: {v} is not an event")
            return False
        if kind == "entity" and v in events:
            P.append(f"{where}: {v} is an event, not an entity")
            return False
        return True

    # DL2 temporal: every event but one has exactly one link, one tree
    link = {}
    for i, t in enumerate(ann.get("temporal", [])):
        e, o, r = t.get("event"), t.get("other"), t.get("rel")
        if r not in REL_T:
            P.append(f"DL2: relation {r!r} is not in {sorted(REL_T)}")
        if need(e, "event", "DL2") and need(o, "event", "DL2"):
            if e == o:
                P.append(f"DL2: {e} linked to itself")
            if e in link:
                P.append(f"DL2: {e} has more than one temporal link")
            link[e] = o
    free = events - set(link)
    if events and len(free) != 1:
        P.append(
            f"DL2: {len(free)} events without a temporal link (exactly one root is allowed): {sorted(free)[:6]}"
        )
    for e in link:
        seen, x = set(), e
        while x in link and x not in seen:
            seen.add(x)
            x = link[x]
        if x in seen:
            P.append(f"DL2: cycle through {e}")
            break
    # DL3 modal: exactly one link per event, tree rooted at author
    src = {}
    for m in ann.get("modal", []):
        s, st, e = m.get("source"), m.get("strength"), m.get("event")
        if st not in STRENGTH:
            P.append(f"DL3: strength {st!r} is not valid")
        if s != "author" and not need(s, "event", "DL3"):
            continue
        if need(e, "event", "DL3"):
            if e in src:
                P.append(f"DL3: {e} has more than one modal link")
            src[e] = s
    for e in events - set(src):
        P.append(f"DL3: event {e} has no modal link")
    for e in src:
        seen, x = set(), e
        while x != "author" and x in src and x not in seen:
            seen.add(x)
            x = src[x]
        if x != "author":
            P.append(f"DL3: {e} does not reach author")
            break
    # DL4 / DL8 chains
    used4 = set()
    for ch in ann.get("coref", []):
        if len(ch) < 2:
            P.append("DL4: chain of fewer than two nodes")
            continue
        ok = all(need(v, "entity", "DL4") for v in ch)
        if ok and len({nodes[v][2] for v in ch}) < 2:
            P.append(f"DL4: chain {ch} is inside one sentence")
        for v in ch:
            if v in used4:
                P.append(f"DL4: {v} is in two chains")
            used4.add(v)
    used8 = set()
    for ch in ann.get("same_event", []):
        if len(ch) < 2:
            P.append("DL8: chain of fewer than two nodes")
            continue
        if all(v in nodes for v in ch):
            if len({nodes[v][2] for v in ch}) < 2:
                P.append(f"DL8: chain {ch} is inside one sentence")
            first = min(ch, key=lambda v: nodes[v][2])
            if first not in events:
                P.append(f"DL8: the earliest node {first} is not an event")
        else:
            P.append(f"DL8: unknown node in {ch}")
        for v in ch:
            if v in used8:
                P.append(f"DL8: {v} is in two chains")
            if v in used4:
                P.append(f"DL8/DL4: {v} is in both kinds of chain")
            used8.add(v)
    # DL7 links between sentences
    for r in ann.get("relations", []):
        a, b, k, cue = r.get("from"), r.get("to"), r.get("rel"), (r.get("cue") or "").lower()
        if k not in REL_D:
            P.append(f"DL7: relation {k!r} is not in {sorted(REL_D)}")
            continue
        if need(a, "event", "DL7") and need(b, "event", "DL7"):
            if nodes[a][2] == nodes[b][2]:
                P.append(f"DL7: {a} and {b} are in the same sentence")
            if not cue or not any(cue in text[n] for n in (nodes[a][2], nodes[b][2])):
                P.append(f"DL7: cue {cue!r} not found in either sentence")
    return P
