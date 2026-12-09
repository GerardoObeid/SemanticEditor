"""Deterministic fix of the `:polarity (u / umr-unknown)` nodes (rule A-NOUNK c): a yes/no question
is `:mode interrogative` alone, with no :polarity.
Removes the :polarity edge and its node, and writes `:mode interrogative` on the question event (the
worksheet's `parent`) if it has none.
Only the versioned copies data/v1/ are written (a .bak_polar backup of each file); frozen_40_v0 is
never opened for writing. The fixed rows move from
data/umr_unknown_worksheet.tsv to data/umr_unknown_done.tsv.     venv/bin/python -B dataset/code/improve/fix_polar_unknown.py [--apply]
"""

import csv, json, sys, shutil, collections
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DG = HERE.parents[1]
import build_ours_gold as B, conform as K

S = K.S
APPLY = "--apply" in sys.argv
W = DG / "data/umr_unknown_worksheet.tsv"
rows = list(csv.DictReader(open(W), delimiter="\t"))
pol = [r for r in rows if r["role"] == ":polarity"]
by = collections.defaultdict(list)
for r in pol:
    by[(r["dataset"], r["sent_id"])].append(r)


def patch(graph, items, sid):
    g = penman.decode(graph)
    tr = list(g.triples)
    for it in items:
        v, par = it["node"], it["parent"].split("=")[0]
        tr = [x for x in tr if x[2] != v and x[0] != v]
        if not any(s == par and r == ":mode" for s, r, t in tr):
            tr.append((par, ":mode", "interrogative"))
    return S.C.canonicalise(penman.encode(penman.Graph(tr, top=g.top)), S.C.sent_no(sid))[0]


files = [
    ("new20", DG / "data/v1/new20/final_phase1.jsonl", "sent_id"),
    ("new40", DG / "data/v1/new40/final_phase2.jsonl", "sent_id"),
] + [("gold40", DG / f"data/v1/old40/{f}.jsonl", "uid") for f in ("train", "dev", "ours_test")]
done = 0
fixed = set()
for ds, p, key in files:
    recs = [json.loads(l) for l in open(p)]
    n = 0
    for x in recs:
        k = (ds, x[key])
        if k in by:
            try:
                g2 = patch(x["graph"], by[k], x[key])
            except Exception as e:
                print("FAILED", x[key], e)
                continue
            gate = B.gate(g2, x["text"])
            print(x[key], "gate:", gate if gate else "ok")
            x["graph"] = g2
            x["gate"] = gate
            n += 1
            fixed.add(k)
    if n and APPLY:
        shutil.copy(p, str(p) + ".bak_polar")
        open(p, "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs))
    done += n
print(
    done,
    "sentences changed;",
    len(fixed),
    "of",
    len(by),
    "found",
    "(applied)" if APPLY else "(dry run)",
)
if APPLY and fixed:
    keep = [
        r for r in rows if not (r["role"] == ":polarity" and (r["dataset"], r["sent_id"]) in fixed)
    ]
    gone = [r for r in rows if r not in keep]
    shutil.copy(W, str(W) + ".bak_polar")
    for path, rs in ((W, keep), (DG / "data/umr_unknown_done.tsv", gone)):
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
            w.writeheader()
            w.writerows(rs)
    print(
        "worksheet:",
        len(rows),
        "->",
        len(keep),
        "rows; moved",
        len(gone),
        "to umr_unknown_done.tsv",
    )
