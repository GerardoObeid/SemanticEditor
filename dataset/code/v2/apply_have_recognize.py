"""have-03 -> have-91 (rule C23) and recognize-01 -> recognize-02: 27 nodes read one by one (2026-12-17).

    venv/bin/python dataset/code/v2/apply_have_recognize.py [--apply]

Possession is the abstract have-91 (ARG1 possessor, ARG2 possessum), never PropBank have-03 (C23). Exceptions:
  - "unable to have children" (Gina): have-05, birthing sense, a performance;
  - "have had positive experiences": light verb (C7), the concept is experience-01 and `have` is not a node.
"recognize species / signs / patterns" is recognize-02 (acknowledge as true/familiar), not recognize-01 (applaud).
v3 is written here (backup in reviewed/history/); the expansion rows go to
expansion/work/have_recognize_apply/ (archived after the merge) for `apply_expansion_polish.py --dir=have_recognize_apply`.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from apply_lemma00 import transform  # noqa: E402
from apply_lemma00_sent import why_bad  # noqa: E402

D = HERE.parents[2] / "dataset/data"
TO91 = {":ARG0": ":ARG1", ":ARG1": ":ARG2"}
HAVE05 = {("d0467-s014", "s14h2"), ("d0467-s088", "s88h2")}
ASPECT = {("d0467-s014", "s14h2"): "performance", ("d0467-s088", "s88h2"): "performance",
          ("d0836-s009", "s9h"): "performance",   # had an idea: an event, as in the other cases
          ("d0092-s022", "s22h"): "state",        # had a clear path
          ("d0627-s049", "s49h"): "state"}        # have some popcorn, as in the other 4 of the document
WHOLE = {  # graphs whose structure changes too
    "d0766-s007": """(s7h / have-91
  :ARG1 (s7p / person
        :name (s7n / name
             :op1 "Zero")
        :mod (s7w / wise)
        :mod (s7o / old))
  :ARG2 (s7i / idea)
  :temporal (s7t / thing
        :refer-person 3rd
        :refer-number singular)
  :aspect performance
  :modal-strength full-affirmative)""",
}


def drop_light_have(g, var, event):
    """client :ARG0-of (h / have-03 :ARG1 (e / experience-01 :ARG0 client ...)) -> client :ARG0-of (e / ...)"""
    t = penman.decode(g)
    out = []
    for s, r, x in t.triples:
        if s == var and x == event:
            continue
        if var in (s, x):
            continue
        out.append((s, r, x))
    return penman.encode(penman.Graph(out, top=t.top), indent=-1)


def main(apply):
    total = {}
    for name, path, key, indent in (("v3", D / "v3/reviewed/sentences.jsonl", "sent_id", 4),
                                    ("expansion", D / "v3/expansion/model_output/sentences.jsonl", "uid", -1)):
        rows = [json.loads(line) for line in open(path)]
        changed = []
        for s in rows:
            old = g = s.get("graph")
            sid = s[key]
            if not g or s.get("excluded"):
                continue
            notes = []
            for v, _, c in penman.decode(old).instances():
                if c == "recognize-01" and name == "v3":
                    new, rm = "recognize-02", {}
                elif c == "have-03":
                    new, rm = ("have-05", {}) if (sid, v) in HAVE05 else ("have-91", TO91)
                else:
                    continue
                if sid in WHOLE:
                    g, why = WHOLE[sid], None
                elif sid == "d0048-s001":
                    g, why, new = drop_light_have(g, v, "s1e"), None, "removed (light verb, C7)"
                else:
                    g, why = transform(g, v, new, rm, indent)
                if why:
                    raise SystemExit(f"{sid} {v}: {why}")
                if (sid, v) in ASPECT:
                    t = penman.decode(g)
                    t.triples = [(a, r, ASPECT[sid, v] if (a, r) == (v, ":aspect") else x) for a, r, x in t.triples]
                    g = penman.encode(t, indent=indent)
                notes.append(f"{v}: {c} -> {new}")
            if not notes:
                continue
            bad = why_bad(old, g)
            if bad:
                raise SystemExit(f"{sid}: {bad}\n{g}")
            s["graph"] = g
            changed.append((s, notes))
            total[name] = total.get(name, 0) + len(notes)
            print(name, sid, notes)
        if not apply:
            continue
        if name == "v3":
            for s, notes in changed:
                ch = s.get("v3_changes") or []
                s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + ["have/recognize senses: " + "; ".join(notes)]
            bak = path.parent / "history" / "sentences.before_have_recognize.jsonl"
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, bak)
            with open(path, "w") as f:
                for s in rows:
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")
        else:
            out = D / "v3/expansion/work/have_recognize_apply"
            out.mkdir(parents=True, exist_ok=True)
            with open(out / "out_00.jsonl", "w") as f:
                for s, notes in changed:
                    f.write(json.dumps({"uid": s["uid"], "graph": s["graph"], "changes": notes}, ensure_ascii=False) + "\n")
    print("nodes:", total)


if __name__ == "__main__":
    main("--apply" in sys.argv)
