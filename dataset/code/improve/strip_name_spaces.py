"""Free fix: strip spaces inside quoted :opN values ( :op1 " Jane" -> :op1 "Jane" ). The parser
copied them from tokenised text.
Only the versioned copies data/v1/{new20,new40}/ are changed (a .bak_strip backup of each file is
kept; frozen_40_v0 is never opened for writing).
    venv/bin/python -B dataset/code/improve/strip_name_spaces.py [--apply]"""

import re, sys, json, shutil
from pathlib import Path

DG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DG / "code/gate"))
import check

APPLY = "--apply" in sys.argv
PAT = re.compile(r'(:op\d+\s+)"([^"]*)"')


def fix(g):
    return PAT.sub(lambda m: f'{m.group(1)}"{m.group(2).strip()}"', g)


for f in ("data/v1/new20/final_phase1.jsonl", "data/v1/new40/final_phase2.jsonl"):
    p = DG / f
    rows = [json.loads(l) for l in open(p)]
    n = 0
    worse = 0
    for r in rows:
        g2 = fix(r["graph"])
        if g2 != r["graph"]:
            n += 1
            if len(check.check(g2)) > len(check.check(r["graph"])):
                worse += 1
            r["graph"] = g2
            r["strip_v1"] = True
    print(f, "sentences changed:", n, "| gate got worse in:", worse)
    if APPLY and worse == 0:
        shutil.copy(p, str(p) + ".bak_strip")
        open(p, "w").write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n")
