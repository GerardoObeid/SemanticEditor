"""Experiment 01s: placed negation (rules 3.2) against rules 3.0 on v3, the expansion and the release gold; lists the negations that 3.2 flags
(rule and predictions: comparison/01_perturbation/README.md, 01s).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 NUM30_SNAPSHOT=<dir> venv/bin/python comparison/02_tgf_on_data/neg32_compare.py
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
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import num30_compare as C  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}


def groups():
    v3 = C.load_jsonl("dataset/data/v3/sentences.jsonl")
    ex = C.load_jsonl("dataset/data/expansion/model_output/sentences.jsonl", drop_excluded=True)
    rel = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()]
    seen, dedup = set(), []
    for r in rel:
        if r["text"] not in seen:
            seen.add(r["text"]); dedup.append(r)
    return {"v3": v3, "expansion": ex, "release_gold_dedup": dedup}


def run(rows, ts, rules, cache):
    T.set_rules(rules)
    per = []
    T.collect([(r["text"], r["graph"]) for r in rows], ts, cache, per)
    return per


def main():
    ts = T.TextSide()
    out, flagged = {}, {}
    for name, rows in groups().items():
        rows = [r for r in rows if r.get("text") and r.get("graph")]
        cache = {}
        p32 = run(rows, ts, "3.2", cache)      # first: its text anchors (with the head lemmas) are reused by 3.0
        p30 = run(rows, ts, "3.0", cache)
        docs = [r.get("doc_id") or str(r.get("uid") or r.get("id") or i).split("-")[0] for i, r in enumerate(rows)]
        row = {"sentences": len(rows)}
        for lab, per in (("3.0", p30), ("3.2", p32)):
            D = stats.by_document(per, docs)
            tot = np.sum([[o["NEG"][i] for i in range(4)] for o in per], axis=0)
            R, S = tot[1] / max(tot[0], 1), tot[3] / max(tot[2], 1)
            rng = np.random.default_rng(config.SEED)
            b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
            row[lab] = {"NEG_counts": [int(x) for x in tot], "NEG_F": round(float(2 * R * S / (R + S + 1e-9)), 4),
                        "TGF_C": round(float(stats._tgf(D.sum(axis=0), CORE)), 4), "TGF_C_95": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)]}
        fl = [i for i, (a, b) in enumerate(zip(p30, p32)) if a["NEG"] != b["NEG"]]
        row["sentences_flagged"] = len(fl)
        row["negations_t"] = int(sum(o["NEG"][0] for o in p30))
        out[name] = row
        flagged[name] = [{"id": rows[i].get("id") or rows[i].get("uid") or rows[i].get("sent_id") or i, "text": rows[i]["text"], "graph": rows[i]["graph"],
                          "NEG_3.0": p30[i]["NEG"], "NEG_3.2": p32[i]["NEG"]} for i in fl]
        print(name, json.dumps(row), flush=True)
    d = config.results_dir("02_tgf_on_data")
    (d / "neg32_compare.json").write_text(json.dumps(out, indent=1))
    (d / "neg32_flagged.json").write_text(json.dumps(flagged, indent=1))


if __name__ == "__main__":
    main()
