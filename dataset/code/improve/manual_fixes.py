"""Hand fixes (decided by reading the sentence, 2026-11-29) for the sentences that still fail the
gate after the judge passes. Applied to final_phase1.jsonl (or final_phase2.jsonl): each fixed
record gets a `manual` field.
aspect_missing nodes: (sent_id, variable) -> (aspect, modal-strength); d0193-s010: picture-01 :ARG2
is not a PropBank role -> :ARG1 the portrayed person + :manner; d0360-s013: re-annotated whole (the
parser invented "Cricket Palace").
  venv/bin/python dataset/code/improve/manual_fixes.py data/new_docs/judge/final_phase1.jsonl
"""

import json, sys
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frame_hints, build_ours_gold as B, conform as K

S = K.S
ASP = {
    ("d0045-s008", "s8a3"): ("process", "full-affirmative"),
    ("d0118-s039", "s39c2"): ("performance", "neutral-affirmative"),
    ("d0193-s005", "s5p3"): ("process", "full-affirmative"),
    ("d0193-s009", "s9c"): ("performance", "full-affirmative"),
    ("d0193-s033", "s33p3"): ("performance", "partial-affirmative"),
    ("d0252-s002", "s2s"): ("state", "full-affirmative"),
    ("d0291-s022", "s22a"): ("process", "full-affirmative"),
    ("d0360-s013", None): None,
}
S13 = """(s13t / try-01 :ARG1 (s13c / organization :name (s13n / name :op1 "Crystal" :op2 "Palace")) :polarity - :temporal (s13d / date-entity :year 1976)
  :temporal (s13a / and :op1 (s13f / finish-01 :ARG1 s13c :ord (s13o / ordinal-entity :value 2) :extent (s13d2 / distance-quantity :quant 1500 :unit (s13m / meter)) :aspect performance :modal-strength full-affirmative)
   :op2 (s13w / win-01 :ARG0 s13c :ARG1 (s13r / race :mod (s13mi / minor) :extent (s13d3 / distance-quantity :quant 1600 :unit (s13m2 / meter)) :place (s13p / city :name (s13n2 / name :op1 "Maisons-Laffitte"))) :aspect performance :modal-strength full-affirmative))
  :aspect performance :modal-strength full-negative)"""


def fix(r):
    k = r["sent_id"]
    g = r["graph"]
    if k == "d0360-s013":
        return S.C.canonicalise(S13, S.C.sent_no(k))[0]
    pg = penman.decode(g)
    tr = list(pg.triples)
    for (sid, v), val in ASP.items():
        if sid == k and v:
            i = next(n for n, x in enumerate(tr) if x[0] == v and x[1] == ":instance")
            tr[i + 1 : i + 1] = [(v, ":aspect", val[0]), (v, ":modal-strength", val[1])]
    if k == "d0193-s010":
        tr = [x for x in tr if not (x[0] == "s10p4" and x[1] == ":ARG2")]
        i = next(n for n, x in enumerate(tr) if x[0] == "s10p4" and x[1] == ":instance")
        tr[i + 1 : i + 1] = [("s10p4", ":ARG1", "s10p5"), ("s10p4", ":manner", "s10c3")]
        tr = [x for x in tr if not (x[0] == "s10p3" and x[1] == ":topic" and x[2] == "s10p5")] + [
            ("s10p3", ":topic", "s10p5")
        ]
    return S.C.canonicalise(penman.encode(penman.Graph(tr, top=pg.top)), S.C.sent_no(k))[0]


if __name__ == "__main__":
    p = Path(sys.argv[1])
    rows = [json.loads(l) for l in open(p)]
    n = 0
    for r in rows:
        if r["status"] != "gate_fail" or r["sent_id"] not in {k for k, _ in ASP} | {"d0193-s010"}:
            continue
        try:
            g = fix(r)
        except Exception as e:
            print("FAILED", r["sent_id"], type(e).__name__, e)
            continue
        gate = B.gate(g, r["text"])
        print(r["sent_id"], "->", gate or "gate ok")
        if not gate:
            r["graph"] = g
            r["gate"] = []
            r["status"] = "manual"
            r["manual"] = "2026-11-29 by reading the sentence"
            n += 1
    with open(p, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(n, "fixed")
