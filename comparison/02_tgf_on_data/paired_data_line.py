"""Experiment 01w: rules 4.1 on the groups of the data line, with the quantities the brief quotes: the table of Section tgf-results
(release gold, without the spoken narrative, v1, v2, v2 on the documents shared with v1, SAY diagnostics) and the paired / unpaired differences.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/paired_data_line.py
Output: results/<date>/02_tgf_on_data/paired_data_line.json
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import analysis_data_line as A  # noqa: E402  (also puts the other folders on the path)
import config  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

RULES = "4.1"
NARRATIVE = "english_umr-0004.umr"      # the transcribed spoken narrative of the release (139 sentences)


def mats(per, docs):
    d = {}
    for one, doc in zip(per, docs):
        m = np.array([one[c] for c in T.CATS], dtype=float)
        d[doc] = d.get(doc, 0) + m
    return d


def tgf(m):
    return T.tgf_only({c: [float(x) for x in m[i]] for i, c in enumerate(T.CATS)}, A.CORE)


def block(per, val, docs):
    return A.score_block(per, val, docs, RULES)


def boot(d, n, rng):
    keys = list(d)
    return [tgf(sum(d[keys[i]] for i in rng.integers(0, len(keys), len(keys)))) for _ in range(n)]


def diff_paired(da, db, docs, n=config.BOOTSTRAP_DRAWS):
    rng = np.random.default_rng(config.SEED)
    keys = sorted(docs)
    out = []
    for _ in range(n):
        idx = [keys[i] for i in rng.integers(0, len(keys), len(keys))]
        out.append(tgf(sum(db[k] for k in idx)) - tgf(sum(da[k] for k in idx)))
    return [round(float(np.percentile(out, 2.5)), 3), round(float(np.percentile(out, 97.5)), 3)]


def diff_indep(da, db, n=config.BOOTSTRAP_DRAWS):
    rng = np.random.default_rng(config.SEED)
    a, b = boot(da, n, rng), boot(db, n, rng)
    d = [y - x for x, y in zip(a, b)]
    return [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]


def main():
    ts = T.TextSide()
    cache = {}
    g = {name: rows for name, rows, _ in A.groups()}
    out, data = {}, {}
    for name in ("release_gold", "amr_converted", "ours_v1", "ours_v2", "ours_v3_reviewed"):
        rows = g[name]
        docs = [r["doc_id"] for r in rows]
        per, val = A.per_counts(rows, ts, "3.0", cache)
        data[name] = (per, val, docs)
        print(name, len(rows), flush=True)
    per, val, docs = data["release_gold"]
    keep = [i for i, d in enumerate(docs) if d != NARRATIVE]
    out["release_gold"] = block(per, val, docs)
    out["release_without_narrative"] = {"sentences": len(keep), **block([per[i] for i in keep], val, [docs[i] for i in keep])}
    out["ours_v1"] = block(*data["ours_v1"])
    out["ours_v2"] = block(*data["ours_v2"])
    out["amr_converted"] = block(*data["amr_converted"])
    out["ours_v3_reviewed"] = block(*data["ours_v3_reviewed"])
    p1, v1_, d1 = data["ours_v1"]
    p2, v2_, d2 = data["ours_v2"]
    shared = sorted(set(d1) & set(d2))
    keep2 = [i for i, d in enumerate(d2) if d in set(shared)]
    out["ours_v2_on_documents_shared_with_v1"] = {"sentences": len(keep2), "documents": len(shared), **block([p2[i] for i in keep2], v2_, [d2[i] for i in keep2])}
    M = {k: mats(v[0], v[2]) for k, v in data.items()}
    out["differences"] = {
        "v2 minus v1, same documents (paired)": {"documents": len(shared), "ci": diff_paired(M["ours_v1"], M["ours_v2"], shared)},
        "v3 minus v2, same documents (paired)": {"documents": 200, "ci": diff_paired(M["ours_v2"], M["ours_v3_reviewed"], sorted(set(M["ours_v2"]) & set(M["ours_v3_reviewed"])))},
        "v2 minus release gold (independent)": {"ci": diff_indep(M["release_gold"], M["ours_v2"])},
        "v1 minus release gold (independent)": {"ci": diff_indep(M["release_gold"], M["ours_v1"])},
        "release gold minus AMR converted (independent)": {"ci": diff_indep(M["amr_converted"], M["release_gold"])},
        "v1 minus AMR converted (independent)": {"ci": diff_indep(M["amr_converted"], M["ours_v1"])},
    }
    # SAY diagnostics (beside the score), per group
    for k in ("release_gold", "ours_v1", "ours_v2"):
        per, val, docs = data[k]
        cnt = {c: [0, 0, 0, 0] for c in T.CATS}
        for one in per:
            for c in T.CATS:
                for i in range(4):
                    cnt[c][i] += one[c][i]
        T.set_rules(RULES)
        r = T.scores(cnt, val, A.CORE)
        out[k]["SAY"] = r["SAY"]
    (config.results_dir("02_tgf_on_data") / "paired_data_line.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["differences"], indent=1))


if __name__ == "__main__":
    main()
