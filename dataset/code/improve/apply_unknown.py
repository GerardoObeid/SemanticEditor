"""Apply the filled `assignment` column of data/umr_unknown_worksheet.tsv. DROP removes the
edge/attribute (and the node); a concept name turns the node into that concept (an event concept
like eat-01 gets no aspect here:
the gate will say aspect_missing and it is assigned next). Rows with an empty assignment are left
alone. new20/new40 -> final_phase1/2.jsonl is rewritten (a backup .bak_unknown is kept);
gold40 is NEVER written in place: patched graphs go to data/umr_unknown_gold40_patched.jsonl for you
to review and copy.
    venv/bin/python dataset/code/improve/apply_unknown.py [--dry]
With --v1 it reads and writes the versioned copies data/v1/{new20,new40,old40}/ (they already hold the audit fixes; a .bak_unknown backup of each file is kept) and never touches the originals or data/frozen_40_v0/.
"""

import csv, json, sys, shutil
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DG = HERE.parents[1]
ROOT = DG.parent
import frame_hints, build_ours_gold as B, conform as K

S = K.S
rows = list(csv.DictReader(open(DG / "data/umr_unknown_worksheet.tsv"), delimiter="\t"))
todo = [r for r in rows if r["assignment"].strip()]


def patch(graph, items, sid):
    g = penman.decode(graph)
    tr = list(g.triples)
    for it in items:
        v, a = it["node"], it["assignment"].strip()
        if a in ("DROP", "KEEPMODE"):
            tr = [x for x in tr if x[2] != v and x[0] != v]
        else:
            tr = [(s, r, a) if (s == v and r == ":instance") else (s, r, t) for s, r, t in tr]
    return S.C.canonicalise(penman.encode(penman.Graph(tr, top=g.top)), S.C.sent_no(sid))[0]


by = {}
for r in todo:
    by.setdefault((r["dataset"], r["sent_id"]), []).append(r)
print(len(todo), "assigned of", len(rows), "in", len(by), "sentences")
if "--dry" in sys.argv or not todo:
    sys.exit()
gold = []
V1 = "--v1" in sys.argv
V1D = DG / "data/v1"
for ds, f in (("new20", "final_phase1.jsonl"), ("new40", "final_phase2.jsonl")):
    p = (V1D / ds / f) if V1 else (DG / "data/new_docs/judge" / f)
    recs = [json.loads(l) for l in open(p)]
    n = 0
    for x in recs:
        if (ds, x["sent_id"]) in by:
            try:
                x["graph"] = patch(x["graph"], by[(ds, x["sent_id"])], x["sent_id"])
                x["gate"] = B.gate(x["graph"], x["text"])
                x["status"] = "gate_fail" if x["gate"] else "unknown_assigned"
                x["manual"] = (x.get("manual") or "") + " umr-unknown assigned by hand"
                n += 1
            except Exception as e:
                print("FAILED", x["sent_id"], e)
    shutil.copy(p, str(p) + ".bak_unknown")
    open(p, "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs))
    print(ds, n, "sentences patched")
if V1:
    for f in ("train", "dev", "ours_test"):
        p = V1D / "old40" / f"{f}.jsonl"
        recs = [json.loads(l) for l in open(p)]
        n = 0
        for x in recs:
            if ("gold40", x["uid"]) in by:
                try:
                    x["graph"] = patch(x["graph"], by[("gold40", x["uid"])], x["uid"])
                    x["gate"] = B.gate(x["graph"], x["text"])
                    n += 1
                except Exception as e:
                    print("FAILED", x["uid"], e)
        shutil.copy(p, str(p) + ".bak_unknown")
        open(p, "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in recs))
        print("old40", f, n, "sentences patched")
    sys.exit()
out = DG / "data/umr_unknown_gold40_patched.jsonl"
with open(out, "w") as o:
    for f in ("train", "dev", "ours_test"):
        for l in open(ROOT / f"results/ours_40docs_modal_data/{f}.jsonl"):
            x = json.loads(l)
            if ("gold40", x["uid"]) in by:
                g = patch(x["graph"], by[("gold40", x["uid"])], x["uid"])
                o.write(
                    json.dumps(
                        {"uid": x["uid"], "graph": g, "gate": B.gate(g, x["text"])},
                        ensure_ascii=False,
                    )
                    + "\n"
                )
print("gold40 patched copies ->", out)
