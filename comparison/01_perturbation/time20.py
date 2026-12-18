"""Experiment 01j: rules 2.0 (TIME category) against rules 1.1. Rule and predictions: README.md section 01j (written first).
NAME/NEG/EVT text anchors come from the real extractor (rules 1.1; they do not depend on number/time rules); NUM and TIME text anchors are recomputed with spaCy only under 2.0.

    venv/bin/python comparison/01_perturbation/time20.py
"""
import collections
import json
import os
import random
import sys
from pathlib import Path

import spacy

os.environ["TGF_RULES"] = "1.1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import core  # noqa: E402
import config  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE4 = core.CORE
CORE5 = {"NAME": 0.2, "NUM": 0.2, "NEG": 0.2, "EVT": 0.2, "TIME": 0.2, "SAY": 0.0}


def fast_extractor():
    ts = T.TextSide.__new__(T.TextSide)
    ts.nlp = spacy.load("en_core_web_sm")
    ts.gl = type("G", (), {"predict_entities": lambda self, t, labels=None, threshold=0: []})()
    return ts


def run_set(rows, ts_real, fast, rules, weights, keep_misses=False):
    T.set_rules("1.1")
    base = {r["text"]: ts_real.anchors(r["text"]) for r in rows}
    T.set_rules(rules)
    cache = {}
    for r in rows:
        ta, lem, tx = base[r["text"]]
        new = {c: list(ta.get(c, [])) for c in T.CATS}
        f = fast.anchors(r["text"])[0]
        new["NUM"] = f["NUM"]
        if rules == "2.0":
            new["TIME"] = f["TIME"]
        cache[r["text"]] = (new, lem, tx)
    per = []
    cnt, val = T.collect([(r["text"], r["graph"]) for r in rows], None, cache, per)
    res = T.scores(cnt, val, weights)
    out = {"TGF": res["TGF"], "F": {c: res[c]["F"] for c in T.CATS if c in res}, "anchors": {c: [res[c]["text"], res[c]["graph"]] for c in T.CATS if c in res},
           "doc_ci": core.doc_ci(per, [r["doc_id"] for r in rows], weights)}
    misses = []
    if keep_misses:
        for r in rows:
            ta = cache[r["text"]][0]["TIME"]
            ga = (T.graph_anchors(r["graph"]) or {}).get("TIME", [])
            m = collections.Counter(ta) - collections.Counter(ga)
            if m:
                misses.append({"id": r.get("sent_id") or r.get("uid"), "text": r["text"][:200], "missing_in_graph": list(m), "graph_time": ga, "text_time": ta})
    return out, per, misses


def main():
    ts_real, fast = T.TextSide(), fast_extractor()
    release = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()]
    v2 = sets.v2_all()
    out, per_all, miss = {}, {}, {}
    for name, rows in {"v2": v2, "release gold": release}.items():
        for tag, rules, w in (("rules 1.1, TGF-core", "1.1", CORE4), ("rules 2.0, 4 categories", "2.0", CORE4), ("rules 2.0, TGF-core+T", "2.0", CORE5)):
            res, per, m = run_set(rows, ts_real, fast, rules, w, keep_misses=(rules == "2.0" and w is CORE5))
            out[f"{name} | {tag}"] = res
            per_all[(name, tag)] = (per, [r["doc_id"] for r in rows], w)
            if m:
                miss[name] = m
            print(name, tag, res["TGF"], res["F"], res["anchors"], res["doc_ci"], flush=True)
    for tag, w in (("rules 2.0, 4 categories", CORE4), ("rules 2.0, TGF-core+T", CORE5)):
        a, b = per_all[("v2", tag)], per_all[("release gold", tag)]
        out[f"v2 minus release | {tag}"] = core.independent_doc_diff_ci(a[0], a[1], b[0], b[1], w)
        print("diff", tag, out[f"v2 minus release | {tag}"], flush=True)
    random.Random(0).shuffle(miss["v2"])
    out["sample of 30 v2 TIME misses (seed 0)"] = miss["v2"][:30]
    out["n_v2_sentences_with_TIME_misses"] = len(miss["v2"])
    d = config.results_dir("01_perturbation")
    (d / "time20.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for m in miss["v2"][:30]:
        print(m["id"], "|", m["text"][:110], "| missing:", m["missing_in_graph"], "| graph:", m["graph_time"])
    T.set_rules("1.1")


if __name__ == "__main__":
    main()
