"""Experiment 01d: TGF-core on our data and on the UMR release, in the layout of docs/brief.tex.
Rule and material are in README.md (written first).

    venv/bin/python comparison/01_perturbation/core.py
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

RULES = os.environ.get("TGF_RULES", "1.0")
SUFFIX = "" if RULES == "1.0" else "_r" + RULES.replace(".", "")
T.set_rules(RULES)
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
V1 = None  # filled from full.json in main
SPOKEN = "english_umr-0004.umr"
DRAWS = config.BOOTSTRAP_DRAWS
NON_SPEECH_VISIBLE = [o for o in O.OPERATORS if O.GROUP[o] == "TGF-visible" and not o.startswith("SAY")]
ZERO_OPS = [o for o in O.OPERATORS if O.GROUP[o] != "TGF-visible"]


def tgf(items, w=CORE):
    return T.tgf_only(R.sum_counts(items), w)


def dataset_row(rows, ts, cache, w):
    pairs = [(r["text"], r["graph"]) for r in rows]
    per = []
    cnt, val = T.collect(pairs, ts, cache, per)
    res = T.scores(cnt, val, w)
    res["TGF_95"] = list(T.bootstrap(per, w, n=DRAWS, seed=config.SEED))
    return res, per


def independent_diff_ci(a, b, w, draws=DRAWS, seed=config.SEED):
    """95 % interval of TGF(a) - TGF(b), resampling the sentences of each set independently."""
    rng = np.random.default_rng(seed)
    A, B = stats.to_array(a), stats.to_array(b)
    out = []
    for _ in range(draws):
        sa = A[rng.integers(0, len(A), len(A))].sum(axis=0)
        sb = B[rng.integers(0, len(B), len(B))].sum(axis=0)
        out.append(stats._tgf(sa, w) - stats._tgf(sb, w))
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def doc_ci(per, docs, w, draws=DRAWS, seed=config.SEED):
    """95 % interval of TGF resampling whole documents (the unit of independence)."""
    D = stats.by_document(per, docs)
    rng = np.random.default_rng(seed)
    out = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), w) for _ in range(draws)]
    return [round(float(np.percentile(out, 2.5)), 3), round(float(np.percentile(out, 97.5)), 3)]


def independent_doc_diff_ci(a, docs_a, b, docs_b, w, draws=DRAWS, seed=config.SEED):
    """95 % interval of TGF(a) - TGF(b), resampling the documents of each set independently."""
    A, B = stats.by_document(a, docs_a), stats.by_document(b, docs_b)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(draws):
        sa = A[rng.integers(0, len(A), len(A))].sum(axis=0)
        sb = B[rng.integers(0, len(B), len(B))].sum(axis=0)
        out.append(stats._tgf(sa, w) - stats._tgf(sb, w))
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def shared_doc_diff_ci(items_a, docs_a, items_b, docs_b, w, draws=DRAWS, seed=config.SEED):
    """v2 - v1 on the documents both contain: the same documents are drawn for both versions."""
    shared = sorted(set(docs_a) & set(docs_b))
    pick = lambda items, docs: [it for it, d in zip(items, docs) if d in set(shared)]  # noqa: E731
    da = stats.by_document(pick(items_a, docs_a), [d for d in docs_a if d in set(shared)])
    db = stats.by_document(pick(items_b, docs_b), [d for d in docs_b if d in set(shared)])
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(draws):
        idx = rng.integers(0, len(da), len(da))
        out.append(stats._tgf(da[idx].sum(axis=0), w) - stats._tgf(db[idx].sum(axis=0), w))
    return len(shared), [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def damage_curves(name, rows, ts, cache):
    """Per operator and severity: drop of TGF-core (document-bootstrap interval) on one test set."""
    docs = [r["doc_id"] for r in rows]
    base = R.per_sentence_counts(rows, [r["graph"] for r in rows], ts, cache)
    pool = sorted({c for r in rows for c in R._events(r["graph"])})
    out = {}
    for op in NON_SPEECH_VISIBLE + ZERO_OPS:
        changed = R.perturb_set(rows, op, pool)
        order = sorted(changed, key=lambda i: random.Random(f"{config.SEED}|order|{op}|{rows[i]['uid']}").random())
        fresh = {i: R.per_sentence_counts([rows[i]], [changed[i]], ts, cache)[0] for i in changed}
        drops, cis = [], []
        for sev in config.SEVERITIES:
            hit = set(order[:math.ceil(sev * len(order))])
            items = [fresh[i] if i in hit else base[i] for i in range(len(rows))]
            drops.append(round(tgf(base) - tgf(items), 4))
            cis.append(stats.doc_bootstrap_drop(base, items, docs, CORE, DRAWS, config.SEED))
        out[op] = {"group": O.GROUP[op], "eligible": len(order), "drops": drops, "ci": cis,
                   "spearman": stats.spearman(list(config.SEVERITIES), drops)}
    return out


def main():
    out_dir = config.results_dir("01_perturbation")
    cache_path = out_dir / f"anchors_pools{SUFFIX}.pkl"
    cache = {}
    if cache_path.exists():
        with open(cache_path, "rb") as f:
            cache = pickle.load(f)
    ts = T.TextSide()
    with open(config.FROZEN_WEIGHTS_FILE) as f:
        v1w = json.load(f)["weights"]

    # ---- (a) dataset table
    rel = [{"text": r["text"], "graph": r["graph"], "doc_id": r["file"]} for r in sets.release_gold_all()]
    v1, v2 = sets.v1_all(), sets.v2_all()
    v1docs = {r["doc_id"] for r in v1}
    groups = {"release gold": rel,
              "release gold, without the spoken narrative (file 0004)": [r for r in rel if r["doc_id"] != SPOKEN],
              "project v1": v1, "project v2": v2,
              "project v2, documents shared with v1": [r for r in v2 if r["doc_id"] in v1docs]}
    table, per = {}, {}
    for k, rows in groups.items():
        core, per[k] = dataset_row(rows, ts, cache, CORE)
        old = T.scores(*T.collect([(r["text"], r["graph"]) for r in rows], ts, cache), v1w)
        core["TGF_95_doc"] = doc_ci(per[k], [r["doc_id"] for r in rows], CORE)
        table[k] = {"sentences": len(rows), "core": core, "V1_TGF": old["TGF"], "SAY_F": core["SAY"]["F"],
                    "SAY_support": core["SAY"]["S"]}
    c1_rel = independent_diff_ci(per["project v2"], per["release gold"], CORE)
    n_shared, c1_v1 = shared_doc_diff_ci(per["project v2, documents shared with v1"],
                                         [r["doc_id"] for r in groups["project v2, documents shared with v1"]],
                                         [it for it, r in zip(per["project v1"], v1) if r["doc_id"] in {x["doc_id"] for x in groups["project v2, documents shared with v1"]}],
                                         [r["doc_id"] for r in v1 if r["doc_id"] in {x["doc_id"] for x in groups["project v2, documents shared with v1"]}],
                                         CORE)
    differences = {"v2 - release gold (independent sentence bootstrap)": c1_rel,
                   f"v2 - v1 on {n_shared} shared documents (same documents drawn)": c1_v1,
                   "v1 - release gold (reported, not decisive)": independent_diff_ci(per["project v1"], per["release gold"], CORE)}
    docs_of = lambda rows: [r["doc_id"] for r in rows]  # noqa: E731
    differences["v2 - release gold (independent DOCUMENT bootstrap)"] = independent_doc_diff_ci(
        per["project v2"], docs_of(v2), per["release gold"], docs_of(rel), CORE)
    differences["v1 - release gold (independent DOCUMENT bootstrap)"] = independent_doc_diff_ci(
        per["project v1"], docs_of(v1), per["release gold"], docs_of(rel), CORE)

    # ---- (b) injected errors on both test sets
    curves = {"T-ours": damage_curves("T-ours", sets.t_ours(), ts, cache),
              "T-release": damage_curves("T-release", sets.t_release(), ts, cache)}
    with open(cache_path, "wb") as f:
        pickle.dump(cache, f)

    # ---- decision
    c2_ours = sum(1 for o in NON_SPEECH_VISIBLE if curves["T-ours"][o]["ci"][2][0] > 0)
    c2_rel = sum(1 for o in NON_SPEECH_VISIBLE if curves["T-release"][o]["drops"][2] >= 0)
    c3 = all(all(abs(d) < 1e-12 for d in curves[s][o]["drops"]) for s in curves for o in ZERO_OPS)
    c4 = sum(1 for o in NON_SPEECH_VISIBLE if (curves["T-ours"][o]["spearman"] or 0) >= 0.9)
    crit = {"C1 v2 above release gold": c1_rel[0] > 0, "C1 v2 above v1 on shared documents": c1_v1[0] > 0,
            f"C2 T-ours: operators with CI above 0 at 25 % ({c2_ours} of 11) >= 9": c2_ours >= 9,
            f"C2 T-release: operators with drop >= 0 at 25 % ({c2_rel} of 11) >= 9": c2_rel >= 9,
            "C3 blind and invariance exactly 0 on both sets": c3,
            f"C4 T-ours: Spearman >= 0.9 for {c4} of 11 operators (>= 9)": c4 >= 9}
    result = {"weights": CORE, "datasets": table, "differences": differences, "damage": curves,
              "criteria": crit, "adopt_TGF_core": all(crit.values())}
    (out_dir / f"core{SUFFIX}.json").write_text(json.dumps(result, indent=1))
    write_md(result, out_dir / f"core{SUFFIX}.md")
    print((out_dir / f"core{SUFFIX}.md").read_text())


def write_md(r, path):
    L = ["# 01d: TGF-core (NAME NUM NEG EVT, equal weights) on the UMR release and on our data", "",
         "## Datasets (TGF-core [95 % sentence-bootstrap interval] and {95 % DOCUMENT-bootstrap interval}; F per category; V1 beside; speech as a diagnostic)",
         "| graphs | sentences | TGF-core | NAME | NUM | NEG | EVT | V1 TGF | SAY F | SAY support | senses valid | roles valid | aspect | modal |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in r["datasets"].items():
        c = v["core"]
        L.append(f"| {k} | {v['sentences']:,} | {c['TGF']} [{c['TGF_95'][0]}, {c['TGF_95'][1]}] {{{c['TGF_95_doc'][0]}, {c['TGF_95_doc'][1]}}} | "
                 + " | ".join(str(c[x]["F"]) for x in ("NAME", "NUM", "NEG", "EVT"))
                 + f" | {v['V1_TGF']} | {v['SAY_F']} | {v['SAY_support']} | {c['validity']['senses']} | "
                 f"{c['validity']['roles']} | {c['completeness']['aspect']} | {c['completeness']['modal']} |")
    L += ["", "## Differences (95 % interval)"] + [f"- {k}: {v}" for k, v in r["differences"].items()]
    for s, cv in r["damage"].items():
        L += ["", f"## Injected errors on {s} (drop of TGF-core at 5/10/25/50 %; interval at 25 %)",
              "| operator | group | eligible | drops | CI at 25 % | Spearman |", "|---|---|---|---|---|---|"]
        for op, x in cv.items():
            L.append(f"| {op} | {x['group']} | {x['eligible']} | {' / '.join(f'{d:.3f}' for d in x['drops'])} | "
                     f"[{x['ci'][2][0]:.3f}, {x['ci'][2][1]:.3f}] | {x['spearman']} |")
    L += ["", "## Decision rule (README 01d)", "| criterion | holds |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in r["criteria"].items()]
    L += ["", f"**Adopt TGF-core by the rule: {r['adopt_TGF_core']}**"]
    path.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
