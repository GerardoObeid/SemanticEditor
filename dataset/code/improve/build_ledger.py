"""One table with every finding and what happened to it, so comments are kept:
data/v1/review/findings_ledger.tsv.
Columns: set, sent_id, source (which model audited), rule, node, problem, verdict (the verifier),
verifier_comment, repair_result, reviewer_comment (YOURS: written by hand, kept when the ledger is
rebuilt), reviewer_decision (yours: ok / wrong / fix-by-hand).
Reads data/v1/audit/findings_*.jsonl and data/v1/fix/{verify,repair}_*.jsonl. Rebuild any time:  venv/bin/python -B dataset/code/improve/build_ledger.py
"""

import csv, glob, json, re
from pathlib import Path

DG = Path(__file__).resolve().parents[2]
V1 = DG / "data/v1"
OUT = V1 / "review"
OUT.mkdir(parents=True, exist_ok=True)
f_out = OUT / "findings_ledger.tsv"
COLS = [
    "set",
    "sent_id",
    "source",
    "rule",
    "node",
    "problem",
    "verdict",
    "verifier_comment",
    "repair_result",
    "reviewer_comment",
    "reviewer_decision",
]
old = {}
if f_out.exists():
    for r in csv.DictReader(open(f_out), delimiter="\t"):
        old[(r["set"], r["sent_id"], r["source"], r["rule"], r["node"], r["problem"][:60])] = (
            r["reviewer_comment"],
            r["reviewer_decision"],
        )
rows = []
for f in sorted(glob.glob(str(V1 / "audit/findings_*.jsonl"))):
    name = Path(f).stem.replace("findings_", "")
    st = name.split("_")[0]
    src = "_".join(name.split("_")[1:]) or "glm"
    ver = {}
    rep = {}
    for g, d in ((V1 / f"fix/verify_{name}.jsonl", ver), (V1 / f"fix/repair_{name}.jsonl", rep)):
        if g.exists():
            for l in open(g):
                x = json.loads(l)
                d[x["sent_id"]] = x
    for l in open(f):
        r = json.loads(l)
        for i, x in enumerate(r["findings"] or []):
            sid = x["sent_id"]
            v = next((y for y in (ver.get(sid) or {}).get("verdicts", []) if y.get("i") == i), None)
            rr = rep.get(sid)
            key = (
                st,
                sid,
                src,
                x.get("rule", ""),
                str(x.get("node", "")),
                str(x.get("problem", ""))[:60],
            )
            c = old.get(key, ("", ""))
            rows.append(
                [
                    st,
                    sid,
                    src,
                    x.get("rule", ""),
                    x.get("node", ""),
                    x.get("problem", ""),
                    ("confirmed" if v and v.get("confirmed") else v.get("verdict") if v else ""),
                    (v or {}).get("detail", ""),
                    rr["result"] if rr and v and v.get("confirmed") else "",
                    c[0],
                    c[1],
                ]
            )
with open(f_out, "w", newline="") as fh:
    w = csv.writer(fh, delimiter="\t")
    w.writerow(COLS)
    w.writerows(rows)
print(len(rows), "findings in", f_out)
