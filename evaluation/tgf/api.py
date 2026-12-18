"""One call to score a set of sentences with TGF-core, whatever the (PENMAN) format.

    from evaluation.tgf.api import score
    res = score(rows)                      # rows: [{"text":..., "graph":..., "doc_id": optional}]
    res["format"], res["TGF_core"], res["F"], res["relations"]

Command line (writes res.json; for per-sentence lists use comparison/02_tgf_on_data/score_file.py):
    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 \\
    venv/bin/python -m evaluation.tgf.api --input file.jsonl --out res.json [--format auto|umr|amr|penman] [--limit N]

Not PENMAN (dependency trees, JSON role frames, logical forms)? Convert to PENMAN with an adapter first; detect_format returns "unknown" for such input.
The headline rules are 1.1 (see comparison/01_perturbation/README.md). Names, numbers, negations and events are read from any PENMAN graph;
the relation table uses the profile of the detected format.
"""
import argparse
import json
import os
import sys

import numpy as np

from evaluation.tgf import metric as T
from evaluation.tgf.formats import PROFILES, detect_format
from evaluation.tgf.relmarkers import relation_table

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
CATS4 = ("NAME", "NUM", "NEG", "EVT")


def score(rows, fmt="auto", rules="1.1", relations=True, ts=None, draws=2000, seed=0):
    rows = [{"text": r["text"], "graph": r.get("graph") or "", "doc_id": r.get("doc_id") or str(i)} for i, r in enumerate(rows)]
    evidence = None
    if fmt == "auto":
        fmt, evidence = detect_format([r["graph"] for r in rows])
    out = {"format": fmt, "format_evidence": evidence, "sentences": len(rows), "rules": rules}
    if fmt == "unknown":
        out["error"] = "most graphs are not PENMAN: convert them with an adapter first"
        return out
    T.set_rules(rules)
    ts = ts or T.TextSide()
    per = []
    cnt, val = T.collect([(r["text"], r["graph"]) for r in rows], ts, {}, per)
    res = T.scores(cnt, val, CORE)
    docs = sorted({r["doc_id"] for r in rows})
    index = {d: i for i, d in enumerate(docs)}
    arr = np.array([[one[c] for c in T.CATS] for one in per], dtype=float)
    by_doc = np.zeros((len(docs),) + arr.shape[1:])
    for r, a in zip(rows, arr):
        by_doc[index[r["doc_id"]]] += a
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(draws):
        s = by_doc[rng.integers(0, len(docs), len(docs))].sum(axis=0)
        boot.append(T.tgf_only({c: [float(x) for x in s[i]] for i, c in enumerate(T.CATS)}, CORE))
    out.update({"TGF_core": res["TGF"], "doc_bootstrap_95": [round(float(np.percentile(boot, 2.5)), 3), round(float(np.percentile(boot, 97.5)), 3)],
                "documents": len(docs), "F": {c: res[c]["F"] for c in CATS4}, "R": {c: res[c]["R"] for c in CATS4}, "S": {c: res[c]["S"] for c in CATS4},
                "anchors_text_graph": {c: [res[c]["text"], res[c]["graph"]] for c in CATS4}})
    if relations:
        out["relations"] = relation_table(rows, fmt if fmt in PROFILES else "penman")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--format", default="auto")
    ap.add_argument("--rules", default="1.1")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    rows = []
    for line in open(a.input):
        r = json.loads(line)
        rows.append({"text": r["text"], "graph": r.get("graph"), "doc_id": r.get("doc_id")})
        if a.limit and len(rows) >= a.limit:
            break
    res = score(rows, a.format, a.rules)
    json.dump(res, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "relations"}, indent=1))


if __name__ == "__main__":
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    main()
