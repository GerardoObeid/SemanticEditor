"""Duplicate analysis of the raw UMR English release: which documents / sentences / annotations are
repeated, and how.
Run from umr_data/:  ../venv/bin/python duplicates_analysis.py   -> duplicates_report.json"""

import collections, json, re, sys
from pathlib import Path
import prepare_data as P

docs = {}
for f in sorted(P.DATA_DIR.glob("*.umr")):
    bl = []
    for i, lines in enumerate(P.read_blocks(f)):
        b = P.parse_block(lines)
        b["doc_id"], b["block_idx"] = f.stem, i
        if P.usable(b):
            bl.append(b)
    docs[f.stem] = bl

tier_of = lambda d: "gold" if any(b["tier"] == "gold" for b in docs[d]) else "partial"
texts = {d: [P.norm_text(b["text"]) for b in bl] for d, bl in docs.items()}
index = collections.defaultdict(set)
for d, ts in texts.items():
    for t in set(ts):
        index[t].add(d)

pairs = collections.Counter()
for t, ds in index.items():
    ds = sorted(ds)
    for i, a in enumerate(ds):
        for b in ds[i + 1 :]:
            pairs[(a, b)] += 1
rows = []
for (a, b), n in pairs.items():
    ua, ub = len(set(texts[a])), len(set(texts[b]))
    frac = n / min(ua, ub)
    if frac >= 0.5 and n >= 2:
        kind = "-".join(sorted([tier_of(a), tier_of(b)]))
        rows.append(
            {
                "a": a,
                "b": b,
                "shared": n,
                "frac_of_smaller": round(frac, 2),
                "kind": kind,
                "sizes": [ua, ub],
            }
        )
kinds = collections.Counter(r["kind"] for r in rows)
# connected clusters of near-duplicate documents
parent = {d: d for d in docs}


def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]
        x = parent[x]
    return x


for r in rows:
    parent[find(r["a"])] = find(r["b"])
cl = collections.defaultdict(list)
for d in docs:
    cl[find(d)].append(d)
clusters = [sorted(v) for v in cl.values() if len(v) > 1]

# sentence level
all_blocks = [b for bl in docs.values() for b in bl]
by_text = collections.defaultdict(list)
for b in all_blocks:
    by_text[P.norm_text(b["text"])].append(b)
canon = lambda g: re.sub(r"\s+", " ", re.sub(r"\b[a-z]\d*[a-z]*\d* /", "v /", g or "")).strip()
gold_multi = {t: [b for b in bs if b["tier"] == "gold"] for t, bs in by_text.items()}
gold_multi = {t: bs for t, bs in gold_multi.items() if len(bs) > 1}
disagree = sum(len({canon(b["sent_graph"]) for b in bs}) > 1 for bs in gold_multi.values())
within = sum(len(ts) - len(set(ts)) for ts in texts.values())
rep = {
    "documents": len(docs),
    "documents_with_gold": sum(tier_of(d) == "gold" for d in docs),
    "usable_blocks": len(all_blocks),
    "unique_texts": len(by_text),
    "gold_blocks": sum(b["tier"] == "gold" for b in all_blocks),
    "unique_gold_texts": len({P.norm_text(b["text"]) for b in all_blocks if b["tier"] == "gold"}),
    "texts_with_several_gold_annotations": len(gold_multi),
    "of_which_graphs_differ_structurally": disagree,
    "texts_gold_and_partial": sum(
        any(b["tier"] == "gold" for b in bs) and any(b["tier"] == "partial" for b in bs)
        for bs in by_text.values()
    ),
    "repeated_sentences_inside_documents": within,
    "document_pairs_sharing>=50%": len(rows),
    "pair_kinds": dict(kinds),
    "duplicate_clusters": len(clusters),
    "docs_in_clusters": sum(len(c) for c in clusters),
    "largest_clusters": sorted(clusters, key=len, reverse=True)[:5],
    "gold_gold_pairs": [r for r in rows if r["kind"] == "gold-gold"],
}
json.dump(rep, open("duplicates_report.json", "w"), indent=1)
print(json.dumps({k: v for k, v in rep.items() if k not in ("largest_clusters",)}, indent=1)[:3500])
print("largest clusters (sizes):", [len(c) for c in sorted(clusters, key=len, reverse=True)[:8]])
