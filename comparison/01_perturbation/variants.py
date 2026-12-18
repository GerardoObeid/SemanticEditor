"""Experiment 01c: is a second version of TGF worth it? (rule and versions in README.md, written first)

    venv/bin/python comparison/01_perturbation/variants.py

A version is a weight vector over the same per-sentence counts, so nothing is re-tagged except the
195 shared-task test sentences and the word-list graphs. Writes variants.json and variants.md to
comparison/results/<date>/01_perturbation/.
"""

import json
import math
import os
import pickle
import random
import sys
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
import wordlist  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import names as N  # noqa: E402

CATS4 = ["NAME", "NUM", "NEG", "EVT"]
SEVERITY = 0.25
LADDER_OPS = ["NAME-del", "NUM-chg", "NEG-drop", "EVT-rep", "SAY-del"]
REF = ROOT / "evaluation/shared_task/ref"
DRAWS = config.BOOTSTRAP_DRAWS


def self_information(shares):
    info = {c: -math.log(shares[c]) for c in shares}
    z = sum(info.values())
    return {c: info[c] / z for c in shares}


def make_versions(pooled_items, frozen):
    totals = R.sum_counts(pooled_items)
    n4 = sum(totals[c][0] for c in CATS4)
    merged = self_information({c: totals[c][0] / n4 for c in CATS4})
    return {
        "V1": dict(frozen),
        "V1-equal": {c: 1 / len(T.CATS) for c in T.CATS},
        "V1-merged": {**merged, "SAY": 0.0},
        # exploratory, added after the first four were scored: merge only, every other weight as in V1
        "V1-merge-only": {**{c: frozen[c] for c in CATS4}, "EVT": frozen["EVT"] + frozen["SAY"], "SAY": 0.0},
        "V2": {**{c: 1 / len(CATS4) for c in CATS4}, "SAY": 0.0},
    }


def tgf(items, w):
    return T.tgf_only(R.sum_counts(items), w)


def boot_ci(items, w, n=1000):
    return list(T.bootstrap(items, w, n=n, seed=config.SEED))


def paired_ci(a, b, w):
    """95 % interval of TGF(a) - TGF(b) over the same sentences (sentence bootstrap; the shared-task
    test sentences have no document ids here)."""
    lo, hi = stats.doc_bootstrap_drop(a, b, list(range(len(a))), w, DRAWS, config.SEED)
    return [lo, hi]


def corrupt(graph, uid, pool):
    for op in LADDER_OPS:
        new = O.apply(graph, op, random.Random(f"{config.SEED}|floor|{op}|{uid}"), pool)
        if new is not None:
            graph = new
    return graph


def damage_items(rows, base, ts, cache):
    """For every operator: the per-sentence counts of the set with 25 % of the eligible sentences damaged."""
    pool = sorted({c for r in rows for c in R._events(r["graph"])})
    out = {}
    for op in O.OPERATORS:
        changed = R.perturb_set(rows, op, pool)
        order = sorted(changed, key=lambda i: random.Random(f"{config.SEED}|order|{op}|{rows[i]['uid']}").random())
        hit = set(order[:math.ceil(SEVERITY * len(order))])
        fresh = {i: R.per_sentence_counts([rows[i]], [changed[i]], ts, cache)[0] for i in hit}
        out[op] = [fresh.get(i, base[i]) for i in range(len(rows))]
    return out


