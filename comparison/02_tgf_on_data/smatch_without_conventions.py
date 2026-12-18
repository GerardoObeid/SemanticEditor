"""Experiment 01aa (exploratory): how much of the Smatch gap is convention? Smatch of Model_Our_UMR and Model_UMR on both tests after removing, on BOTH sides,
(A) the attributes that are pure convention (:aspect :modal-strength :mode :refer-person :refer-number) and
(B) A plus the edges :quote and :modal-predicate with the sub-graphs only they reach (say-01 wrapper, modal wiring).
Same sentences as matrix_v3test.py (one release-test sentence left out). Not a pre-registered analysis; one seed.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/smatch_without_conventions.py
(C) only the :quote edge, keeping every attribute; (D) equivalent forms only: :quote edges and the abstract say-91 wrapper at the top, keeping every attribute; (E) D + :reason read as :cause (rewrite R11 of our guidelines).
Output: results/<date>/02_tgf_on_data/smatch_without_conventions.json
"""
import json, sys
from pathlib import Path
import numpy as np
import penman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "."):
    sys.path.insert(0, str(ROOT / p))
import config, scorer  # noqa: E402

M = "models/sentence_parser/"
EXCLUDE = {"english_umr-0193:116:wb.eng_0002.117"}
TESTS = {"T-ours": {"Model_Our_UMR": M + "2026-12-14_our_v3_2712/predictions_on_T-ours.jsonl", "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-ours-v3.jsonl"},
         "T-release": {"Model_Our_UMR": M + "2026-12-14_our_v3_2712/predictions_on_T-release.jsonl", "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-release.jsonl"}}
ATTR = {":aspect", ":modal-strength", ":mode", ":refer-person", ":refer-number"}
EDGE = {":quote", ":modal-predicate"}


def unwrap(g, graph, rename=False):
    """(D) equivalent forms only: drop :quote edges and the abstract say-91 wrapper at the top (unknown speaker :ARG0, content :ARG1) keeping its content.
    Every attribute stays."""
    tr = [t for t in g.triples if t[1] != ":quote"]
    if rename:  # (E) documented rewrites R11 of our guidelines that the release needs: :reason is our :cause
        tr = [(a, ":cause" if r == ":reason" else r, b) for a, r, b in tr]
    inst = {s: t for s, r, t in tr if r == ":instance"}
    top = g.top
    if inst.get(top) == "say-91":
        arg1 = [t for s, r, t in tr if s == top and r == ":ARG1" and t in inst]
        if len(arg1) == 1:
            top = arg1[0]
            tr = [t for t in tr if t[0] != g.top]
    reach, ch = {top}, True
    while ch:
        ch = False
        for s, r, t in tr:
            if s in reach and r != ":instance" and t in inst and t not in reach:
                reach.add(t); ch = True
    tr = [t for t in tr if t[0] in reach]
    try:
        return penman.encode(penman.Graph(tr, top=top))
    except Exception:
        return graph


def strip(graph, level):
    if level == "full":
        return graph
    try:
        g = penman.decode(graph)
    except Exception:
        return graph
    if level in ("D", "E"):
        return unwrap(g, graph, level == "E")
    tr = [t for t in g.triples if level == "C" or t[1] not in ATTR]
    if level in ("B", "C"):
        tr = [t for t in tr if t[1] not in (EDGE if level == "B" else {":quote"})]
        reach, ch = {g.top}, True
        while ch:
            ch = False
            for s, r, t in tr:
                if s in reach and r != ":instance" and t in {x[0] for x in tr if x[1] == ":instance"} and t not in reach:
                    reach.add(t); ch = True
        tr = [t for t in tr if t[0] in reach]
    try:
        return penman.encode(penman.Graph(tr, top=g.top))
    except Exception:
        return graph


def load(path):
    return {r["uid"]: r for r in map(json.loads, open(ROOT / path)) if r["uid"] not in EXCLUDE}


if __name__ == "__main__":
    out = {}
    for tname, systems in TESTS.items():
        data = {k: load(v) for k, v in systems.items()}
        uids = sorted(data["Model_Our_UMR"])
        for level in ("full", "C", "D", "E"):
            golds = [strip(data["Model_Our_UMR"][u]["gold"], level) for u in uids]
            for sname, d in data.items():
                preds = [strip(d[u].get("constrained") or "", level) for u in uids]
                out.setdefault(tname, {}).setdefault(level, {})[sname] = round(scorer.smatch_views(preds, golds, release=True)["plain"], 4)
            o = out[tname][level]
            print(tname, level, o, "gap", round(o["Model_Our_UMR"] - o["Model_UMR"], 4), flush=True)
    (config.results_dir("02_tgf_on_data") / "smatch_without_conventions.json").write_text(json.dumps(out, indent=1))
