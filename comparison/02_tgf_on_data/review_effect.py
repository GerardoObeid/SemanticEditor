"""Experiment 01ad, step 2: (1) did TGF improve after the review of the long expansion sentences? (2) does TGF find the noisy sentences?
Needs review_counts.py first. Rules 4.1. Document bootstrap (config.BOOTSTRAP_DRAWS, seed 0), the same draw for before and after.

    COMPARISON_DATE=2026-12-17 OMP_NUM_THREADS=1 venv/bin/python comparison/02_tgf_on_data/review_effect.py
Output: results/2026-12-17/02_tgf_on_data/review_effect.json, review_drops.jsonl (corrected sentences whose TGF falls), and the ranking if a selector works.
"""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/01_perturbation", "."):
    sys.path.insert(0, str(ROOT / p))
import config  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

T.set_rules("4.1")
CATS = list(T.CATS)                       # NAME NUM NEG EVT SAY
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
OUT = config.results_dir("02_tgf_on_data")
Z = np.load(OUT / "review_counts.npz")
B, A = Z["before"].astype(float), Z["after"].astype(float)
META = json.load(open(OUT / "review_meta.json"))
N = len(META)
doc = np.array([m["doc_id"] for m in META])
lab = [m["label"] for m in META]
labelled = np.array([l is not None for l in lab])
changed = np.array([bool(l and l["changed"]) for l in lab])
major = np.array([(l["major"] if l else 0) for l in lab])
nerr = np.array([(len(l["errors"]) if l else 0) for l in lab])
words = np.array([(len(m["words"]) if isinstance(m["words"], list) else (m["words"] or 0)) for m in META], dtype=float)
words = np.where(words > 0, words, 1.0)
source = np.array([(l["source"] if l else "") for l in lab])
gchanged = np.array([m["graph_changed"] for m in META])
rng0 = np.random.default_rng(config.SEED)


def tgf(cnt, weights=CORE):
    """cnt (5, 4) summed counts -> TGF and per-category F with the library's own scoring."""
    d = {c: [int(x) for x in cnt[i]] for i, c in enumerate(CATS)}
    r = T.scores(d, [0] * 7, weights)
    return r["TGF"], {c: r[c]["F"] for c in CATS}


def by_doc(arr, mask):
    ud = sorted(set(doc[mask])); idx = {u: np.where(mask & (doc == u))[0] for u in ud}
    return np.stack([arr[idx[u]].sum(axis=0) for u in ud])


