"""Experiment 02b: TGF-core (rules 1.1) of EVERY gold sentence of the release, duplicates kept (627 blocks, 94 files),
beside v2 (same function, same bootstrap over documents).

    venv/bin/python comparison/02_tgf_on_data/release_all_gold.py
"""
import importlib.util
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

spec = importlib.util.spec_from_file_location("prep", ROOT / "umr_data/prepare_data.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}


def gold_rows():
    rows = []
    for f in sorted((ROOT / "umr_data/data/english").glob("*.umr")):
        for lines in P.read_blocks(f):
            b = P.parse_block(lines)
            if b["tier"] == "gold" and b["text"] and b["sent_graph"] and "umr-empty" not in b["sent_graph"]:
                rows.append({"text": b["text"], "graph": b["sent_graph"], "doc_id": f.stem})
    return rows


def run(rows, ts):
    per = []
    cnt, val = T.collect([(r["text"], r["graph"]) for r in rows], ts, {}, per)
    res = T.scores(cnt, val, CORE)
    D = stats.by_document(per, [r["doc_id"] for r in rows])
    rng = np.random.default_rng(config.SEED)
    b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    return res, per, D, [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)]


def main():
    T.set_rules("1.1")
    ts = T.TextSide()
    rel = gold_rows()
    out = {}
    sides = {"release gold with duplicates": rel, "release gold deduplicated (414)": [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()], "ours v2": sets.v2_all()}
    store = {}
    for k, rows in sides.items():
        res, per, D, ci = run(rows, ts)
        store[k] = D
        out[k] = {"sentences": len(rows), "documents": len({r["doc_id"] for r in rows}), "TGF_core": round(res["TGF"], 3), "doc_ci": ci,
                  "F": {c: round(res[c]["F"], 3) for c in ("NAME", "NUM", "NEG", "EVT")},
                  "anchors": {c: res[c]["text"] if "text" in res[c] else None for c in ("NAME", "NUM", "NEG", "EVT")}}
    rng = np.random.default_rng(config.SEED)
    A, B = store["ours v2"], store["release gold with duplicates"]
    d = [stats._tgf(A[rng.integers(0, len(A), len(A))].sum(axis=0), CORE) - stats._tgf(B[rng.integers(0, len(B), len(B))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    out["v2 minus release with duplicates (independent document bootstrap)"] = [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]
    (config.results_dir("02_tgf_on_data") / "release_all_gold.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
