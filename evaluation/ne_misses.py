import sys, collections

sys.argv = [sys.argv[0]]
import ne_coverage as N
from gliner import GLiNER

m = GLiNER.from_pretrained("urchade/gliner_medium-v2.1")
base = N.read("ref/en_gold.umr")
miss = collections.Counter()
hit = collections.Counter()
ex = collections.defaultdict(list)
for text, graph in base:
    ns = [N.norm(x) for x in (N.names(graph) or [])]
    for e in m.predict_entities(text, N.LABELS, threshold=N.THRESH):
        et = N.norm(e["text"])
        ok = any(
            et == n or (set(et) & set(n) and len(set(et) & set(n)) / len(set(et) | set(n)) >= 0.5)
            for n in ns
        )
        (hit if ok else miss)[e["label"]] += 1
        if not ok and len(ex[e["label"]]) < 6:
            ex[e["label"]].append((e["text"], round(e["score"], 2), [" ".join(n) for n in ns][:4]))
print("hit", dict(hit))
print("miss", dict(miss))
for k, v in ex.items():
    print(k)
    [print("  ", x) for x in v]
