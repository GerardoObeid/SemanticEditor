"""Experiment 01v: the whole data line scored with the SAME metric under rules 1.1 / 3.0 / 4.0 / 4.1 (README 01v).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/analysis_data_line.py

Groups, in order: the comparisons we already had (AMR converted, release gold, ours v1), then ours v2 (200 docs), ours v3 reviewed (200 docs),
the expansion (719 documents of UNREVISED parser output) and v3 + expansion pooled.
Per-sentence anchor counts are computed once per NUM-rule family (1.1 | 3.0) and re-scored under the rules that differ only in the scoring
(3.0, 4.0, 4.1: precision rate and floor). 1.1 is computed only for the groups that have a published 1.1 value (not for the expansion).
Output: results/<date>/02_tgf_on_data/analysis_data_line.json
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/01_perturbation"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import evolution as E  # noqa: E402
import num30_compare as C  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = E.CORE
CATS = ("NAME", "NUM", "NEG", "EVT")
OUT = config.results_dir("02_tgf_on_data") / "analysis_data_line.json"


def did(r):
    return r.get("doc_id") or (r.get("sent_id") or r.get("uid") or "").split("-")[0]


def groups():
    amr = E.amr_converted()
    rel = [{**r, "doc_id": r["file"], "id": r["file"]} for r in sets.release_gold_all()]
    v1 = [{**r, "doc_id": did(r)} for r in sets.v1_all()]
    v2 = [{**r, "doc_id": did(r)} for r in sets.v2_all() if r.get("text") and r.get("graph")]
    v3 = [{**r, "doc_id": did(r)} for r in C.load_jsonl("dataset/data/v3/reviewed/sentences.jsonl") if r.get("text") and r.get("graph")]
    ex = [{**r, "doc_id": did(r)} for r in C.load_jsonl("dataset/data/v3/expansion/model_output/sentences.jsonl", drop_excluded=True) if r.get("text") and r.get("graph")]
    return [("amr_converted", amr, True), ("release_gold", rel, True), ("ours_v1", v1, True), ("ours_v2", v2, True), ("ours_v3_reviewed", v3, True),
            ("expansion_unrevised_parser_output", ex, False), ("v3_plus_expansion", v3 + ex, False)]


def per_counts(rows, ts, rules, cache):
    T.set_rules(rules)
    per = []
    cnt, val = T.collect([(r["text"], r["graph"]) for r in rows], ts, cache, per)
    return per, val


def score_block(per, val, docs, rules):
    T.set_rules(rules)
    cnt = {c: [0, 0, 0, 0] for c in T.CATS}
    for one in per:
        for c in T.CATS:
            for i in range(4):
                cnt[c][i] += one[c][i]
    res = T.scores(cnt, val, CORE)
    D = stats.by_document(per, docs)
    rng = np.random.default_rng(config.SEED)
    b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    return {"TGF_C": res["TGF"], "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)],
            "cats": {c: {k: res[c][k] for k in ("text", "graph", "R", "S", "F")} for c in CATS},
            "validity": res["validity"], "completeness": res["completeness"]}


def main():
    ts = T.TextSide()
    out = {}
    cache11, cache30 = {}, {}
    # the pooled group reuses the per-sentence counts of its parts (v3 + expansion are the last two entries)
    kept = {}
    for name, rows, has11 in groups():
        docs = [r["doc_id"] for r in rows]
        res = {"sentences": len(rows), "documents": len(set(docs))}
        if name == "v3_plus_expansion":
            per30 = kept["ours_v3_reviewed"][0] + kept["expansion_unrevised_parser_output"][0]
            val30 = [x + y for x, y in zip(kept["ours_v3_reviewed"][1], kept["expansion_unrevised_parser_output"][1])]
        else:
            per30, val30 = per_counts(rows, ts, "3.0", cache30)
            kept[name] = (per30, val30)
        if has11:
            per11, val11 = per_counts(rows, ts, "1.1", cache11)
            res["1.1"] = score_block(per11, val11, docs, "1.1")
        for rl in ("3.0", "4.0", "4.1"):
            res[rl] = score_block(per30, val30, docs, rl)
        out[name] = res
        print(name, res["sentences"], res["documents"], {k: v["TGF_C"] for k, v in res.items() if isinstance(v, dict)}, flush=True)
        OUT.write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
