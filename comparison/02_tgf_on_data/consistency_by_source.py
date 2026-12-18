"""Experiment 01y: is the fidelity of our data consistent across text sources? TGF-C (rules 4.1) of v3 (200 documents, by source) and of the expansion
(719 documents of unrevised parser output, by source group), with a document bootstrap inside each source.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/consistency_by_source.py
Output: results/<date>/02_tgf_on_data/consistency_by_source.json
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import analysis_data_line as A  # noqa: E402
import config  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402


def main():
    ts = T.TextSide()
    cache = {}
    g = {name: rows for name, rows, _ in A.groups()}
    src_v3 = {d["doc_id"]: d["source"] for d in map(json.loads, open(ROOT / "dataset/data/v3/reviewed/documents.jsonl"))}
    src_ex = {d["doc_id"]: d["group"] for d in json.load(open(ROOT / "dataset/data/v3/expansion/doc_ids.json"))}
    out = {}
    for name, key, smap in (("v3_reviewed", "ours_v3_reviewed", src_v3), ("expansion_unrevised", "expansion_unrevised_parser_output", src_ex)):
        rows = g[key]
        per, val = A.per_counts(rows, ts, "3.0", cache)
        out[name] = {}
        for s in sorted(set(smap.values())):
            idx = [i for i, r in enumerate(rows) if smap.get(r["doc_id"]) == s]
            if not idx:
                continue
            b = A.score_block([per[i] for i in idx], val, [rows[i]["doc_id"] for i in idx], "4.1")
            out[name][s] = {"sentences": len(idx), "documents": len({rows[i]["doc_id"] for i in idx}), "TGF_C": b["TGF_C"], "ci": b["ci"],
                            "F": {c: b["cats"][c]["F"] for c in b["cats"]}}
            print(name, s, json.dumps(out[name][s]), flush=True)
        (config.results_dir("02_tgf_on_data") / "consistency_by_source.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
