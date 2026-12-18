"""Experiment 01b: how self-adaptive are the TGF weights, and does it matter?

    venv/bin/python comparison/01_perturbation/weights.py

The decision rule for the verdict is written in README.md BEFORE any number exists; this script only
computes and applies it. Writes comparison/results/<date>/01_perturbation/{weights.json, weights.md}.
"""

import json
import math
import os
import pickle
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(HERE))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import config  # noqa: E402
import operators as O  # noqa: E402
import run as R  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

EQUAL = {c: 1 / len(T.CATS) for c in T.CATS}
STABLE_DELTA, STABLE_RHO = 0.05, 0.9
SPOKEN_FILE = "english_umr-0004.umr"
HALF_SEED_DRAWS = 200


def weights_of(items):
    """Weights from the text-anchor counts of a pool (the same formula as tgf.weights_from)."""
    w, _ = T.weights_from([R.sum_counts(items)])
    return w


def tgf_of(items, weights):
    return T.tgf_only(R.sum_counts(items), weights)


def arithmetic(items, weights):
    f = R.category_f(R.sum_counts(items))
    return sum(weights[c] * f[c] for c in T.CATS)


def build_items(rows_by_set, ts, cache):
    return {name: R.per_sentence_counts(rows, [r["graph"] for r in rows], ts, cache)
            for name, rows in rows_by_set.items()}


