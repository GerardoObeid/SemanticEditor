"""Phase 1 start graphs for the NEW documents (no model, no cost). Picks 20 of the 60 documents (5
per domain, seed 0, written once to data/new_docs/judge/phase1_docs.json and then reused),
takes the parser graph of each sentence (data/new_docs/parsed/parsed.jsonl, :modal-strength kept),
applies conform.py and the gate, and splits the sentences in tiers:
  gate = the structure contract fails; hint = gate passes but the possessive hint fires; clean = neither.
Writes data/new_docs/judge/start_phase1.jsonl (all sentences, with tier) and out/growth/prepared_new20.jsonl (gate + hint only: the input of judge_growth.py --split new20).
    HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE venv/bin/python dataset/code/history/new_docs_start.py
"""

import argparse, collections, json, random, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "improve"))
import frame_hints  # first: faiss before torch
import build_ours_gold as B, conform as K, judge as J

ap = argparse.ArgumentParser()
ap.add_argument("--phase", type=int, default=1)
ap.add_argument(
    "--top",
    type=int,
    default=0,
    help="phase 2: judge only the N flagged sentences with most gate problems (budget)",
)
A = ap.parse_args()
ND = DG / "data/new_docs"
OUT = ND / "judge"
OUT.mkdir(exist_ok=True)
sel_path = OUT / "phase1_docs.json"
if sel_path.exists():
    sel = json.load(open(sel_path))
else:
    docs = json.load(open(ND / "docs.json"))
    rng = random.Random(0)
    sel = {}
    for dom in sorted({d["domain"] for d in docs}):
        ids = sorted(d["doc_id"] for d in docs if d["domain"] == dom)
        sel[dom] = sorted(rng.sample(ids, 5))
    json.dump(sel, open(sel_path, "w"), indent=1)
keep = {i for v in sel.values() for i in v}
if A.phase == 2:
    keep = {d["doc_id"] for d in json.load(open(ND / "docs.json"))} - keep
TAG = "phase1" if A.phase == 1 else "phase2"
SPLIT = "new20" if A.phase == 1 else "new40"
rows = [json.loads(l) for l in open(ND / "parsed/parsed.jsonl")]
rows = [r for r in rows if r["doc_id"] in keep]
MAN = json.load(open(OUT / "manual_start.json")) if (OUT / "manual_start.json").exists() else {}
tiers = collections.Counter()
out = []
prep = []
for r in rows:
    m = re.search(r"s(\d+)$", r["uid"])
    n = int(m.group(1)) if m else 1
    g = K.conform(r["graph"], r["text"], n)[0]
    if r["uid"] in MAN:
        g = K.S.C.canonicalise(MAN[r["uid"]], n)[
            0
        ]  # hand-annotated start graph (runaway parser output)
    gate = B.gate(g, r["text"])
    hint = J.possessive_hints(r["text"], g)
    tier = "gate" if gate else ("hint" if hint else "clean")
    tiers[tier] += 1
    rec = {
        "sent_id": r["uid"],
        "doc_id": r["doc_id"],
        "text": r["text"],
        "graph": g,
        "parser_graph": r["graph"],
        "tier": tier,
        "gate": gate,
        "words": len(r["text"].split()),
        "events": g.count(":aspect"),
    }
    out.append(rec)
    if tier != "clean" and rec["words"] <= 60:
        prep.append({k: rec[k] for k in ("sent_id", "doc_id", "text", "graph")})
prio = {x["sent_id"]: len(x["gate"]) * 100 + x["words"] for x in out}
if A.top:
    prep = sorted(prep, key=lambda x: -prio[x["sent_id"]])[: A.top]
with open(OUT / f"start_{TAG}.jsonl", "w") as f:
    for x in out:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")
G = HERE.parents[1] / "data/work/growth"
G.mkdir(parents=True, exist_ok=True)
with open(G / f"prepared_{SPLIT}.jsonl", "w") as f:
    for x in prep:
        f.write(json.dumps(x, ensure_ascii=False) + "\n")
print(
    f"{len(keep)} documents, {len(rows)} sentences: {dict(tiers)}; to judge (gate+hint): {len(prep)}"
)
print(
    "words in the to-judge set:",
    sum(len(x["text"].split()) for x in prep),
    "| gate kinds:",
    collections.Counter(p.split(":")[0] for x in out for p in x["gate"]).most_common(6),
)
