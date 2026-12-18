"""Experiment 02: TGF-core (rules 1.1) of the v2 adapter's stored parse of T-ours, beside the gold of the same sentences.
Descriptive: no decision rule. Predictions are read, not produced; nothing here calls a model.

    venv/bin/python comparison/02_tgf_on_data/run.py
Output: results/<date>/02_tgf_on_data/tgf_on_parser.{json,md}
"""

import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/01_perturbation"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import config  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
CATS4 = ("NAME", "NUM", "NEG", "EVT")


def counts(pairs, ts):
    per = []
    cnt, val = T.collect(pairs, ts, {}, per)
    return cnt, val, per


def doc_ci(per, docs, draws=config.BOOTSTRAP_DRAWS):
    D = stats.by_document(per, docs)
    rng = np.random.default_rng(config.SEED)
    out = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(draws)]
    return [round(float(np.percentile(out, 2.5)), 3), round(float(np.percentile(out, 97.5)), 3)]


def main():
    T.set_rules("1.1")
    inputs = config.results_dir("00_common") / "inputs"
    parsed = {r["uid"]: r for r in map(json.loads, open(inputs / "v2_adapter_T-ours_predictions.jsonl"))}
    rows = sets.t_ours()
    ts = T.TextSide()
    unreadable = 0
    pred_graphs = []
    for r in rows:
        g = (parsed.get(r["uid"]) or {}).get("constrained") or ""
        try:
            import penman
            penman.decode(g)
        except Exception:
            unreadable += 1
        pred_graphs.append(g)
    docs = [r["doc_id"] for r in rows]
    cnt_p, val_p, per_p = counts([(r["text"], g) for r, g in zip(rows, pred_graphs)], ts)
    cnt_g, val_g, per_g = counts([(r["text"], r["graph"]) for r in rows], ts)
    sp, sg = T.scores(cnt_p, val_p, CORE), T.scores(cnt_g, val_g, CORE)
    out = {"sentences": len(rows), "documents": len(set(docs)), "unreadable_predictions": unreadable,
           "parser": {"TGF_core": sp["TGF"], "interval_documents": doc_ci(per_p, docs),
                      "per_category": {c: {k: sp[c][k] for k in ("text", "graph", "R", "S", "F")} for c in CATS4},
                      "validity": sp["validity"], "completeness": sp["completeness"]},
           "gold": {"TGF_core": sg["TGF"], "interval_documents": doc_ci(per_g, docs),
                    "per_category": {c: {k: sg[c][k] for k in ("text", "graph", "R", "S", "F")} for c in CATS4},
                    "validity": sg["validity"], "completeness": sg["completeness"]}}
    by_doc = {}
    for d in sorted(set(docs)):
        idx = [i for i, x in enumerate(docs) if x == d]
        cp = {c: [sum(per_p[i][c][k] for i in idx) for k in range(4)] for c in T.CATS}
        cg = {c: [sum(per_g[i][c][k] for i in idx) for k in range(4)] for c in T.CATS}
        by_doc[d] = {"sentences": len(idx), "parser": T.tgf_only(cp, CORE), "gold": T.tgf_only(cg, CORE)}
    out["per_document"] = by_doc
    sent = [T.sentence_tgf({c: per_p[i][c] for c in T.CATS}, CORE) for i in range(len(rows))]
    out["sentence_level"] = {"defined": sum(s is not None for s in sent),
                             "perfect": sum(1 for s in sent if s is not None and s >= 0.999),
                             "below_0.5": sum(1 for s in sent if s is not None and s < 0.5)}
    path = config.results_dir("02_tgf_on_data")
    (path / "tgf_on_parser.json").write_text(json.dumps(out, indent=1))
    L = ["# 02: TGF-core (rules 1.1) of the v2 adapter's parse of T-ours (311 sentences, 18 documents)", "",
         f"- parser TGF-core **{out['parser']['TGF_core']}** {out['parser']['interval_documents']} (document bootstrap); gold of the same sentences "
         f"{out['gold']['TGF_core']} {out['gold']['interval_documents']}; unreadable predictions {unreadable}",
         "", "| category | text anchors | parser F (R / S) | gold F |", "|---|---|---|---|"]
    for c in CATS4:
        p, g = out["parser"]["per_category"][c], out["gold"]["per_category"][c]
        L.append(f"| {c} | {p['text']} | {p['F']} ({p['R']} / {p['S']}) | {g['F']} |")
    L += ["", f"validity parser {out['parser']['validity']}, completeness {out['parser']['completeness']}", "",
          f"sentence level: {out['sentence_level']}", "", "| document | sentences | parser | gold |", "|---|---|---|---|"]
    L += [f"| {d} | {v['sentences']} | {v['parser']} | {v['gold']} |" for d, v in by_doc.items()]
    L.append("")
    L.append("**Read the per-document column with care.** Documents of 5 to 40 sentences often have 1 or 2 anchors in a category (one number, one name). "
             "One mismatch there makes that category's F zero and the geometric mean drops the whole document to about 0.03, even for the GOLD graph "
             "(d0020: the graph has a number the text lacks; d0105: 2 text names, none in the graph; d0217: 1 text number not matched). "
             "Those rows show small-count instability, not low quality. Corpus-level and per-category numbers are the ones to use.")
    (path / "tgf_on_parser.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
