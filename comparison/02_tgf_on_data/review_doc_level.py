"""Experiment 01ae, step 2: do TGF-C and TGF-R, averaged PER DOCUMENT, find the noisy documents of the expansion? Read only, no LLM, rules 4.1.
Target per document = share of its labelled sentences (reviewer's `major` > 0). Documents with >= 4 and >= 8 labelled sentences.
Scores computed on all sentences of the document (ALL) and on the labelled ones only (LAB), from the graphs BEFORE the review.
Needs review_counts.py and review_doc_counts.py first.

    COMPARISON_DATE=2026-12-17 OMP_NUM_THREADS=1 venv/bin/python comparison/02_tgf_on_data/review_doc_level.py
Output: results/2026-12-17/02_tgf_on_data/review_doc_level.json
"""
import json, sys
from pathlib import Path
import numpy as np
from scipy.stats import rankdata, spearmanr
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "."):
    sys.path.insert(0, str(ROOT / p))
import config  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

T.set_rules("4.1")
CATS = list(T.CATS)
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
OUT = config.results_dir("02_tgf_on_data")
B = np.load(OUT / "review_counts.npz")["before"].astype(float)
REL = np.load(OUT / "review_doc_rel.npz")["rel"].astype(float)
META = json.load(open(OUT / "review_meta.json"))
doc = np.array([m["doc_id"] for m in META])
lab = [m["label"] for m in META]
has = np.array([l is not None for l in lab])
major = np.array([(l["major"] if l else 0) for l in lab])
words = np.array([(len(m["words"]) if isinstance(m["words"], list) else (m["words"] or 0)) for m in META], float)
srcs = {}
for m, l in zip(META, lab):
    if l:
        srcs[m["doc_id"]] = l["source"]
SCORES = ["TGF", "NAME", "NUM", "NEG", "EVT", "LINK_F", "ROLE", "CUE"]


def f1(r, s):
    return 2 * r * s / (r + s + 1e-9)


