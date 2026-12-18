"""Experiment 01a: does TGF react to damage in the right category and in proportion?

    venv/bin/python comparison/01_perturbation/run.py [--ops NAME-del,NEG-drop] [--sets T-ours] [--no-smatch]

Material: gold graphs of T-ours (311) and T-release (61); the text is never touched.
Severity s = share of the ELIGIBLE sentences (those with a target for the operator) that get one unit
of damage; the damaged sentences of a smaller severity are a subset of those of a larger one, and a
sentence is damaged the same way at every severity (seeded by operator and uid), so curves are nested.
TGF weights are the FROZEN pooled ones (evaluation/tgf/results/full.json); experiment 01b studies them.
Writes comparison/results/<date>/01_perturbation/{cells.json, who_sees_what.md}.
"""

import argparse
import json
import math
import os
import pickle
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(HERE))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import config  # noqa: E402
import sets  # noqa: E402
import scorer  # noqa: E402
import operators as O  # noqa: E402
from stats import spearman, doc_bootstrap_drop  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402


def frozen_weights():
    with open(config.FROZEN_WEIGHTS_FILE) as f:
        return json.load(f)["weights"]


def per_sentence_counts(rows, graphs, ts, cache):
    """One count table per sentence: {cat: [text anchors, recalled, graph anchors, supported]}."""
    out = []
    for row, graph in zip(rows, graphs):
        T.collect([(row["text"], graph)], ts, cache, out)
    return out


def sum_counts(items):
    cnt = {c: [0, 0, 0, 0] for c in T.CATS}
    for one in items:
        for c in T.CATS:
            for i in range(4):
                cnt[c][i] += one[c][i]
    return cnt


def category_f(cnt):
    out = {}
    for c in T.CATS:
        t, r, g, s = cnt[c]
        R = r / t if t else 1.0
        S = s / g if g else 1.0
        out[c] = 2 * R * S / (R + S) if R + S else 0.0
    return out


def perturb_set(rows, op, event_pool):
    """{index: perturbed graph} for every eligible sentence (one fixed damage per sentence)."""
    out = {}
    for i, row in enumerate(rows):
        rng = random.Random(f"{config.SEED}|{op}|{row['uid']}")
        new = O.apply(row["graph"], op, rng, event_pool)
        if new is not None and new != row["graph"]:
            out[i] = new
        elif new is not None and op in ("RENAME-vars", "REORDER"):
            out[i] = new      # invariance controls may legitimately produce an identical string
    return out


def run_set(name, rows, release, ts, cache, ops, weights, do_smatch):
    gold = [r["graph"] for r in rows]
    docs = [r["doc_id"] for r in rows]
    base_items = per_sentence_counts(rows, gold, ts, cache)
    base_cnt = sum_counts(base_items)
    base_tgf = T.tgf_only(base_cnt, weights)
    base_f = category_f(base_cnt)
    base_sm = scorer.smatch_views(gold, gold, release) if do_smatch else None
    pool = sorted({c for r in rows for c in _events(r["graph"])})
    cells = []
    for op in ops:
        changed = perturb_set(rows, op, pool)
        order = sorted(changed, key=lambda i: random.Random(f"{config.SEED}|order|{op}|{rows[i]['uid']}").random())
        pert_items = {i: per_sentence_counts([rows[i]], [changed[i]], ts, cache)[0] for i in changed}
        for sev in config.SEVERITIES:
            k = math.ceil(sev * len(order)) if order else 0
            hit = set(order[:k])
            graphs = [changed[i] if i in hit else gold[i] for i in range(len(rows))]
            items = [pert_items[i] if i in hit else base_items[i] for i in range(len(rows))]
            cnt = sum_counts(items)
            f = category_f(cnt)
            cell = {"set": name, "op": op, "group": O.GROUP[op], "expected": O.EXPECTED[op],
                    "severity": sev, "eligible": len(order), "perturbed": k,
                    "TGF": round(T.tgf_only(cnt, weights), 4),
                    "dTGF": round(base_tgf - T.tgf_only(cnt, weights), 4),
                    "dF": {c: round(base_f[c] - f[c], 4) for c in T.CATS}}
            cell["dTGF_ci"] = doc_bootstrap_drop(base_items, items, docs, weights, config.BOOTSTRAP_DRAWS, config.SEED)
            if do_smatch and k:
                sm = scorer.smatch_views(graphs, gold, release)
                cell["dSmatch"] = round(base_sm["plain"] - sm["plain"], 4)
                cell["dSmatch_agnostic"] = round(base_sm["role_agnostic"] - sm["role_agnostic"], 4)
            elif do_smatch:
                cell["dSmatch"] = cell["dSmatch_agnostic"] = 0.0
            cells.append(cell)
        print(f"{name:10} {op:12} eligible {len(order):3}  dTGF@50% {cells[-1]['dTGF']:+.4f}", flush=True)
    return {"baseline_TGF": round(base_tgf, 4), "baseline_F": {c: round(v, 4) for c, v in base_f.items()},
            "baseline_smatch": base_sm}, cells