def main():
    out_dir = config.results_dir("01_perturbation")
    cache_path = out_dir / "anchors_pools.pkl"
    cache = {}
    if cache_path.exists():
        with open(cache_path, "rb") as f:
            cache = pickle.load(f)
    ts = T.TextSide()
    frozen = R.frozen_weights()

    # ---- material
    rel = sets.release_gold_all()
    pools = {
        "release gold": [{"text": r["text"], "graph": r["graph"]} for r in rel],
        "v1": sets.v1_all(), "v2": sets.v2_all(),
    }
    items = {k: R.per_sentence_counts(v, [r["graph"] for r in v], ts, cache) for k, v in pools.items()}
    versions = make_versions(items["release gold"] + items["v1"] + items["v2"], frozen)

    # ---- A7 regression and A1 dataset order
    with open(config.FROZEN_WEIGHTS_FILE) as f:
        full = json.load(f)
    expected = {"release gold": full["release gold, all"]["TGF"], "v1": full["project v1, all"]["TGF"],
                "v2": full["project v2, all"]["TGF"]}
    datasets = {vn: {d: round(tgf(items[d], w), 4) for d in items} for vn, w in versions.items()}
    regression = {d: [datasets["V1"][d], expected[d]] for d in items}
    a7 = all(abs(a - b) <= 0.001 + 1e-9 for a, b in regression.values())   # 3-decimal values: a gap of exactly 0.001 passes
    order = {vn: bool(s["release gold"] < s["v1"] < s["v2"]) for vn, s in datasets.items()}

    # ---- damage on T-ours (A2, A3, A6) and the dilution of speech damage
    rows = sets.t_ours()
    docs = [r["doc_id"] for r in rows]
    base = R.per_sentence_counts(rows, [r["graph"] for r in rows], ts, cache)
    pert = damage_items(rows, base, ts, cache)
    damage = {}
    for vn, w in versions.items():
        per_op = {}
        for op, its in pert.items():
            drop = tgf(base, w) - tgf(its, w)
            lo, hi = stats.doc_bootstrap_drop(base, its, docs, w, DRAWS, config.SEED)
            per_op[op] = {"group": O.GROUP[op], "drop": round(drop, 4), "relative": round(drop / tgf(base, w), 4),
                          "ci": [lo, hi]}
        visible = [o for o in per_op if per_op[o]["group"] == "TGF-visible"]
        zero = [o for o in per_op if per_op[o]["group"] != "TGF-visible"]
        damage[vn] = {
            "per_operator": per_op,
            "visible_with_ci_above_0": sum(1 for o in visible if per_op[o]["ci"][0] > 0),
            "visible_total": len(visible),
            "blind_and_invariance_exactly_0": all(abs(per_op[o]["drop"]) < 1e-12 for o in zero),
            "mean_relative_drop": round(float(np.mean([per_op[o]["relative"] for o in visible])), 4),
        }

    # ---- ladder on the 195 shared-task test sentences (A4) + other tiers
    gold, orange, sema = (N.read(REF / f) for f in ("en_gold.umr", "en_orange.umr", "en_sema.umr"))
    texts = [t for t, _ in gold]
    lrows = [{"text": t, "graph": g, "uid": f"en{i}"} for i, (t, g) in enumerate(gold)]
    lpool = sorted({c for _, g in gold for c in R._events(g)})
    graphs = {
        "release gold (195)": [g for _, g in gold],
        "Orange (195)": [g for _, g in orange], "Sema (195)": [g for _, g in sema],
        "gold corrupted by 5 operators (195)": [corrupt(g, f"en{i}", lpool) for i, (_, g) in enumerate(gold)],
        "word-list, TGF's own tagger (195)": [wordlist.oracle(ts.anchors(t)[0]) for t in texts],
        "word-list, cheap rules (195)": [wordlist.cheap(t, ts.nlp) for t in texts],
    }
    ladder_items = {k: R.per_sentence_counts(lrows, g, ts, cache) for k, g in graphs.items()}
    tiers = {"release train gold (287)": [r for r in sets.release_train() if r["tier"] == "gold"],
             "release train silver (1,502)": [r for r in sets.release_train() if r["tier"] == "silver"]}
    for k, v in tiers.items():
        ladder_items[k] = R.per_sentence_counts(v, [r["graph"] for r in v], ts, cache)
    with open(cache_path, "wb") as f:
        pickle.dump(cache, f)
    ladder = {}
    for vn, w in versions.items():
        vals = {k: {"TGF": round(tgf(v, w), 4), "ci": boot_ci(v, w)} for k, v in ladder_items.items()}
        g, o, s = (ladder_items[k] for k in ("release gold (195)", "Orange (195)", "Sema (195)"))
        ladder[vn] = {"values": vals, "gold_minus_orange_ci": paired_ci(g, o, w), "orange_minus_sema_ci": paired_ci(o, s, w),
                      "ladder_holds": bool(paired_ci(g, o, w)[0] > 0 and paired_ci(o, s, w)[0] > 0)}

    # ---- acceptance
    accept = {}
    for vn, w in versions.items():
        d = damage[vn]
        accept[vn] = {
            "A1 dataset order": order[vn],
            "A2 visible operators with CI above 0 >= 12 of 13": d["visible_with_ci_above_0"] >= 12,
            "A3 blind and invariance exactly 0": d["blind_and_invariance_exactly_0"],
            "A4 gold > Orange > Sema": ladder[vn]["ladder_holds"],
            "A5 max weight <= 0.40": max(w.values()) <= 0.40,
            "A6 mean relative drop >= 75% of V1": d["mean_relative_drop"] >= 0.75 * damage["V1"]["mean_relative_drop"],
            "A7 V1 reproduces full.json": a7,
        }
        accept[vn]["all"] = all(accept[vn].values())
    result = {"versions": {k: {c: round(x, 4) for c, x in w.items()} for k, w in versions.items()},
              "regression_V1_vs_full_json": regression, "dataset_tgf": datasets, "damage_T-ours_25pct": damage,
              "ladder_195": ladder, "acceptance": accept,
              "adopt_V2": bool(accept["V2"]["all"])}
    (out_dir / "variants.json").write_text(json.dumps(result, indent=1))
    write_md(result, out_dir / "variants.md")
    print((out_dir / "variants.md").read_text())


