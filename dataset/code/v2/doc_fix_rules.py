"""Rule fixes of the document-level links of the expansion's model output (DL2, DL3, DL6). No model.

    venv/bin/python dataset/code/v2/doc_fix_rules.py OUT.jsonl [DOC ...]   # all documents if none given

Reads dataset/data/v3/expansion/model_output/{sentences,documents}.jsonl; writes one line per document
{doc_id, annotation, problems_before, problems_after, fixes}. It does not change model_output.

  DL2 anchor     a temporal link whose anchor is not the one doc_skeleton.py fixes is moved to that
                 anchor; the relation (before/after/overlap/contained) is kept and listed in
                 `rel_unchecked`, since it was chosen against the old anchor.
  DL3 non-event  a modal link whose event is not an event node is removed.
  DL3 conceiver  a conceiver with no link from author or another conceiver gets one from author
                 (full-affirmative), as in the release.
  DL3 missing    an event with no modal link gets (author, strength of its sentence graph); only when
                 the graph has a strength.
  DL6            a modal link whose strength differs from the event's :modal-strength gets the graph's
                 value (the sentence graph is the one that counts, DL6).
"""

import copy
import json
import os
import re
import sys
from pathlib import Path

os.environ["SEMPROJ_DOC_SOURCE"] = "v2"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "dataset/code/doclevel"))
import doc_view as V  # noqa: E402
import doc_skeleton as SK  # noqa: E402
import validate_doc_v2 as VAL  # noqa: E402

MO = ROOT / "dataset/data/v3/expansion/model_output"


def load_expansion():
    V._V2_CACHE.clear()
    for line in open(MO / "sentences.jsonl"):
        r = json.loads(line)
        if r["graph"] and r["valid"]:
            V._V2_CACHE.setdefault(r["doc_id"], []).append((int(r["uid"].split("-s")[1]), r["text"], r["graph"]))


def strengths(doc_id):
    out, events = {}, set()
    for _, _, g in V.load_doc(doc_id):
        for v, c, ev, name, args, attrs in V.nodes_of(g):
            if ev:
                events.add(v)
                out[v] = next((a.split("=", 1)[1] for a in attrs if a.startswith("modal-strength=")), None)
    return events, out


def fix(doc_id, ann):
    ann = copy.deepcopy(ann)
    log = {"dl2_reanchored": 0, "dl3_nonevent_removed": 0, "dl3_conceiver_linked": 0, "dl3_missing_added": 0, "dl6_strength_set": 0}
    rel_unchecked = []
    sk = {x["event"]: x for x in SK.skeleton(doc_id)}
    for t in ann.get("temporal", []):
        x = sk.get(t.get("event"))
        if x and x.get("anchor") and t.get("other") != x["anchor"]:
            t["other"] = x["anchor"]
            rel_unchecked.append(t["event"])
            log["dl2_reanchored"] += 1
    events, st = strengths(doc_id)
    modal = []
    for m in ann.get("modal", []):
        if not m.get("conceiver") and m.get("event") not in events:
            log["dl3_nonevent_removed"] += 1
            continue
        if not m.get("conceiver") and st.get(m["event"]) and m.get("strength") != st[m["event"]]:
            m["strength"] = st[m["event"]]
            log["dl6_strength_set"] += 1
        modal.append(m)
    linked = {m["event"] for m in modal if not m.get("conceiver")}
    for e in sorted(events - linked):
        if st.get(e):
            modal.append({"source": "author", "strength": st[e], "event": e})
            log["dl3_missing_added"] += 1
    parent = {m["event"] for m in modal if m.get("conceiver")}
    for c in sorted({m["source"] for m in modal if not m.get("conceiver")} - {"author"} - parent):
        modal.append({"source": "author", "strength": "full-affirmative", "event": c, "conceiver": True})
        log["dl3_conceiver_linked"] += 1
    ann["modal"] = modal
    if rel_unchecked:
        ann["rel_unchecked"] = rel_unchecked
    return ann, log


def main(out, docs):
    load_expansion()
    rows = {json.loads(line)["doc_id"]: json.loads(line) for line in open(MO / "documents.jsonl")}
    docs = docs or list(rows)
    with open(out, "w") as f:
        for d in docs:
            ann0 = rows[d]["annotation"]
            p0 = VAL.validate(d, ann0)
            ann1, log = fix(d, ann0)
            p1 = VAL.validate(d, ann1)
            f.write(json.dumps({"doc_id": d, "annotation": ann1, "problems_before": p0, "problems_after": p1, "fixes": log}, ensure_ascii=False) + "\n")
            print(d, len(p0), "->", len(p1), log)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