def doc_scores(cnt, rel, w):
    d = {c: [int(x) for x in cnt[i]] for i, c in enumerate(CATS)}
    r = T.scores(d, [0] * 7, CORE)
    link_r = rel[1] / rel[0] if rel[0] else np.nan
    link_s = rel[3] / rel[2] if rel[2] else np.nan
    return {"TGF": r["TGF"], **{c: r[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")},
            "LINK_F": f1(link_r, link_s) if rel[0] and rel[2] else np.nan,
            "ROLE": rel[5] / rel[4] if rel[4] else np.nan, "CUE": rel[7] / rel[6] if rel[6] else np.nan, "LEN": w}


def build(mask_fn):
    ids, rows = [], []
    for u in sorted(srcs):
        sel = (doc == u)
        if mask_fn is not None:
            sel = sel & mask_fn
        nl = int((sel & has).sum()) if mask_fn is None else int(sel.sum())
        labsel = (doc == u) & has
        ids.append(u)
        rows.append({**doc_scores(B[sel].sum(0), REL[sel].sum(0), words[sel].mean()),
                     "n_lab": int(labsel.sum()), "target": float((major[labsel] > 0).mean()), "n_all": int((doc == u).sum()),
                     "LEN_ALL": words[doc == u].mean()})
    return ids, rows


def resid(y, X):
    if X.shape[1] == 0:
        return y - y.mean()
    X1 = np.column_stack([np.ones(len(y)), X])
    return y - X1 @ np.linalg.lstsq(X1, y, rcond=None)[0]


def pcorr(x, y, ctrl):
    """Spearman correlation after removing the control columns from the ranks of x and y."""
    return float(np.corrcoef(resid(rankdata(x), ctrl), resid(rankdata(y), ctrl))[0, 1])


def lift(score, y, frac, high_is_worse):
    k = max(1, int(round(frac * len(y))))
    order = np.argsort(-score if high_is_worse else score, kind="stable")[:k]
    return float(y[order].mean() / y.mean()), float(y[order].mean())


def cv_pred(X, y, seed=0):
    p = np.zeros(len(y))
    for tr, te in KFold(5, shuffle=True, random_state=seed).split(X):
        mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
        p[te] = Ridge(alpha=10.0).fit((X[tr] - mu) / sd, y[tr]).predict((X[te] - mu) / sd)
    return p


def analyse(ids, rows, min_lab, which):
    keep = [i for i, r in enumerate(rows) if r["n_lab"] >= min_lab]
    R = [rows[i] for i in keep]
    y = np.array([r["target"] for r in R])
    src = np.array([srcs[ids[i]] for i in keep])
    S = np.unique(src)
    D = np.column_stack([(src == s).astype(float) for s in S[1:]])           # source dummies
    length = np.array([r["LEN"] for r in R])
    res = {"documents": len(R), "mean_target": round(float(y.mean()), 3), "sources": {s: int((src == s).sum()) for s in S}, "scores": {}}
    rng = np.random.default_rng(config.SEED)
    boots = [rng.integers(0, len(R), len(R)) for _ in range(config.BOOTSTRAP_DRAWS)]
    feats = {k: np.array([r[k] for r in R]) for k in SCORES + ["LEN"]}
    feats["LEN"] = length
    # combination, CV by document
    comb_cols = ["NAME", "NUM", "NEG", "EVT", "LINK_F", "ROLE", "CUE"]
    Xc = np.column_stack([np.where(np.isnan(feats[c]), np.nanmean(feats[c]), feats[c]) for c in comb_cols])
    Xl = np.column_stack([length, D]) if D.size else length[:, None]
    combos = {"combination": cv_pred(Xc, y), "length+source": cv_pred(Xl, y), "combination+length+source": cv_pred(np.column_stack([Xc, Xl]), y)}
    for k in list(combos):
        feats["CV:" + k] = combos[k]
    for name, v in feats.items():
        ok = ~np.isnan(v)
        ctrl_s = D[ok] if D.size else np.zeros((ok.sum(), 0))
        ctrl_sl = np.column_stack([ctrl_s, rankdata(length[ok])])
        def stats(idx_all):
            idx = idx_all[ok[idx_all]]
            x, yy = v[idx], y[idx]
            cs = D[idx] if D.size else np.zeros((len(idx), 0))
            return [float(spearmanr(x, yy)[0]), pcorr(x, yy, cs), pcorr(x, yy, np.column_stack([cs, rankdata(length[idx])]))]
        point = stats(np.arange(len(y)))
        bs = np.array([stats(k) for k in boots[:1000]])
        ci = np.percentile(bs, [2.5, 97.5], axis=0)
        hi = name in ("LEN",)
        L10, s10 = lift(v[ok], y[ok], 0.10, hi); L20, s20 = lift(v[ok], y[ok], 0.20, hi)
        if name.startswith("CV:"):
            L10, s10 = lift(v[ok], y[ok], 0.10, True); L20, s20 = lift(v[ok], y[ok], 0.20, True)
        res["scores"][name] = {"n": int(ok.sum()), "spearman": [round(point[0], 3), round(ci[0][0], 3), round(ci[1][0], 3)],
                               "within_source": [round(point[1], 3), round(ci[0][1], 3), round(ci[1][1], 3)],
                               "source_and_length": [round(point[2], 3), round(ci[0][2], 3), round(ci[1][2], 3)],
                               "lift10": [round(L10, 2), round(s10, 3)], "lift20": [round(L20, 2), round(s20, 3)]}
    # baseline: source alone (mean target of the source, CV not needed for a lookup of 7 means, but use leave-one-out for honesty)
    pred = np.zeros(len(y))
    for i in range(len(y)):
        m = (src == src[i]); m[i] = False
        pred[i] = y[m].mean() if m.any() else y.mean()
    res["scores"]["source (leave-one-out mean)"] = {"n": len(y), "spearman": [round(float(spearmanr(pred, y)[0]), 3)],
                                                   "lift10": [round(lift(pred, y, 0.10, True)[0], 2), round(lift(pred, y, 0.10, True)[1], 3)],
                                                   "lift20": [round(lift(pred, y, 0.20, True)[0], 2), round(lift(pred, y, 0.20, True)[1], 3)]}
    return res


out = {}
for which, fn in (("ALL", None), ("LAB", has)):
    ids, rows = build(fn)
    for k in (4, 8):
        out[f"{which}_min{k}"] = analyse(ids, rows, k, which)
        r = out[f"{which}_min{k}"]
        print(f"\n=== scores on {which} sentences, documents with >= {k} labels: {r['documents']} docs, noisy share {r['mean_target']}")
        print(f"{'score':28s}{'n':>5s} {'Spearman [95%]':>24s} {'within source':>24s} {'source+length':>24s} {'lift10':>8s}{'lift20':>8s}")
        for n, s in r["scores"].items():
            f = lambda a: f"{a[0]:+.3f} [{a[1]:+.3f},{a[2]:+.3f}]" if len(a) == 3 else f"{a[0]:+.3f}"
            print(f"{n:28s}{s['n']:5d} {f(s['spearman']):>24s} {f(s.get('within_source',[float('nan')])):>24s} {f(s.get('source_and_length',[float('nan')])):>24s} {s['lift10'][0]:8.2f}{s['lift20'][0]:8.2f}")
(OUT / "review_doc_level.json").write_text(json.dumps(out, indent=1))