def write_md(r, path):
    vs = list(r["versions"])
    L = ["# 01c: versions of TGF", "", "## Weights", "| version | " + " | ".join(T.CATS) + " |", "|---|" + "---|" * len(T.CATS)]
    L += [f"| {v} | " + " | ".join(f"{r['versions'][v][c]:.3f}" for c in T.CATS) + " |" for v in vs]
    L += ["", "## TGF of the three datasets", "| version | release gold | v1 | v2 |", "|---|---|---|---|"]
    L += [f"| {v} | {r['dataset_tgf'][v]['release gold']} | {r['dataset_tgf'][v]['v1']} | {r['dataset_tgf'][v]['v2']} |" for v in vs]
    L += ["", f"Regression, V1 vs `full.json` (computed, expected): {r['regression_V1_vs_full_json']}", "",
          "## Damage on T-ours at 25 % (drop of TGF; CI = document bootstrap)",
          "| operator | group | " + " | ".join(vs) + " |", "|---|---|" + "---|" * len(vs)]
    for op in O.OPERATORS:
        cells = []
        for v in vs:
            x = r["damage_T-ours_25pct"][v]["per_operator"][op]
            cells.append(f"{x['drop']:.4f} [{x['ci'][0]:.3f}, {x['ci'][1]:.3f}]")
        L.append(f"| {op} | {O.GROUP[op]} | " + " | ".join(cells) + " |")
    L += ["", "| summary | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs),
          "| visible operators with CI above 0 | " + " | ".join(
              f"{r['damage_T-ours_25pct'][v]['visible_with_ci_above_0']} of {r['damage_T-ours_25pct'][v]['visible_total']}" for v in vs) + " |",
          "| mean relative drop (visible) | " + " | ".join(str(r["damage_T-ours_25pct"][v]["mean_relative_drop"]) for v in vs) + " |",
          "", "## Known-quality ladder (TGF [95 % sentence-bootstrap interval])",
          "| graphs | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs)]
    for k in r["ladder_195"]["V1"]["values"]:
        L.append(f"| {k} | " + " | ".join(
            f"{r['ladder_195'][v]['values'][k]['TGF']} [{r['ladder_195'][v]['values'][k]['ci'][0]}, {r['ladder_195'][v]['values'][k]['ci'][1]}]"
            for v in vs) + " |")
    L.append("| gold - Orange (paired CI) | " + " | ".join(str(r["ladder_195"][v]["gold_minus_orange_ci"]) for v in vs) + " |")
    L.append("| Orange - Sema (paired CI) | " + " | ".join(str(r["ladder_195"][v]["orange_minus_sema_ci"]) for v in vs) + " |")
    L += ["", "## Acceptance rule (README 01c)", "| criterion | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs)]
    for k in r["acceptance"]["V1"]:
        L.append(f"| {k} | " + " | ".join(str(r["acceptance"][v][k]) for v in vs) + " |")
    L += ["", f"**Adopt V2 by the rule: {r['adopt_V2']}**"]
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
