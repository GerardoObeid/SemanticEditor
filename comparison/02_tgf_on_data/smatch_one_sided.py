"""Experiment 01ab (exploratory): Smatch that does not penalise a model for annotating MORE than the reference on the layers that the two conventions treat differently
(:aspect and :modal-strength; the release annotates fewer events with them, 1.2 per sentence against 3.5 in v3).
Equivalent forms are first homologated on both sides (level E of smatch_without_conventions.py).
  full      : ordinary Smatch (after the homologation).
  one-sided : the predicted :aspect / :modal-strength triples that do NOT match a reference triple leave the precision denominator;
              recall is unchanged (a reference triple that is missing still costs).
Per corpus: M = matches, T = predicted triples, G = reference triples; X = predicted layer triples, Mx = those that match
(Mx = M_full - M_without_layer, an approximation: the best alignment can move a little when the layer is removed).
  precision' = M / (T - (X - Mx)),  recall = M / G.
Not a pre-registered analysis; the choice of the two layers was made after seeing the results; one seed.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/smatch_one_sided.py
Output: results/<date>/02_tgf_on_data/smatch_one_sided.json
"""
import json, sys
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "training", ".", "comparison/02_tgf_on_data"):
    sys.path.insert(0, str(ROOT / p))
import config  # noqa: E402
from umr_training import metrics  # noqa: E402
import smatch_without_conventions as W  # noqa: E402  (only its helpers; its main code is guarded below)

LAYER = {":aspect", ":modal-strength"}


def drop_layer(graph):
    g = penman.decode(graph)
    return penman.encode(penman.Graph([t for t in g.triples if t[1] not in LAYER], top=g.top))


def layer_count(graph):
    return sum(1 for t in penman.decode(graph).triples if t[1] in LAYER)


def counts(pred, gold, i):
    return metrics._match(metrics.prepare(pred, True), metrics.prepare(gold, True), i)


import numpy as np

out = {}
for tname, systems in W.TESTS.items():
    data = {k: W.load(v) for k, v in systems.items()}
    uids = sorted(data["Model_Our_UMR"])
    docs = [u.split(":")[0] if tname == "T-release" else u.split("-")[0] for u in uids]
    per = {}   # system -> array (n, 5): M, T, G, X, Mx per sentence
    fail = {}
    for sname, d in data.items():
        rows, fail[sname] = [], 0
        for i, u in enumerate(uids):
            gold = W.strip(data["Model_Our_UMR"][u]["gold"], "E")
            pred = W.strip(d[u].get("constrained") or "", "E")
            try:
                m, t, g = counts(pred, gold, i)
                m0, _, _ = counts(drop_layer(pred), drop_layer(gold), i)
                x = layer_count(pred)
                rows.append([m, t, g, x, max(0, min(x, m - m0))])
            except Exception:
                fail[sname] += 1
                rows.append([0, 0, counts(gold, gold, i)[2] if True else 0, 0, 0])
        per[sname] = np.array(rows, dtype=float)

    def f_of(a, one):
        M, T_, G, X, Mx = a.sum(axis=0)
        P = M / (T_ - (X - Mx)) if one else M / T_
        R = M / G
        return 2 * P * R / (P + R)

    for sname, a in per.items():
        out.setdefault(tname, {})[sname] = {"full": round(f_of(a, False), 4), "one_sided": round(f_of(a, True), 4), "unscored_or_failed": fail[sname],
                                           "pred_layer_triples": int(a[:, 3].sum()), "of_them_matched": int(a[:, 4].sum())}
        print(tname, sname, out[tname][sname], flush=True)
    ud = sorted(set(docs)); ix = [np.array([i for i, x in enumerate(docs) if x == u]) for u in ud]
    A, B = per["Model_Our_UMR"], per["Model_UMR"]
    rng = np.random.default_rng(config.SEED)
    for one in (False, True):
        d = []
        for _ in range(config.BOOTSTRAP_DRAWS):
            sel = np.concatenate([ix[k] for k in rng.integers(0, len(ud), len(ud))])
            d.append(f_of(A[sel], one) - f_of(B[sel], one))
        key = "paired_difference_one_sided" if one else "paired_difference_full"
        out[tname][key] = {"difference": round(f_of(A, one) - f_of(B, one), 4), "ci": [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]}
        print(tname, key, out[tname][key], flush=True)
    # sentences where each model is better (per-sentence one-sided F)
    def sent_f(a):
        P = a[:, 0] / np.maximum(a[:, 1] - (a[:, 3] - a[:, 4]), 1e-9); R = a[:, 0] / np.maximum(a[:, 2], 1e-9)
        return np.where(P + R > 0, 2 * P * R / np.maximum(P + R, 1e-9), 0)
    fa, fb = sent_f(A), sent_f(B)
    out[tname]["sentences"] = len(uids); out[tname]["documents"] = len(ud)
    out[tname]["Our_better"] = int((fa > fb + 1e-9).sum()); out[tname]["UMR_better"] = int((fb > fa + 1e-9).sum())
    print(tname, "better", out[tname]["Our_better"], out[tname]["UMR_better"], flush=True)
(config.results_dir("02_tgf_on_data") / "smatch_one_sided.json").write_text(json.dumps(out, indent=1))
