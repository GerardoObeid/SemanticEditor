"""70/10/20 split by document of the 200 v3 documents, balanced on domain, provenance set, size,
and the anchors TGF reads (negation, names, numbers, speech). Seed 0, deterministic."""
import json, random, re, collections, sys
R = str(__import__("pathlib").Path(__file__).resolve().parents[4]) + "/"
rows = [json.loads(l) for l in open(R + "dataset/data/v3/reviewed/sentences.jsonl")]
docs = {json.loads(l)["doc_id"]: json.loads(l) for l in open(R + "dataset/data/v3/reviewed/documents.jsonl")}
raw = {}
for l in open(R + "dataset/corpus/raw.jsonl"):
    r = json.loads(l); raw[r["doc_id"]] = r
by = collections.defaultdict(list)
for r in rows: by[r["doc_id"]].append(r)
DOM = sorted({raw[d]["domain"] for d in by}); SET = sorted({docs[d]["set"] for d in by})
KEYS = (["sent"] + ["dom_" + x for x in DOM] + ["set_" + x for x in SET] + ["neg", "name", "num", "say", "tok", "long"])
def vec(d):
    v = dict.fromkeys(KEYS, 0)
    for r in by[d]:
        g, t = r["graph"], r["text"]
        v["sent"] += 1; v["dom_" + raw[d]["domain"]] += 1; v["set_" + docs[d]["set"]] += 1
        v["neg"] += ":polarity -" in g; v["name"] += "/ name" in g
        v["num"] += bool(re.search(r"\d", t)); v["say"] += bool(re.search(r"\(\w+ / (say|tell|report|state|claim|announce)-\d\d", g))
        n = len(t.split()); v["tok"] += n; v["long"] += n >= 30
    return v
V = {d: vec(d) for d in by}
TOT = {k: sum(V[d][k] for d in V) for k in KEYS}
SH = {"train": .7, "dev": .1, "test": .2}; ND = {"train": 140, "dev": 20, "test": 40}
W = {k: 1.0 for k in KEYS}; W["sent"] = 5.0; W["tok"] = 3.0
def loss(assign):
    acc = {s: dict.fromkeys(KEYS, 0) for s in SH}
    for d, s in assign.items():
        for k in KEYS: acc[s][k] += V[d][k]
    L = 0.0
    for s in SH:
        for k in KEYS:
            tgt = SH[s] * TOT[k]
            L += W[k] * ((acc[s][k] - tgt) / max(tgt, 3.0)) ** 2
    return L, acc
rng = random.Random(0)
ids = sorted(by); rng.shuffle(ids)
assign = {}
i = 0
for s in ("train", "dev", "test"):
    for d in ids[i:i + ND[s]]: assign[d] = s
    i += ND[s]
cur, _ = loss(assign)
for it in range(60000):
    a, b = rng.sample(ids, 2)
    if assign[a] == assign[b]: continue
    assign[a], assign[b] = assign[b], assign[a]
    new, _ = loss(assign)
    if new <= cur: cur = new
    else: assign[a], assign[b] = assign[b], assign[a]
L, acc = loss(assign)
print("loss", round(cur, 4))
for s in SH:
    print(s, sum(1 for d in assign if assign[d] == s), "docs", acc[s]["sent"], "sentences", {k: round(acc[s][k] / TOT[k], 3) for k in KEYS if k != "sent"})
out = {s: sorted(d for d in assign if assign[d] == s) for s in SH}
json.dump(out, open(sys.argv[1], "w"), indent=1)
