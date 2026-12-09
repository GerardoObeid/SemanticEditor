"""Check named-entity types against the closed list of rule C21 (OUR_GUIDELINES.md).
Read-only: counts and lists nodes with :name whose type is not in the list.
Usage: venv/bin/python -B dataset/code/improve/check_ne_types.py [--sets v1/new20 v1/new40 v1/old40]
"""

import re, json, glob, collections, sys
from pathlib import Path
import penman

ROOT = Path(__file__).resolve().parents[3]
txt = (ROOT / "dataset/guidelines/OUR_GUIDELINES.md").read_text()
line = next(l for l in txt.split("\n") if l.startswith("- **C21**"))
ALLOWED = set(re.findall(r"`([a-z\-, ]+)`", line)[0].replace(" ", "").split(","))


def bad_types(graph):
    g = penman.decode(graph)
    inst = {s: t for s, r, t in g.triples if r == ":instance"}
    return [
        (s, inst.get(s))
        for s, r, t in g.triples
        if r == ":name" and inst.get(t) == "name" and inst.get(s) not in ALLOWED
    ]


if __name__ == "__main__":
    cnt = collections.Counter()
    rows = []
    total = 0
    for f in sorted(glob.glob(str(ROOT / "dataset/data/v1/*/*.jsonl"))):
        if "/audit/" in f or "/fix/" in f or "/review/" in f:
            continue
        for l in open(f):
            d = json.loads(l)
            for s in d.get("sentences", [d]):
                g = s.get("graph") or s.get("final_graph")
                if not g:
                    continue
                total += 1
                try:
                    b = bad_types(g)
                except Exception:
                    continue
                for v, t in b:
                    cnt[t] += 1
                    rows.append((Path(f).parent.name, s.get("id") or s.get("sent_id"), t))
    print("sentences", total, "bad nodes", sum(cnt.values()))
    print(cnt.most_common(30))
    print(rows[:10])
