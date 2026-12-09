"""After the wh rule: a `person`/`thing` node with no children (bare_placeholder in the gate) that
the wh rule created is removed with its edge
(guideline A-NOUNK b: the sentence does not express the value). Only nodes named in
data/umr_unknown_done.tsv / the worksheet with assignment person|thing.
    venv/bin/python -B dataset/code/improve/drop_bare_placeholders.py [--apply]"""

import csv, json, sys, shutil
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DG = HERE.parents[1]
import build_ours_gold as B, conform as K

S = K.S
APPLY = "--apply" in sys.argv
rows = [
    r
    for r in csv.DictReader(open(DG / "data/umr_unknown_worksheet.tsv"), delimiter="\t")
    if r["assignment"] in ("person", "thing")
]
by = {}
for r in rows:
    by.setdefault((r["dataset"], r["sent_id"]), []).append(r["node"])
files = [
    ("new20", DG / "data/v1/new20/final_phase1.jsonl", "sent_id"),
    ("new40", DG / "data/v1/new40/final_phase2.jsonl", "sent_id"),
] + [("gold40", DG / f"data/v1/old40/{f}.jsonl", "uid") for f in ("train", "dev", "ours_test")]
tot = 0
for ds, p, key in files:
    recs = [json.loads(l) for l in open(p)]
    n = 0
    for x in recs:
        k = (ds, x[key])
        if k not in by:
            continue
        g = penman.decode(x["graph"])
        tr = list(g.triples)
        insts = {
            t[0]: t[2] for t in tr if t[1] == ":instance"
        }  # variables are renamed by canonicalise: find the nodes by shape, not by name
        for v, c in insts.items():
            if c in ("person", "thing") and not [
                t for t in tr if t[0] == v and t[1] != ":instance"
            ]:
                tr = [t for t in tr if t[0] != v and t[2] != v]
        try:
            g2 = S.C.canonicalise(penman.encode(penman.Graph(tr, top=g.top)), S.C.sent_no(x[key]))[
                0
            ]
        except Exception as e:
            print("SKIPPED", x[key], str(e)[:60])
            continue
        if g2 != x["graph"]:
            x["graph"] = g2
            x["gate"] = B.gate(g2, x["text"])
            n += 1
    tot += n
    if n and APPLY:
        open(p, "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs))
    print(ds, p.name, n, "sentences changed")
print(tot, "total", "(applied)" if APPLY else "(dry run)")
