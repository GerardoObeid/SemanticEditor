"""Pilot of 01u: one document, eight metric configurations, 15 kinds of damage at 1, 2 and 4 edits (README 01u).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 DOC=d0364 venv/bin/python comparison/01_perturbation/pilot_one_document.py
"""
import json, math, os, random, sys, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; os.chdir(ROOT)
for p in ("comparison/00_common","comparison/02_tgf_on_data","comparison/01_perturbation",""):
    sys.path.insert(0, str(ROOT/p))
import faiss  # noqa  (before torch)
import config, inject_k as K, num30_compare as C, operators as O, run as R, scorer
from evaluation.tgf import metric as T
T.set_rules("1.1")
DOC = os.environ.get("DOC", "d0364")
CATS = ("NAME","NUM","NEG","EVT")
pool = [r for r in C.load_jsonl("dataset/data/v3/reviewed/sentences.jsonl") if r.get("text") and r.get("graph")]
rows = [r for r in pool if r["doc_id"] == DOC]
evpool = sorted({c for r in pool if r["doc_id"] != DOC for c in R._events(r["graph"])})
for j, r in enumerate(rows): r['sent_id'] = r.get('sent_id') or r.get('uid') or r.get('id') or f's{j}'
gold = [r["graph"] for r in rows]
tokens = sum(1 for r in rows for w in r["text"].split() if re.search(r"\w", w))
ts = T.TextSide(); cache = {}
base = R.per_sentence_counts(rows, gold, ts, cache)

# ---------- metric configurations: all computed from the summed counts [t, r, g, s]
def F_of(c, cnt, rate=False):
    t, r, g, s = cnt[c]
    Rr = r / t if t else 1.0
    S = s / g if g else 1.0
    if rate: S = max(0.0, 1.0 - (g - s) / max(t, 1))
    return 2*Rr*S/(Rr+S+1e-9)
def geo(cnt, w, rate=False, floor=1e-6):
    return math.exp(sum(w[c]*math.log(max(F_of(c,cnt,rate), floor)) for c in CATS))
EQ = {c: .25 for c in CATS}
def pw(cnt, a):
    z = sum(max(cnt[c][0],1)**a for c in CATS)
    return {c: max(cnt[c][0],1)**a/z for c in CATS}
def errors(cnt):  # lost + invented anchors
    return sum((cnt[c][0]-cnt[c][1]) + (cnt[c][2]-cnt[c][3]) for c in CATS)
CONFIGS = {
  "A TGF actual (1.1)":            lambda c: geo(c, EQ),
  "B 4.0 (alucin. restan)":        lambda c: geo(c, EQ, rate=True),
  "C 4.0 + piso 0.05":             lambda c: geo(c, EQ, rate=True, floor=0.05),
  "D pesos t^0.5":                 lambda c: geo(c, pw(c,0.5)),
  "E pesos t^1 (micro)":           lambda c: geo(c, pw(c,1.0)),
  "F err/100tok  λ=0.10":          lambda c: math.exp(-0.10*errors(c)/tokens*100),
  "G err/100tok  λ=0.25":          lambda c: math.exp(-0.25*errors(c)/tokens*100),
  "H err/100tok  λ=0.50":          lambda c: math.exp(-0.50*errors(c)/tokens*100),
}
def counts_for(graphs, changed):
    items = [R.per_sentence_counts([rows[i]],[graphs[i]],ts,cache)[0] if i in changed else base[i] for i in range(len(rows))]
    return R.sum_counts(items)
b = R.sum_counts(base)
print("doc", DOC, "sentences", len(rows), "tokens", tokens, {c: b[c] for c in CATS}, "errors gold", errors(b))
start = {k: f(b) for k, f in CONFIGS.items()}
print("start", {k: round(v,3) for k,v in start.items()})

OPS = ["NAME-del","NAME-chg","INS-NAME","NUM-del","NUM-chg","INS-NUM","NEG-drop","NEG-add","EVT-del","EVT-rep","INS-EVT",
       "ROLE-swap","SENSE-chg","INS-CONCEPT","ARG-del"]
KS = (1, 2, 4)
def damage(op, k):
    order = sorted(range(len(rows)), key=lambda i: random.Random(f"0|doc|{op}|{rows[i]['sent_id']}").random())
    new, got = {}, 0
    for i in order:
        if got >= k: break
        g, a = K.multi(rows[i]["graph"], op, 1, rows[i]["sent_id"], evpool)
        if a: new[i] = g; got += a
    graphs = [new.get(i, gold[i]) for i in range(len(rows))]
    return graphs, set(new), got
res = {"doc": DOC, "tokens": tokens, "sentences": len(rows), "anchors": {c: b[c] for c in CATS}, "start": start, "smatch_start": 1.0, "ops": {}}
for op in OPS:
    res["ops"][op] = {}
    for k in KS:
        graphs, ch, got = damage(op, k)
        if not got: continue
        cnt = counts_for(graphs, ch)
        res["ops"][op][k] = {"edits": got, "smatch": round(scorer.smatch_views(graphs, gold)["plain"],4),
                              "drop": {n: round(start[n]-f(cnt),4) for n,f in CONFIGS.items()}}
# mixed "typical bad parse"
MIX = [("EVT-del",2),("EVT-rep",1),("INS-EVT",2),("NEG-drop",1),("NUM-chg",1),("NAME-chg",1)]
graphs = list(gold); ch=set(); 
for op,k in MIX:
    order = sorted(range(len(rows)), key=lambda i: random.Random(f"0|mix|{op}|{rows[i]['sent_id']}").random()); got=0
    for i in order:
        if got>=k: break
        g,a = K.multi(graphs[i], op, 1, rows[i]["sent_id"]+"m", evpool)
        if a: graphs[i]=g; ch.add(i); got+=a
cnt = counts_for(graphs, ch)
res["mix"] = {"edits": MIX, "smatch": round(scorer.smatch_views(graphs, gold)["plain"],4), "errors_added": errors(cnt)-errors(b),
              "drop": {n: round(start[n]-f(cnt),4) for n,f in CONFIGS.items()}}
(config.results_dir("01_perturbation") / ("pilot_one_document_%s.json" % DOC)).write_text(json.dumps(res, indent=1))
names = list(CONFIGS)
print("\nCAIDA por edicion (k=1 / k=2 / k=4); columnas: smatch, " + ", ".join(n.split()[0] for n in names))
for op in OPS:
    for k, v in res["ops"][op].items():
        print(f"{op:12s} k={k} e={v['edits']} sm={v['smatch']:.3f} " + " ".join(f"{v['drop'][n]:.3f}" for n in names))
print("MIX", res["mix"]["edits"], "smatch", res["mix"]["smatch"], "err+", res["mix"]["errors_added"], " ".join(f"{res['mix']['drop'][n]:.3f}" for n in names))
