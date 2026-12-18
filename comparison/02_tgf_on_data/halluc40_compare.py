"""Experiment 01t: rules 4.0 (hallucinations counted against the text anchors) against rules 3.0 on the gold sets and on the model outputs.
Rule and predictions: comparison/01_perturbation/README.md, 01t.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 NUM30_SNAPSHOT=<dir> venv/bin/python comparison/02_tgf_on_data/halluc40_compare.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/01_perturbation", "comparison/02_tgf_on_data", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import num30_compare as C  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
M = "models/sentence_parser/"
SYS = {"T-ours": {"v2 adapter (3,876)": M + "2026-12-11_v2/predictions.jsonl", "Model_Our_UMR": M + "2026-12-14_our_v2_2712/predictions_on_T-ours.jsonl",
                  "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-ours.jsonl"},
       "T-release": {"v2 adapter (3,876)": M + "2026-12-11_v2/predictions_on_T-release.jsonl", "Model_Our_UMR": M + "2026-12-14_our_v2_2712/predictions_on_T-release.jsonl",
                     "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-release.jsonl"}}


def score(pairs, docs, ts, cache, rules):
    T.set_rules(rules)
    per = []
    cnt, val = T.collect(pairs, ts, cache, per)
    res = T.scores(cnt, val, CORE)
    D = stats.by_document(per, docs)
    rng = np.random.default_rng(config.SEED)
    b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    return {"TGF_C": res["TGF"], "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)],
            "F": {c: res[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")}}, D


def main():
    ts = T.TextSide()
    out = {}
    rel = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()]
    seen, dedup = set(), []
    for r in rel:
        if r["text"] not in seen:
            seen.add(r["text"]); dedup.append(r)
    gold = {"v3": C.load_jsonl("dataset/data/v3/sentences.jsonl"), "expansion": C.load_jsonl("dataset/data/expansion/model_output/sentences.jsonl", drop_excluded=True),
            "release_gold_dedup": dedup}
    for name, rows in gold.items():
        rows = [r for r in rows if r.get("text") and r.get("graph")]
        cache = {}
        pairs = [(r["text"], r["graph"]) for r in rows]
        docs = [r["doc_id"] for r in rows]
        out[name] = {rl: score(pairs, docs, ts, cache, rl)[0] for rl in ("3.0", "4.0")}
        print(name, json.dumps(out[name]), flush=True)
    for test, systems in SYS.items():
        data = {k: {r["uid"]: r for r in map(json.loads, open(ROOT / v))} for k, v in systems.items()}
        first = next(iter(data.values()))
        uids = sorted(first)
        docs = [u.split(":")[0] if test == "T-release" else u.split("-")[0] for u in uids]
        texts = [first[u]["text"] for u in uids]
        sets_ = {"gold": [first[u]["gold"] for u in uids]}
        for k, d in data.items():
            sets_[k] = [(d[u].get("constrained") or "") for u in uids]
        cache = {}
        per_rule = {}
        for rl in ("3.0", "4.0"):
            for k, graphs in sets_.items():
                r, D = score(list(zip(texts, graphs)), docs, ts, cache, rl)
                out.setdefault(test, {}).setdefault(k, {})[rl] = r
                per_rule[(rl, k)] = D
            a, b = per_rule[(rl, "Model_Our_UMR")], per_rule[(rl, "Model_UMR")]
            rng = np.random.default_rng(config.SEED)
            idx = [rng.integers(0, len(a), len(a)) for _ in range(config.BOOTSTRAP_DRAWS)]
            d = [stats._tgf(a[i].sum(axis=0), CORE) - stats._tgf(b[i].sum(axis=0), CORE) for i in idx]
            out[test].setdefault("paired Model_Our_UMR minus Model_UMR", {})[rl] = [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]
        for k in out[test]:
            print(test, k, json.dumps(out[test][k]), flush=True)
    (config.results_dir("02_tgf_on_data") / "halluc40_compare.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
