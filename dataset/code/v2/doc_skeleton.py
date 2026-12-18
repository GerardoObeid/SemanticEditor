"""Temporal anchors by rule (DL2, v1.2 second pass): the anchor of every event is fixed by program,
annotators choose only the relation. One anchor per event, always the same one for the same graph,
so the layer is consistent across documents and learnable by the document model.

    venv/bin/python dataset/code/v2/doc_skeleton.py WORKDIR DOC ...   # writes WORKDIR/skeleton/<doc>.json

Anchors:
- a subordinate event (an event above it in its sentence graph) -> its nearest governing event;
- the first main event (no event above it) of sentence n -> the first main event of the closest
  earlier sentence that has one; the first main event of the document is the root;
- a further main event of the same sentence (coordination) -> the main event before it.
An annotator may move a MAIN event's anchor to an earlier event that a time word or an explicit
reference of its sentence points to ("override", with the words as reason); subordinate anchors
never move.
Each item: {"event", "anchor", "main", "rel"}: rel is copied from the current annotation when it
already links the event to that anchor, otherwise null (to be chosen).
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doc_audit as A  # noqa: E402


def skeleton(doc, current=None):
    S = A.V.load_doc(doc)
    cur = {t["event"]: t for t in (current or [])}
    items, prev_main = [], None
    for n, _, g in S:
        inst, att, gov, _ = A.graph_info(g)
        order = [x[0] for x in A.V.nodes_of(g) if x[0] in gov]  # reading order of the graph
        first_main = None
        last_main = None
        for v in order:
            if gov[v]:
                anchor, main = gov[v], False
            else:
                main = True
                if first_main is None:
                    first_main = v
                    anchor = prev_main
                else:
                    anchor = last_main
                last_main = v
            if anchor is None:
                items.append({"event": v, "anchor": None, "main": True, "rel": None, "root": True})
                continue
            c = cur.get(v)
            items.append({"event": v, "anchor": anchor, "main": main,
                          "rel": c["rel"] if c and c["other"] == anchor else None,
                          "current": {"other": c["other"], "rel": c["rel"]} if c and c["other"] != anchor else None})
        if first_main:
            prev_main = first_main
    return items


if __name__ == "__main__":
    W = Path(sys.argv[1])
    tot = changed = mains = 0
    (W / "skeleton").mkdir(exist_ok=True)
    for d in sys.argv[2:]:
        f = W / "annotate" / f"{d}.json"
        cur = json.loads(f.read_text())["temporal"] if f.exists() else []
        sk = skeleton(d, cur)
        (W / "skeleton" / f"{d}.json").write_text(json.dumps({"doc_id": d, "anchors": sk}, ensure_ascii=False, indent=1))
        tot += len(sk)
        changed += sum(1 for x in sk if x.get("anchor") and x["rel"] is None)
        mains += sum(1 for x in sk if x.get("anchor") and x["rel"] is None and x["main"])
    print(f"{tot} events; {changed} need a relation ({mains} of them main events)")
