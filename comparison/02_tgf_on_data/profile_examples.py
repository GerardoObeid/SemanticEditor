"""Worked example: the full profile (content C, role agreement A, edge support L, link recall) for ONE document of ours and ONE of the release.
Descriptive, not a result: one document each. Rules 1.1.

    venv/bin/python comparison/02_tgf_on_data/profile_examples.py
"""

import json
import os
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import config  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import relations as REL  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
OURS_DOC = "d0295"


def profile(ts, side, pairs):
    cnt, val = T.collect(pairs, ts, {}, [])
    sc = T.scores(cnt, val, CORE)
    vec = np.sum([np.array(side.counts(t, g)["LINK"] + side.counts(t, g)["ROLE"], dtype=float) for t, g in pairs], axis=0)
    link = REL.link_scores(list(vec[:4]))
    return {"C": sc["TGF"], "categories": {c: {k: sc[c][k] for k in ("text", "graph", "R", "S", "F")} for c in ("NAME", "NUM", "NEG", "EVT")},
            "A_role_agreement": round(vec[5] / vec[4], 3) if vec[4] else None, "A_checked": int(vec[4]),
            "L_edge_support": link["S"], "edges_judged": int(vec[2]), "link_recall": link["R"], "text_pairs": int(vec[0]),
            "validity": sc["validity"]}


def main():
    T.set_rules("1.1")
    ts = T.TextSide()
    side = REL.RelationSide(ts.nlp)
    rows = [r for r in sets.t_ours() if r["doc_id"] == OURS_DOC]
    inputs = config.results_dir("00_common") / "inputs"
    parsed = {r["uid"]: r for r in map(json.loads, open(inputs / "v2_adapter_T-ours_predictions.jsonl"))}
    rel = [{"text": r["text"], "graph": r["graph"], "doc": r["file"]} for r in sets.release_gold_all() if r["file"] != "english_umr-0004.umr"]
    sizes = Counter(r["doc"] for r in rel)
    rel_doc = max((d for d, n in sizes.items() if n <= 30), key=lambda d: sizes[d])
    rel_rows = [r for r in rel if r["doc"] == rel_doc]
    out = {f"ours {OURS_DOC}, gold ({len(rows)} sentences)": profile(ts, side, [(r["text"], r["graph"]) for r in rows]),
           f"ours {OURS_DOC}, v2 adapter parse": profile(ts, side, [(r["text"], (parsed[r["uid"]]["constrained"] or "")) for r in rows]),
           f"release {rel_doc}, gold ({len(rel_rows)} sentences)": profile(ts, side, [(r["text"], r["graph"]) for r in rel_rows])}
    path = config.results_dir("02_tgf_on_data")
    (path / "profile_examples.json").write_text(json.dumps(out, indent=1, default=float))
    for k, v in out.items():
        print("\n", k)
        print("  C", v["C"], "| A", v["A_role_agreement"], f"(checked {v['A_checked']})", "| L", v["L_edge_support"], f"(edges {v['edges_judged']})",
              "| link recall", v["link_recall"], f"(pairs {v['text_pairs']})", "| validity", v["validity"])
        for c, x in v["categories"].items():
            print(f"   {c:5s} text {x['text']:3d} graph {x['graph']:3d}  R {x['R']}  S {x['S']}  F {x['F']}")


if __name__ == "__main__":
    main()