def _events(graph):
    import re
    import penman
    from penman.models.noop import model as NOOP
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return []
    return [c for _, _, c in g.instances() if isinstance(c, str) and re.search(r"-\d\d$", c)
            and not T.ABSTRACT.search(c)]


def judge(cells, base):
    """Per (set, operator): monotonic? intended category? never above the original?"""
    rows = []
    for (s, op) in sorted({(c["set"], c["op"]) for c in cells}):
        cs = sorted([c for c in cells if c["set"] == s and c["op"] == op], key=lambda c: c["severity"])
        drops = [c["dTGF"] for c in cs]
        top = cs[-1]
        if top["eligible"] == 0:
            verdict = "not eligible (no target in this set)"
        elif top["group"] == "TGF-visible":
            best = max(top["dF"], key=top["dF"].get)
            verdict = "intended category moves most" if best == top["expected"] or \
                top["dF"][top["expected"]] >= max(top["dF"].values()) - 1e-9 else f"largest drop in {best}"
        elif top["group"] == "TGF-blind":
            verdict = "blind as designed" if abs(top["dTGF"]) < 0.002 else "NOT blind"
        else:
            # TGF must be exactly invariant. Smatch is a hill-climbing search, so a reorder can move it a
            # little (its noise floor): reported, not counted as a failure of TGF.
            verdict = "invariant (TGF exactly 0)" if all(d == 0 for d in drops) else "INVARIANCE BROKEN"
            if top.get("dSmatch") or top.get("dSmatch_agnostic"):
                verdict += f"; Smatch search noise {top.get('dSmatch')}/{top.get('dSmatch_agnostic')}"
        rows.append({"set": s, "op": op, "group": top["group"], "eligible": top["eligible"],
                     "dTGF": drops, "spearman": spearman([c["severity"] for c in cs], drops),
                     "never_above_original": all(d >= -1e-9 for d in drops),
                     "dSmatch@50": top.get("dSmatch"), "dSmatchAgn@50": top.get("dSmatch_agnostic"),
                     "dTGF_ci@50": top["dTGF_ci"], "verdict": verdict})
    return rows


def write_table(rows, path):
    lines = ["| set | operator | group | eligible | dTGF @5/10/25/50 % | Spearman | dSmatch @50 % | dSmatch role-agn. @50 % | verdict |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        sp = "n/a" if r["spearman"] is None else f"{r['spearman']:.2f}"
        lines.append(f"| {r['set']} | {r['op']} | {r['group']} | {r['eligible']} | "
                     f"{' / '.join(f'{d:.3f}' for d in r['dTGF'])} | {sp} | {r['dSmatch@50']} | "
                     f"{r['dSmatchAgn@50']} | {r['verdict']}{'' if r['never_above_original'] else ' (ABOVE ORIGINAL)'} |")
    path.write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ops", default="")
    ap.add_argument("--sets", default="T-ours,T-release")
    ap.add_argument("--no-smatch", action="store_true")
    args = ap.parse_args()
    ops = args.ops.split(",") if args.ops else list(O.OPERATORS)
    out = config.results_dir("01_perturbation")
    cache_path = out / "anchors_test_sets.pkl"
    cache = {}
    if cache_path.exists():
        with open(cache_path, "rb") as f:
            cache = pickle.load(f)
    ts = T.TextSide()
    weights = frozen_weights()
    data = {"T-ours": (sets.t_ours(), False), "T-release": (sets.t_release(), True)}
    allcells, base = [], {}
    for name in args.sets.split(","):
        rows, release = data[name]
        base[name], cells = run_set(name, rows, release, ts, cache, ops, weights, not args.no_smatch)
        allcells += cells
    with open(cache_path, "wb") as f:
        pickle.dump(cache, f)
    judged = judge(allcells, base)
    suffix = "" if not args.ops and args.sets == "T-ours,T-release" else "_partial"
    (out / f"cells{suffix}.json").write_text(json.dumps({"weights": weights, "baseline": base, "cells": allcells,
                                                         "judged": judged}, indent=1))
    write_table(judged, out / f"who_sees_what{suffix}.md")
    print((out / f"who_sees_what{suffix}.md").read_text())


if __name__ == "__main__":
    main()
