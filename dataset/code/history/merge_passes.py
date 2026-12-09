"""Merge the judge passes of a growth split: the latest pass that touched a sentence wins. judge_growth.py --third / --merged read the result.
venv/bin/python dataset/code/history/merge_passes.py new20 merged_new20.json judged judged2          # after pass 2
... new20 merged3_new20.json judged judged2 judged3
# after pass 3
"""

import json, sys
from pathlib import Path

G = Path(__file__).resolve().parent / "out/growth"
split, out, parts = sys.argv[1], sys.argv[2], sys.argv[3:]
m = {}
for p in parts:
    f = G / f"{p}_{split}.jsonl"
    if not f.exists():
        continue
    for l in open(f):
        r = json.loads(l)
        m[r["sent_id"]] = {**m.get(r["sent_id"], {}), **r}
json.dump(m, open(G / out, "w"), ensure_ascii=False)
print(f"{len(m)} sentences -> {out}")
