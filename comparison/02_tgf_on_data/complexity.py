"""Experiment 02c: is the dataset comparison fair when the sentences differ in difficulty?
(1) describe the sentences of each set (words, graph nodes, graph depth, events); (2) TGF-core inside length bins;
(3) TGF-core of v2 standardised to the release's length distribution (each v2 sentence weighted by release share / v2 share of its bin).
Descriptive: no decision rule. Length bins by words: <=8, 9-15, 16-25, >25.

    venv/bin/python comparison/02_tgf_on_data/complexity.py
"""
import importlib.util
import json
import os
import re
import statistics
import sys
from pathlib import Path

import numpy as np
import penman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/01_perturbation"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

spec = importlib.util.spec_from_file_location("rg", HERE / "release_all_gold.py")
RG = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RG)
CORE = RG.CORE
BINS = [(0, 8), (9, 15), (16, 25), (26, 10**6)]
LABEL = ["<=8", "9-15", "16-25", ">25"]


def shape(graph):
    try:
        g = penman.decode(graph, model=__import__("penman.models.noop", fromlist=["x"]).model)
    except Exception:
        return None
    nodes = len(g.instances())
    kids = {}
    for s, r, t in g.edges():
        kids.setdefault(s, []).append(t)

    def depth(v, seen=()):
        return 1 + max([depth(c, seen + (v,)) for c in kids.get(v, []) if c not in seen] or [0])
    events = sum(1 for i in g.instances() if re.search(r"-\d\d$", i.target or ""))
    return nodes, depth(g.top), events


def words(r):
    return len(r["text"].split())


def bin_of(n):
    return next(i for i, (a, b) in enumerate(BINS) if a <= n <= b)


def describe(rows):
    sh = [shape(r["graph"]) for r in rows]
    sh = [s for s in sh if s]
    w = [words(r) for r in rows]
    f = lambda xs: [round(statistics.mean(xs), 1), statistics.median(xs)]
    return {"sentences": len(rows), "words mean/median": f(w), "nodes mean/median": f([s[0] for s in sh]),
            "depth mean/median": f([s[1] for s in sh]), "events mean/median": f([s[2] for s in sh]),
            "bin shares": [round(sum(1 for x in w if bin_of(x) == i) / len(w), 3) for i in range(4)]}


def main():
    T.set_rules("1.1")
    ts = T.TextSide()
    release = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()]
    release_dups = RG.gold_rows()
    v2 = sets.v2_all()
    data = {"v2": v2, "release deduplicated": release, "release with duplicates": release_dups}
    out, arrays = {}, {}
    for k, rows in data.items():
        per = []
        T.collect([(r["text"], r["graph"]) for r in rows], ts, {}, per)
        arr = stats.to_array(per)
        arrays[k] = arr
        out[k] = {"describe": describe(rows)}
        docs = [r["doc_id"] for r in rows]
        b = np.array([bin_of(words(r)) for r in rows])
        out[k]["TGF_by_bin"] = {LABEL[i]: [int((b == i).sum()), round(stats._tgf(arr[b == i].sum(axis=0), CORE), 3)] if (b == i).sum() else None for i in range(4)}
        data[k] = (rows, docs, b)
    # standardise v2 to each release's length distribution
    for ref in ("release deduplicated", "release with duplicates"):
        rb = data[ref][2]
        share_ref = np.bincount(rb, minlength=4) / len(rb)
        rows, docs, b = data["v2"]
        share_v2 = np.bincount(b, minlength=4) / len(b)
        w = (share_ref / share_v2)[b]
        arr = arrays["v2"] * w[:, None, None]
        uniq = sorted(set(docs))
        idx = {d: np.array([i for i, x in enumerate(docs) if x == d]) for d in uniq}
        D = np.stack([arr[idx[d]].sum(axis=0) for d in uniq])
        rows_r, docs_r, _ = data[ref]
        ud = sorted(set(docs_r))
        Dr = np.stack([arrays[ref][[i for i, x in enumerate(docs_r) if x == d]].sum(axis=0) for d in ud])
        rng = np.random.default_rng(config.SEED)
        diff = []
        for _ in range(config.BOOTSTRAP_DRAWS):
            diff.append(stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) - stats._tgf(Dr[rng.integers(0, len(Dr), len(Dr))].sum(axis=0), CORE))
        out[f"v2 standardised to {ref} lengths"] = {"v2_tgf": round(stats._tgf(arr.sum(axis=0), CORE), 3),
            "release_tgf": round(stats._tgf(arrays[ref].sum(axis=0), CORE), 3),
            "diff_95": [round(float(np.percentile(diff, 2.5)), 3), round(float(np.percentile(diff, 97.5)), 3)]}
    (config.results_dir("02_tgf_on_data") / "complexity.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