def paired(mask):
    """before, after, difference of TGF-C and of each category F on the sentences of `mask`, with a paired document bootstrap."""
    Db, Da = by_doc(B, mask), by_doc(A, mask)
    tb, fb = tgf(Db.sum(axis=0)); ta, fa = tgf(Da.sum(axis=0))
    rng = np.random.default_rng(config.SEED)
    dt, df = [], {c: [] for c in CATS}
    for _ in range(config.BOOTSTRAP_DRAWS):
        k = rng.integers(0, len(Db), len(Db))
        x, gx = tgf(Db[k].sum(axis=0)); y, gy = tgf(Da[k].sum(axis=0))
        dt.append(y - x)
        for c in CATS:
            df[c].append(gy[c] - gx[c])
    ci = lambda v: [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
    return {"sentences": int(mask.sum()), "documents": len(Db), "TGF_before": tb, "TGF_after": ta, "difference": round(ta - tb, 4), "ci": ci(dt),
            "F_before": fb, "F_after": fa, "F_difference": {c: {"d": round(fa[c] - fb[c], 4), "ci": ci(df[c])} for c in CATS if c != "SAY"}}


out = {"sentences_total": N, "labelled": int(labelled.sum()), "changed_by_reviewer": int(changed.sum()), "graph_changed_all": int(gchanged.sum()),
       "graph_changed_among_labelled": int((gchanged & labelled).sum()), "graph_changed_outside_labelled": int((gchanged & ~labelled).sum())}
allm = np.ones(N, bool)
out["Q1"] = {"a_all_expansion": paired(allm), "b_long_3104": paired(labelled), "c_corrected_1477": paired(changed),
             "control_long_not_changed": paired(labelled & ~changed), "control_short_not_labelled": paired(~labelled),
             "graph_changed_outside_labelled": paired(gchanged & ~labelled) if (gchanged & ~labelled).any() else None}
out["Q1"]["d_by_source_long"] = {s: paired(labelled & (source == s)) for s in sorted(set(source[labelled]))}
out["Q1"]["d_by_source_corrected"] = {s: paired(changed & (source == s)) for s in sorted(set(source[changed]))}
for k, v in out["Q1"].items():
    if k in ("a_all_expansion", "b_long_3104", "c_corrected_1477", "control_long_not_changed", "control_short_not_labelled"):
        print(k, {x: v[x] for x in ("sentences", "TGF_before", "TGF_after", "difference", "ci")}, flush=True)
for s, v in out["Q1"]["d_by_source_long"].items():
    print("source", s, {x: v[x] for x in ("sentences", "TGF_before", "TGF_after", "difference", "ci")}, flush=True)


# --- corrected sentences whose TGF falls (sentence level) ---
def sent_tgf(arr, i):
    return tgf(arr[i])[0]


drops = []
for i in np.where(changed)[0]:
    b, a = sent_tgf(B, i), sent_tgf(A, i)
    if a < b - 1e-9:
        fb, fa = tgf(B[i])[1], tgf(A[i])[1]
        drops.append({"uid": META[i]["uid"], "TGF_before": b, "TGF_after": a, "major": int(major[i]), "errors": lab[i]["errors"], "source": source[i],
                      "categories_that_fall": {c: [fb[c], fa[c]] for c in CATS if fa[c] < fb[c] - 1e-9},
                      "counts_before": {c: B[i][k].astype(int).tolist() for k, c in enumerate(CATS) if c != "SAY"},
                      "counts_after": {c: A[i][k].astype(int).tolist() for k, c in enumerate(CATS) if c != "SAY"}})
drops.sort(key=lambda d: d["TGF_before"] - d["TGF_after"], reverse=True)
with open(OUT / "review_drops.jsonl", "w") as f:
    for d in drops:
        f.write(json.dumps(d) + "\n")
ups = sum(1 for i in np.where(changed)[0] if sent_tgf(A, i) > sent_tgf(B, i) + 1e-9)
same = int(changed.sum()) - len(drops) - ups
out["Q1"]["corrected_sentences_TGF"] = {"falls": len(drops), "rises": ups, "same": same}
print("corrected: TGF falls", len(drops), "rises", ups, "same", same, flush=True)

# --- Q2: does TGF find the noisy sentences? BEFORE graphs, the 3,104 labelled ones ---
L = np.where(labelled)[0]
y = (major[L] > 0).astype(int)
Bl = B[L]
w = words[L]; dl = doc[L]; er = nerr[L]


def sc_tgf(arr):
    return np.array([tgf(a)[0] if True else 0 for a in arr])


def sent_scores(arr):
    S = {"TGF-C": [], **{c: [] for c in CATS if c != "SAY"}}
    for a in arr:
        t, f = tgf(a)
        r = T.scores({c: [int(x) for x in a[i]] for i, c in enumerate(CATS)}, [0] * 7, CORE)
        S["TGF-C"].append(t if r["TGF_defined"] else 1.0)
        for i, c in enumerate(CATS):
            if c == "SAY":
                continue
            S[c].append(f[c] if a[i][0] + a[i][2] > 0 else 1.0)   # no anchor on either side: nothing wrong
    return {k: np.array(v) for k, v in S.items()}


S = sent_scores(Bl)
S["TGF (frozen weights)"] = None
W = json.load(open(config.FROZEN_WEIGHTS_FILE)) if config.FROZEN_WEIGHTS_FILE.exists() else None
del S["TGF (frozen weights)"]


def auc(score_bad, yy):
    """AUC of a score where HIGHER = more likely noisy."""
    r = rankdata(score_bad); n1 = yy.sum(); n0 = len(yy) - n1
    return float((r[yy == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")


def doc_boot_auc(score_bad, yy, groups, draws=1000):
    ud = sorted(set(groups)); idx = {u: np.where(groups == u)[0] for u in ud}
    rng = np.random.default_rng(config.SEED); v = []
    for _ in range(draws):
        k = np.concatenate([idx[ud[j]] for j in rng.integers(0, len(ud), len(ud))])
        a = auc(score_bad[k], yy[k])
        if not math.isnan(a):
            v.append(a)
    return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]


def strat_auc(score_bad, yy, length, bins=5):
    """AUC inside length quintiles (rank within bin), averaged with the number of pairs as weight."""
    qs = np.quantile(length, np.linspace(0, 1, bins + 1)); tot = wsum = 0
    for b in range(bins):
        m = (length >= qs[b]) & ((length <= qs[b + 1]) if b == bins - 1 else (length < qs[b + 1]))
        n1 = yy[m].sum(); n0 = m.sum() - n1
        if n1 and n0:
            tot += auc(score_bad[m], yy[m]) * n1 * n0; wsum += n1 * n0
    return round(tot / wsum, 3)


Q2 = {"sentences": int(len(L)), "noisy_major_gt0": int(y.sum()), "share_noisy": round(float(y.mean()), 3), "documents": len(set(dl))}
Q2["auc"] = {"length (words)": {"auc": round(auc(w, y), 3), "ci": doc_boot_auc(w, y, dl)}}
for k, v in S.items():
    bad = 1 - v
    Q2["auc"][k] = {"auc": round(auc(bad, y), 3), "ci": doc_boot_auc(bad, y, dl), "auc_within_length_quintiles": strat_auc(bad, y, w)}
Q2["auc"]["length (words)"]["auc_within_length_quintiles"] = 0.5
Q2["noisy_rate_by_length_quintile"] = {}
qs = np.quantile(w, np.linspace(0, 1, 6))
for b in range(5):
    m = (w >= qs[b]) & ((w <= qs[b + 1]) if b == 4 else (w < qs[b + 1]))
    Q2["noisy_rate_by_length_quintile"][f"{int(qs[b])}-{int(qs[b+1])} words"] = {"sentences": int(m.sum()), "share_noisy": round(float(y[m].mean()), 3)}
for k in ("TGF-C",):
    print("AUC", k, Q2["auc"][k], "length", Q2["auc"]["length (words)"], flush=True)

# (c) combined signals, grouped CV by document
feat = [np.log(w)]
names = ["log words"]
for i, c in enumerate(CATS):
    if c == "SAY":
        continue
    t, r_, g, s_ = Bl[:, i, 0], Bl[:, i, 1], Bl[:, i, 2], Bl[:, i, 3]
    feat += [t, t - r_, g, g - s_]
    names += [f"{c} text anchors", f"{c} missing", f"{c} graph anchors", f"{c} unsupported"]
feat += [S[c] for c in S]
names += [f"F {c}" for c in S]
X = np.column_stack(feat)
sel = {"length only": [0], "TGF-C only": [names.index("F TGF-C")], "length + TGF-C": [0, names.index("F TGF-C")], "all signals + length": list(range(len(names))),
       "all signals, no length": list(range(1, len(names)))}
oof = {}
gkf = GroupKFold(n_splits=5)
for nm, cols in sel.items():
    p = np.zeros(len(L))
    for tr, te in gkf.split(X, y, dl):
        m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000)).fit(X[tr][:, cols], y[tr])
        p[te] = m.predict_proba(X[te][:, cols])[:, 1]
    oof[nm] = p
Q2["cv_auc_grouped_by_document"] = {nm: {"auc": round(auc(p, y), 3), "ci": doc_boot_auc(p, y, dl)} for nm, p in oof.items()}
Q2["cv_auc_within_length_quintiles"] = {nm: strat_auc(p, y, w) for nm, p in oof.items()}
for nm in oof:
    print("CV AUC", nm, Q2["cv_auc_grouped_by_document"][nm], flush=True)


# (d) errors caught reviewing the worst 10 / 20 / 30 %
def caught(rank_bad, share, errors=er):
    k = int(round(share * len(rank_bad))); top = np.argsort(-rank_bad, kind="stable")[:k]
    return {"sentences_reviewed": k, "noisy_sentences_found": int(y[top].sum()), "errors_found": int(errors[top].sum())}


Q2["review_top"] = {"total_noisy_sentences": int(y.sum()), "total_errors": int(er.sum())}
rngr = np.random.default_rng(config.SEED)
for share in (0.10, 0.20, 0.30):
    row = {"random_expected": {"noisy_sentences_found": round(float(y.sum() * share), 1), "errors_found": round(float(er.sum() * share), 1)},
           "longest_first": caught(w, share), "worst_TGF-C": caught(1 - S["TGF-C"], share)}
    row["combined_all_signals_cv"] = caught(oof["all signals + length"], share)
    row["combined_no_length_cv"] = caught(oof["all signals, no length"], share)
    Q2["review_top"][f"{int(share*100)}%"] = row
    print(int(share * 100), "%", {k: v for k, v in row.items()}, flush=True)
out["Q2"] = Q2
(OUT / "review_effect.json").write_text(json.dumps(out, indent=1, default=float))
print("saved", OUT / "review_effect.json")
