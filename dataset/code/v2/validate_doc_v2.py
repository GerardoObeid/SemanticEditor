"""Structure check of a v2 document-level annotation (guidelines v1.2, section 7).

DL1, DL2, DL4, DL7 and DL8 are checked by dataset/code/doclevel/validate_doc.py as before. DL3 and
DL6 changed in v1.2 and are checked here:
- DL3: the modal dependency is a tree rooted at `author` whose inner nodes are conceivers: `author`,
  `null-conceiver` or an ENTITY node of the document (the one who says, thinks or wants; UMR 4-3).
  Every event has exactly one link (source :strength event); every conceiver other than author has
  exactly one link from its parent conceiver; a conceiver's sentence is not later than the sentence
  of the events it is the source of.
- DL2 anchors (v1.2 second pass): every temporal link uses the anchor of doc_skeleton.py; a MAIN
  event may use another earlier event only when it is listed in "anchor_overrides" with a reason.
  A relation "TODO" (left by the skeleton) is an error.
- DL6: the strength of an event is the `:modal-strength` of its sentence graph; an event without one
  needs a value in "missing_strength".
    validate(doc_id, ann) -> list of problems (empty = ok)
"""

import os
import sys
from pathlib import Path

os.environ["SEMPROJ_DOC_SOURCE"] = "v2"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "doclevel"))
sys.path.insert(0, str(HERE))
import doc_view as V  # noqa: E402
import validate_doc as VD  # noqa: E402

ROOTS = {"author", "null-conceiver"}


def sent_no(v):
    import re
    m = re.match(r"s(\d+)", v)
    return int(m.group(1)) if m else 0


def validate(doc_id, ann):
    P = [p for p in VD.validate(doc_id, {**ann, "modal": []}) if not p.startswith("DL3")]
    import doc_skeleton as SK
    sk = {x["event"]: x for x in SK.skeleton(doc_id)}
    over = {o["event"] for o in ann.get("anchor_overrides", []) if o.get("reason")}
    for t in ann.get("temporal", []):
        x = sk.get(t.get("event"))
        if not x or x.get("anchor") is None or t.get("other") == x["anchor"]:
            continue
        if not x["main"]:
            P.append(f"DL2: {t['event']} is subordinate; its anchor is its governor {x['anchor']}, not {t.get('other')}")
        elif t["event"] not in over:
            P.append(f"DL2: main event {t['event']} anchored to {t.get('other')} instead of {x['anchor']} without an anchor_overrides reason")
        elif sent_no(t.get("other", "s0")) > sent_no(t["event"]):
            P.append(f"DL2: override of {t['event']} points to a later sentence")
    nodes, strength = {}, {}
    for n, _, g in V.load_doc(doc_id):
        for v, c, ev, name, args, attrs in V.nodes_of(g):
            nodes[v] = (ev, n)
            if ev:
                strength[v] = next((a.split("=", 1)[1] for a in attrs if a.startswith("modal-strength=")), None)
    events = {v for v, (ev, _) in nodes.items() if ev}
    given = {m["event"]: m.get("strength") for m in ann.get("missing_strength", [])}
    parent, of_event = {}, {}
    for m in ann.get("modal", []):
        s, st, e = m.get("source"), m.get("strength"), m.get("event")
        if st not in VD.STRENGTH:
            P.append(f"DL3: {e}: strength {st!r} is not valid")
        if s not in ROOTS and (s not in nodes or nodes[s][0]):
            P.append(f"DL3: source {s} of {e} is not author, null-conceiver or an entity node")
            continue
        if m.get("conceiver"):
            if e in parent:
                P.append(f"DL3: conceiver {e} has more than one link")
            parent[e] = s
            continue
        if e not in events:
            P.append(f"DL3: {e} is not an event")
            continue
        if e in of_event:
            P.append(f"DL3: {e} has more than one modal link")
        of_event[e] = s
        if s in nodes and nodes[s][1] > nodes[e][1]:
            P.append(f"DL3: conceiver {s} comes after its event {e}")
        want = strength.get(e) or given.get(e)
        if want and st != want:
            P.append(f"DL6: {e} has {st} but its sentence graph has {want}; flag the sentence instead")
        if not strength.get(e) and not given.get(e):
            P.append(f"DL6: {e} has no strength in its graph and none in missing_strength")
    for e in sorted(events - set(of_event)):
        P.append(f"DL3: event {e} has no modal link")
    for c in {s for s in of_event.values() if s != "author"} - set(parent):
        P.append(f"DL3: conceiver {c} has no link from author or another conceiver")
    for c in parent:
        seen, x = set(), c
        while x != "author" and x in parent and x not in seen:
            seen.add(x)
            x = parent[x]
        if x != "author":
            P.append(f"DL3: conceiver {c} does not reach author")
    for f in ann.get("sentence_flags", []):
        if f.get("node") not in nodes:
            P.append(f"flag: unknown node {f.get('node')}")
    return P
