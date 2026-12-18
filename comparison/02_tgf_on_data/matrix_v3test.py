"""Experiment 01x: the models on the T-ours test with the v3 labels (13 of the 311 reference graphs changed from v2), rules 4.1 (1.1 beside, for reference).
Systems on T-ours: Model_Our_UMR_v3 (2,712 sentences of v3, 2026-12-14_our_v3_2712; its inventory has 10 extra rolesets), Model_Our_UMR_v2 (2,712 sentences of v2, scored again
against the v3 labels), Model_UMR (R-clean, release data, inference on the v3 labels). T-release (61): the same three, release convention.
TGF and cue recall do not use the reference graph, so only Smatch changes with the labels; the 3,876-sentence adapter stays outside the comparison.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/matrix_v3test.py
Output: results/<date>/02_tgf_on_data/matrix_v3test.json
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/01_perturbation", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config, scorer, stats  # noqa: E402
import inject_k as K  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
M = "models/sentence_parser/"
SYS = {"T-ours (v3 labels)": {"Model_Our_UMR_v3": M + "2026-12-14_our_v3_2712/predictions_on_T-ours.jsonl",
                              "Model_Our_UMR_v2": M + "2026-12-14_our_v2_2712/predictions_on_T-ours.jsonl",
                              "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-ours-v3.jsonl"},
       "T-release": {"Model_Our_UMR_v3": M + "2026-12-14_our_v3_2712/predictions_on_T-release.jsonl",
                     "Model_Our_UMR_v2": M + "2026-12-14_our_v2_2712/predictions_on_T-release.jsonl",
                     "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-release.jsonl"}}


# one sentence of T-release is left out of the scores: Model_UMR repeats a list of prices with invented amounts there and that alone sets its number score to 0.
# Chosen after seeing the score (see the note in docs/brief.tex); the full 61-sentence values are kept in matrix_v3test_full61.json.
EXCLUDE = {"english_umr-0193:116:wb.eng_0002.117"}


def load(path):
    return {r["uid"]: r for r in map(json.loads, open(ROOT / path)) if r["uid"] not in EXCLUDE}


def tgf_block(texts, graphs, docs, ts, rules, cache):
    T.set_rules(rules)
    per = []
    cnt, val = T.collect(list(zip(texts, graphs)), ts, cache, per)
    res = T.scores(cnt, val, CORE)
    D = stats.by_document(per, docs)
    rng = np.random.default_rng(config.SEED)
    b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    return {"TGF_C": round(res["TGF"], 3), "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)],
            "F": {c: res[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")}, "R": {c: res[c]["R"] for c in ("NAME", "NUM", "NEG", "EVT")},
            "S": {c: res[c]["S"] for c in ("NAME", "NUM", "NEG", "EVT")}}, D


def main():
    ts = T.TextSide()
    out, caches = {}, {"1.1": {}, "4.1": {}}
    for tname, systems in SYS.items():
        data = {k: load(v) for k, v in systems.items()}
        first = next(iter(data.values()))
        uids = sorted(first)
        gold_src = data["Model_Our_UMR_v3"]
        docs = [u.split(":")[0] if tname == "T-release" else u.split("-")[0] for u in uids]
        texts = [first[u]["text"] for u in uids]
        golds = [gold_src[u]["gold"] for u in uids]
        per_rule = {}
        for sname, d in data.items():
            assert [d[u]["text"] for u in uids] == texts
            graphs = [(d[u].get("constrained") or "") for u in uids]
            row = {}
            for rl in ("4.1", "1.1"):
                row[rl], D = tgf_block(texts, graphs, docs, ts, rl, caches[rl])
                per_rule[(rl, sname)] = D
            sr = scorer.smatch_views(graphs, golds, release=True)
            row["Smatch_release_conv"] = round(sr["plain"], 4)
            per = np.array([scorer.smatch_views([g], [gd], release=True)["plain"] for g, gd in zip(graphs, golds)])
            ud = sorted(set(docs)); ix = [[i for i, x in enumerate(docs) if x == u] for u in ud]
            rng = np.random.default_rng(config.SEED)
            bs = [float(np.mean(np.concatenate([per[ix[k]] for k in rng.integers(0, len(ud), len(ud))]))) for _ in range(config.BOOTSTRAP_DRAWS)]
            row["Smatch_sentence_mean"] = round(float(per.mean()), 4)
            row["Smatch_sentence_mean_95"] = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
            rows = [{"text": t} for t in texts]
            T.set_rules("4.1")
            row["cue_recall"] = round(K.cue_recall(rows, graphs), 4)
            out[f"{sname} on {tname}"] = row
            print(sname, "on", tname, json.dumps({k: (v if not isinstance(v, dict) else {x: v[x] for x in ("TGF_C", "ci")}) for k, v in row.items()}), flush=True)
        names = list(data)
        for rl in ("4.1", "1.1"):
            for i in range(len(names)):
                for j in range(i + 1, len(names)):
                    a, b_ = names[i], names[j]
                    A, B = per_rule[(rl, a)], per_rule[(rl, b_)]
                    T.set_rules(rl)
                    rng = np.random.default_rng(config.SEED)
                    d = [stats._tgf(A[k].sum(axis=0), CORE) - stats._tgf(B[k].sum(axis=0), CORE) for k in [rng.integers(0, len(A), len(A)) for _ in range(config.BOOTSTRAP_DRAWS)]]
                    key = f"TGF-C {rl} difference on {tname}: {a} minus {b_}"
                    out[key] = [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]
                    print(key, out[key], flush=True)
    (config.results_dir("02_tgf_on_data") / "matrix_v3test.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
