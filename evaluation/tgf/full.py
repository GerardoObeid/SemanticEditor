"""Text-Graph Fidelity at full scale: every deduplicated gold sentence of the English release, all of v1,
all of v2, and v2 restricted to the documents it shares with v1 (paired comparison).

    venv/bin/python -m evaluation.tgf.full     # writes evaluation/tgf/results/full.json

The release gold sentences are read with umr_data/prepare_data.py (tier gold, usable graph, duplicates
removed) and cached in evaluation/shared_task/ref/release_gold_sentences.json (git-ignored, release data).
Weights are pooled over all compared sets, as in evaluation/tgf/metric.py.
"""
import json
from pathlib import Path

from evaluation.tgf import metric as T

ROOT = Path(__file__).resolve().parents[2]


def main():
    rel = json.load(open(ROOT / "evaluation/shared_task/ref/release_gold_sentences.json"))
    v1 = [json.loads(l) for l in open(ROOT / "dataset/data/v1/clean_docs.jsonl")]
    v2 = [json.loads(l) for l in open(ROOT / "dataset/data/v2/sentences.jsonl")]
    v1docs = {r["doc_id"] for r in v1}
    sets = {
        "release gold, all": [(r["text"], r["graph"]) for r in rel],
        "release gold, without the spoken narrative (file 0004)": [(r["text"], r["graph"]) for r in rel
                                                     if r["file"] != "english_umr-0004.umr"],
        "project v1, all": [(r["text"], r["graph"]) for r in v1],
        "project v2, all": [(r["text"], r["graph"]) for r in v2],
        "project v2, documents shared with v1": [(r["text"], r["graph"]) for r in v2 if r["doc_id"] in v1docs],
    }
    ts, cache = T.TextSide(), {}
    per = {k: [] for k in sets}
    col = {}
    for k, p in sets.items():
        col[k] = T.collect(p, ts, cache, per[k])
        print("done", k, len(p), flush=True)
    W, P = T.weights_from([col[k][0] for k in ("release gold, all", "project v1, all", "project v2, all")])
    res = {"weights": {c: round(W[c], 3) for c in T.CATS}, "text_anchor_shares": P,
           "sentences": {k: len(p) for k, p in sets.items()}}
    for k, (c, v) in col.items():
        res[k] = T.scores(c, v, W)
        res[k]["TGF_95"] = T.bootstrap(per[k], W, n=1000)
    (ROOT / "evaluation/tgf/results/full.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