def doc_halves(items, docs, draws, seed):
    groups = defaultdict(list)
    for i, d in enumerate(docs):
        groups[d].append(i)
    names = sorted(groups)
    rng = random.Random(seed)
    out = []
    for _ in range(draws):
        pick = set(rng.sample(names, len(names) // 2))
        out.append([items[i] for d in pick for i in groups[d]])
    return out


def resample_negation(items, factor, seed):
    """Pool with the share of negation sentences multiplied by `factor` (0.5 = keep half of them,
    2 = duplicate them): the other sentences are untouched."""
    rng = random.Random(seed)
    out = []
    for one in items:
        if one["NEG"][0] == 0:
            out.append(one)
        elif factor >= 1:
            out += [one] * int(factor)
        elif rng.random() < factor:
            out.append(one)
    return out


def main():
    out_dir = config.results_dir("01_perturbation")
    cache_path = out_dir / "anchors_pools.pkl"
    cache = {}
    if cache_path.exists():
        with open(cache_path, "rb") as f:
            cache = pickle.load(f)
    ts = T.TextSide()
    rel = sets.release_gold_all()
    rows_by_set = {
        "release": [{"text": r["text"], "graph": r["graph"], "doc_id": r["file"]} for r in rel],
        "v1": sets.v1_all(), "v2": sets.v2_all(),
        "T-ours": sets.t_ours(), "T-release": sets.t_release(),
    }
    items = build_items(rows_by_set, ts, cache)
    with open(cache_path, "wb") as f:
        pickle.dump(cache, f)
    docs = {k: [r["doc_id"] for r in v] for k, v in rows_by_set.items()}
    frozen = R.frozen_weights()

    # ---- 1. stability of the weights
    pools = {
        "pooled (release+v1+v2)": items["release"] + items["v1"] + items["v2"],
        "v2": items["v2"], "v1": items["v1"], "release gold": items["release"],
        "release without file 0004": [it for it, r in zip(items["release"], rows_by_set["release"])
                                      if r["doc_id"] != SPOKEN_FILE],
        "T-ours": items["T-ours"], "T-release": items["T-release"],
        "pooled, negation sentences x2": resample_negation(items["v2"], 2, config.SEED)
        + items["release"] + items["v1"],
        "pooled, negation sentences x0.5": resample_negation(items["v2"], 0.5, config.SEED)
        + items["release"] + items["v1"],
    }
    wsets = {name: weights_of(p) for name, p in pools.items()}
    pooled_all = pools["pooled (release+v1+v2)"]
    pooled_docs = docs["release"] + docs["v1"] + docs["v2"]
    halves = [weights_of(h) for h in doc_halves(pooled_all, pooled_docs, HALF_SEED_DRAWS, config.SEED)]
    half_stats = {c: {"mean": round(float(np.mean([h[c] for h in halves])), 4),
                      "sd": round(float(np.std([h[c] for h in halves])), 4),
                      "min": round(min(h[c] for h in halves), 4), "max": round(max(h[c] for h in halves), 4)}
                  for c in T.CATS}
    drift = {name: round(max(abs(w[c] - frozen[c]) for c in T.CATS), 4) for name, w in wsets.items()}
    half_drift = round(max(abs(h[c] - frozen[c]) for h in halves for c in T.CATS), 4)
    reproduces = max(abs(wsets["pooled (release+v1+v2)"][c] - frozen[c]) for c in T.CATS)

    # ---- 2. pool dependence: three datasets and operators, under every weight set
    allw = {**wsets, "frozen (full.json)": frozen, "equal": EQUAL}
    datasets = {k: items[k] for k in ("release", "v1", "v2")}
    data_scores = {wn: {dn: round(tgf_of(d, w), 4) for dn, d in datasets.items()} for wn, w in allw.items()}
    order_ok = {wn: bool(s["release"] < s["v1"] < s["v2"]) for wn, s in data_scores.items()}

    rows = rows_by_set["T-ours"]
    ours_docs = docs["T-ours"]
    base = items["T-ours"]
    pool_events = sorted({c for r in rows for c in R._events(r["graph"])})
    visible = [op for op in O.OPERATORS if O.GROUP[op] == "TGF-visible"]
    pert = {}
    for op in visible:
        changed = R.perturb_set(rows, op, pool_events)
        order = sorted(changed, key=lambda i: random.Random(f"{config.SEED}|order|{op}|{rows[i]['uid']}").random())
        hit = set(order[:math.ceil(0.25 * len(order))])
        new_items = {i: R.per_sentence_counts([rows[i]], [changed[i]], ts, cache)[0] for i in hit}
        pert[op] = [new_items.get(i, base[i]) for i in range(len(rows))]
    drops = {wn: {op: round(tgf_of(base, w) - tgf_of(pert[op], w), 4) for op in visible} for wn, w in allw.items()}
    ref_rank = [drops["frozen (full.json)"][op] for op in visible]
    rank_rho = {wn: stats.spearman(ref_rank, [d[op] for op in visible]) for wn, d in drops.items()}

    # ---- 3. adaptive vs fixed vs equal on injected errors (T-ours, 25 %)
    adaptive = weights_of(base)      # weights of the compared sets: original and perturbed share one text
    detect = {}
    for label, w in (("adaptive (T-ours text anchors)", adaptive), ("fixed (frozen)", frozen), ("equal", EQUAL)):
        per_op = {}
        for op in visible:
            lo, hi = stats.doc_bootstrap_drop(base, pert[op], ours_docs, w, config.BOOTSTRAP_DRAWS, config.SEED)
            drop = tgf_of(base, w) - tgf_of(pert[op], w)
            sd = (hi - lo) / (2 * 1.96) if hi > lo else float("nan")
            per_op[op] = {"drop": round(drop, 4), "relative_drop": round(drop / tgf_of(base, w), 4),
                          "drop_over_sd": round(drop / sd, 2) if sd == sd and sd > 0 else None,
                          "ci": [lo, hi]}
        detect[label] = {"weights": {c: round(w[c], 3) for c in T.CATS}, "per_operator": per_op,
                         "mean_relative_drop": round(float(np.mean([v["relative_drop"] for v in per_op.values()])), 4),
                         "operators_with_ci_above_0": sum(1 for v in per_op.values() if v["ci"][0] > 0)}

    # ---- 4. geometric vs arithmetic when a whole category is wiped out; rare-category spread
    wipe = {}
    for op, cat in (("NEG-drop", "NEG"), ("NAME-del", "NAME"), ("SAY-del", "SAY"), ("NUM-del", "NUM")):
        changed = R.perturb_set(rows, op, pool_events)
        new_items = {i: R.per_sentence_counts([rows[i]], [changed[i]], ts, cache)[0] for i in changed}
        items_all = [new_items.get(i, base[i]) for i in range(len(rows))]
        wipe[op] = {"category": cat, "original": {"geometric": round(tgf_of(base, frozen), 4),
                                                   "arithmetic": round(arithmetic(base, frozen), 4)},
                    "all_removed": {"geometric": round(tgf_of(items_all, frozen), 4),
                                    "arithmetic": round(arithmetic(items_all, frozen), 4),
                                    "F_of_category": round(R.category_f(R.sum_counts(items_all))[cat], 4)}}
    v2_items = items["v2"]
    rng = random.Random(config.SEED)
    spread = {}
    for n in (25, 50, 100, 200, 500, 1000):
        vals, neg = [], []
        for _ in range(200):
            sub = rng.sample(v2_items, n)
            vals.append(tgf_of(sub, frozen))
            neg.append(sum(s["NEG"][0] for s in sub))
        sd = float(np.std(vals))
        spread[n] = {"sd": round(sd, 4), "half_width_95": round(1.96 * sd, 4),
                     "mean_neg_anchors": round(float(np.mean(neg)), 1)}
    min_size = next((n for n, s in spread.items() if s["half_width_95"] <= 0.02), None)

    # ---- 5. verdict by the pre-registered rule
    natural = ["v2", "v1", "release gold", "release without file 0004", "T-ours"]
    weights_stable = all(drift[n] <= STABLE_DELTA for n in natural) and half_drift <= STABLE_DELTA
    order_stable = all(order_ok[n] for n in natural + ["pooled (release+v1+v2)"]) and \
        all(isinstance(rank_rho[n], float) and rank_rho[n] >= STABLE_RHO for n in natural)
    verdict = ("standard measure with the released fixed weights" if weights_stable and order_stable
               else "only for comparisons inside one study (weights from the compared sets); report per-category F")
    result = {
        "rule": {"max_weight_deviation": STABLE_DELTA, "min_operator_rank_spearman": STABLE_RHO,
                 "decided_by": natural + ["200 document halves"]},
        "frozen_weights": frozen, "weights": {n: {c: round(w[c], 4) for c in T.CATS} for n, w in wsets.items()},
        "halves": half_stats, "max_deviation_from_frozen": drift, "max_deviation_halves": half_drift,
        "pooled_reproduces_frozen_max_abs_diff": round(reproduces, 4),
        "dataset_tgf_under_weights": data_scores, "dataset_order_release<v1<v2": order_ok,
        "operator_drop_at_25pct_under_weights": drops, "operator_rank_spearman_vs_frozen": rank_rho,
        "adaptive_vs_fixed_vs_equal": detect, "category_wiped_out": wipe,
        "subset_spread_v2": spread, "min_sentences_for_half_width_0.02": min_size,
        "verdict": {"weights_stable": weights_stable, "operator_ranking_stable": order_stable, "result": verdict},
    }
    (out_dir / "weights.json").write_text(json.dumps(result, indent=1))
    write_md(result, out_dir / "weights.md")
    print((out_dir / "weights.md").read_text())


def write_md(r, path):
    cats = list(r["frozen_weights"])
    L = ["# 01b: weights", "", "## Weights by pool", "| pool | " + " | ".join(cats) + " | max deviation from frozen |",
         "|---|" + "---|" * (len(cats) + 1),
         "| frozen | " + " | ".join(f"{r['frozen_weights'][c]:.3f}" for c in cats) + " | 0 |"]
    for n, w in r["weights"].items():
        L.append(f"| {n} | " + " | ".join(f"{w[c]:.3f}" for c in cats) + f" | {r['max_deviation_from_frozen'][n]:.3f} |")
    L.append("| 200 document halves | " + " | ".join(
        f"{r['halves'][c]['mean']:.3f} (sd {r['halves'][c]['sd']:.3f})" for c in cats)
        + f" | {r['max_deviation_halves']:.3f} |")
    L += ["", f"Pooled weights vs `full.json`: max difference {r['pooled_reproduces_frozen_max_abs_diff']}.", "",
          "## TGF of the three datasets under each weight set", "| weights | release gold | v1 | v2 | order release<v1<v2 |",
          "|---|---|---|---|---|"]
    for wn, s in r["dataset_tgf_under_weights"].items():
        L.append(f"| {wn} | {s['release']} | {s['v1']} | {s['v2']} | {r['dataset_order_release<v1<v2'][wn]} |")
    L += ["", "## Operator ranking (drop at 25 %, T-ours) vs frozen weights", "| weights | Spearman |", "|---|---|"]
    L += [f"| {wn} | {rho} |" for wn, rho in r["operator_rank_spearman_vs_frozen"].items()]
    L += ["", "## Adaptive vs fixed vs equal (injected errors, T-ours, 25 %)",
          "| weights | mean relative drop | operators whose drop CI is above 0 |", "|---|---|---|"]
    for lab, d in r["adaptive_vs_fixed_vs_equal"].items():
        L.append(f"| {lab} | {d['mean_relative_drop']} | {d['operators_with_ci_above_0']} of {len(d['per_operator'])} |")
    L += ["", "## A whole category removed (frozen weights)", "| operator | category | original geo / arith | removed geo / arith | F of category |",
          "|---|---|---|---|---|"]
    for op, d in r["category_wiped_out"].items():
        L.append(f"| {op} | {d['category']} | {d['original']['geometric']} / {d['original']['arithmetic']} | "
                 f"{d['all_removed']['geometric']} / {d['all_removed']['arithmetic']} | {d['all_removed']['F_of_category']} |")
    L += ["", "## Spread of TGF over random subsets of v2 (200 subsets each)", "| sentences | 95 % half-width | mean NEG anchors |", "|---|---|---|"]
    L += [f"| {n} | {s['half_width_95']} | {s['mean_neg_anchors']} |" for n, s in r["subset_spread_v2"].items()]
    L += ["", f"Smallest subset with half-width <= 0.02: {r['min_sentences_for_half_width_0.02']} sentences.", "",
          f"## Verdict (rule in README, fixed before the run)", f"- weights stable: {r['verdict']['weights_stable']}",
          f"- operator ranking stable: {r['verdict']['operator_ranking_stable']}",
          f"- **{r['verdict']['result']}**"]
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
