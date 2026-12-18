"""Experiment 01i: number rules 1.3 against rules 1.1 (rule and prediction in README.md, written first).
Text anchors: GLiNER names are computed once; the NUM list is recomputed with spaCy only under each rule (names do not depend on number rules).

    venv/bin/python comparison/01_perturbation/num13.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import spacy

os.environ["TGF_RULES"] = "1.3"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import core  # noqa: E402  (sets rules 1.3 on import)
import config  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = core.CORE


def spacy_only():
    ts = T.TextSide.__new__(T.TextSide)
    ts.nlp = spacy.load("en_core_web_sm")
    ts.gl = type("G", (), {"predict_entities": lambda self, t, labels=None, threshold=0: []})()
    return ts


def table(rows, ts_real, fast, rules):
    T.set_rules("1.1")
    docs = [r["doc_id"] for r in rows]
    cache = {}
    per = []
    # names and everything except NUM from the real extractor under 1.1; NUM spliced from the fast extractor under `rules`
    for r in rows:
        ta, lem, tx = ts_real.anchors(r["text"])
        cache[r["text"]] = (ta, lem, tx)
    base = dict(cache)
    T.set_rules(rules)
    for r in rows:
        ta, lem, tx = cache[r["text"]]
        new = dict(ta)
        new["NUM"] = fast.anchors(r["text"])[0]["NUM"]
        cache[r["text"]] = (new, lem, tx)
    cnt, val = T.collect([(r["text"], r["graph"]) for r in rows], None, cache, per)
    res = T.scores(cnt, val, CORE)
    return res, per, docs, base


def main():
    ts_real, fast = T.TextSide(), spacy_only()
    release = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()]
    v2 = sets.v2_all()
    out, per_all = {}, {}
    for name, rows in {"v2": v2, "release gold": release}.items():
        for rules in ("1.1", "1.3"):
            res, per, docs, _ = table(rows, ts_real, fast, rules)
            n = res["NUM"]
            out[f"{name} | {rules}"] = {"TGF_core": round(res["TGF"], 3), "NUM_F": round(n["F"], 3), "NUM_R": round(n["R"], 3), "NUM_S": round(n["S"], 3),
                                        "text_numbers": n["text"], "graph_numbers": n["graph"],
                                        "doc_ci": core.doc_ci(per, docs, CORE)}
            per_all[(name, rules)] = (per, docs)
            print(name, rules, out[f"{name} | {rules}"], flush=True)
    for rules in ("1.1", "1.3"):
        a, b = per_all[("v2", rules)], per_all[("release gold", rules)]
        out[f"v2 minus release | {rules}"] = core.independent_doc_diff_ci(a[0], a[1], b[0], b[1], CORE)
        print("diff", rules, out[f"v2 minus release | {rules}"], flush=True)
    # P3: NUM-del on T-ours under rules 1.3 (real extractor, 311 sentences)
    T.set_rules("1.3")
    core.NON_SPEECH_VISIBLE[:] = ["NUM-del"]
    core.ZERO_OPS[:] = []
    curves = core.damage_curves("T-ours", sets.t_ours(), ts_real, {})
    out["NUM-del on T-ours under 1.3"] = curves["NUM-del"]
    print("NUM-del", curves["NUM-del"], flush=True)
    (config.results_dir("01_perturbation") / "num13.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
