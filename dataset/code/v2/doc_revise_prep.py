"""Second pass of the v2 document level: put every annotation on the rule anchors.

    venv/bin/python dataset/code/v2/doc_revise_prep.py WORKDIR DOC ...

Rewrites WORKDIR/annotate/<doc>.json (the first run is kept in WORKDIR/annotate_run1/): the
temporal list becomes the skeleton of doc_skeleton.py, one link per event in reading order; the
relation is kept where the first run already used that anchor, otherwise it is "TODO", and for a
main event the first run's other anchor is shown in "was" (the reviser may keep it as an override
when a time word points there). Every other part of the annotation is kept as it was.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doc_skeleton as SK  # noqa: E402

EMPTY = {"conceivers": [], "conceiver_parents": {}, "missing_strength": [], "coref": [], "same_event": [],
         "relations": [], "sentence_flags": [], "notes": []}

if __name__ == "__main__":
    W = Path(sys.argv[1])
    todo = 0
    for d in sys.argv[2:]:
        f = W / "annotate" / f"{d}.json"
        ann = json.loads(f.read_text()) if f.exists() else {"doc_id": d, **EMPTY}
        links = []
        for x in SK.skeleton(d, ann.get("temporal", [])):
            if x.get("anchor") is None:
                continue
            link = {"event": x["event"], "rel": x["rel"] or "TODO", "other": x["anchor"]}
            if x["rel"] is None:
                todo += 1
                if x["main"] and x.get("current"):
                    link["was"] = x["current"]
            links.append(link)
        ann["temporal"] = links
        ann.setdefault("anchor_overrides", [])
        f.write_text(json.dumps(ann, ensure_ascii=False, indent=1))
    print(todo, "links to decide")
