"""Experiment 01z: paired difference of per-sentence Smatch between Model_Our_UMR and Model_UMR on each test (same sentences, document bootstrap, seed of config).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/smatch_paired.py
Output: results/<date>/02_tgf_on_data/smatch_paired.json
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "."):
    sys.path.insert(0, str(ROOT / p))
import config, scorer  # noqa: E402

M = "models/sentence_parser/"
TESTS = {"T-ours": (M + "2026-12-14_our_v3_2712/predictions_on_T-ours.jsonl", M + "2026-12-14_release_clean/predictions_on_T-ours-v3.jsonl"),
         "T-release": (M + "2026-12-14_our_v3_2712/predictions_on_T-release.jsonl", M + "2026-12-14_release_clean/predictions_on_T-release.jsonl")}


# same exclusion as matrix_v3test.py (full 61-sentence values in smatch_paired_full61.json)
EXCLUDE = {"english_umr-0193:116:wb.eng_0002.117"}


def load(path):
    return {r["uid"]: r for r in map(json.loads, open(ROOT / path)) if r["uid"] not in EXCLUDE}


out = {}
for name, (pa, pb) in TESTS.items():
    A, B = load(pa), load(pb)
    uids = sorted(A)
    docs = [u.split(":")[0] if name == "T-release" else u.split("-")[0] for u in uids]
    gold = [A[u]["gold"] for u in uids]
    sa = np.array([scorer.smatch_views([A[u].get("constrained") or ""], [g], release=True)["plain"] for u, g in zip(uids, gold)])
    sb = np.array([scorer.smatch_views([B[u].get("constrained") or ""], [g], release=True)["plain"] for u, g in zip(uids, gold)])
    ud = sorted(set(docs))
    ix = [[i for i, d in enumerate(docs) if d == u] for u in ud]
    rng = np.random.default_rng(config.SEED)
    d = [float(np.mean(np.concatenate([sa[ix[k]] - sb[ix[k]] for k in rng.integers(0, len(ud), len(ud))]))) for _ in range(config.BOOTSTRAP_DRAWS)]
    out[name] = {"sentences": len(uids), "documents": len(ud), "mean_Our": round(float(sa.mean()), 4), "mean_UMR": round(float(sb.mean()), 4),
                 "mean_difference": round(float((sa - sb).mean()), 4), "ci": [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)],
                 "sentences_Our_better": int((sa > sb).sum()), "sentences_UMR_better": int((sb > sa).sum())}
    print(name, out[name], flush=True)
(config.results_dir("02_tgf_on_data") / "smatch_paired.json").write_text(json.dumps(out, indent=1))
