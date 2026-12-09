"""Gap audit: how many current graphs (4_finish/out/standardized.jsonl) break each machine-checkable
rule of OUR_GUIDELINES.md.
Read-only. Run: venv/bin/python dataset/guidelines/audit.py  -> prints a table and writes GAP_COUNTS.json
"""

import json, re, collections, logging
from pathlib import Path
import penman

logging.disable(logging.CRITICAL)
H = Path(__file__).resolve().parent
src = H.parents[0] / "_archive/2026-11-22_rule_stages/pipeline/4_finish/out/standardized.jsonl"
rows = [json.loads(l) for l in open(src)]
key = next(k for k in ("graph", "final", "umr") if k in rows[0])
CHK = {
    "uses have-condition-91 (use :condition)": lambda c, r, a: "have-condition-91" in c.values(),
    "role :reason (R11 -> :cause)": lambda c, r, a: ":reason" in r,
    "role :domain (R12 forbidden)": lambda c, r, a: ":domain" in r,
    "role :possessor (R11 -> :poss)": lambda c, r, a: ":possessor" in r,
    "role :destination (R11 -> :goal)": lambda c, r, a: ":destination" in r,
    "role :list-item (R11 -> :li)": lambda c, r, a: ":list-item" in r,
    "attribute :modstr": lambda c, r, a: ":modstr" in a,
    "attribute :wiki": lambda c, r, a: ":wiki" in a,
    "concept 'very' node (use :degree)": lambda c, r, a: "very" in c.values(),
    "event without :aspect": lambda c, r, a: False,
    "polarity -unknown as plain value": lambda c, r, a: False,
    "uppercase refer-person/number": lambda c, r, a: any(
        re.search(r"[A-Z]", v)
        for k, v in a.items()
        if k in (":refer-person", ":refer-number")
        for v in v
    ),
}
cnt = collections.Counter()
n = 0
for d in rows:
    try:
        g = penman.decode(d[key])
    except Exception:
        cnt["undecodable"] += 1
        continue
    n += 1
    c = {s: t for s, r, t in g.triples if r == ":instance"}
    r = {rr for _, rr, _ in g.triples}
    a = collections.defaultdict(list)
    for s, rr, t in g.triples:
        if rr != ":instance" and (t is None or not t in c):
            a[rr].append(str(t))
    for name, f in CHK.items():
        if f(c, r, a):
            cnt[name] += 1
    ev = [s for s, t in c.items() if re.search(r"-\d\d$", t) and not t.endswith(("-91", "-92"))]
    asp = {s for s, rr, _ in g.triples if rr == ":aspect"}
    if any(s not in asp for s in ev):
        cnt["event without :aspect"] += 1
res = {"graphs": n, "counts": dict(cnt.most_common())}
(H / "GAP_COUNTS.json").write_text(json.dumps(res, indent=1))
print("graphs", n)
for k, v in cnt.most_common():
    print(f"{v:6d} {100*v/n:5.1f}%  {k}")
