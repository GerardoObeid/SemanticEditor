"""Experiment 03c: relation-cue recall (the part of TGF-R that needs no alignments) for the 2x2 of 03b, plus the gold of each test.
Profile umr-release for every graph (it accepts :reason and our :cause), so all systems are read the same way. Wilson intervals
treat cues as independent (they are not: same sentences), so they are optimistic. LINK/ARG recall needs alignments; the sentence
parsers do not output them, so it is NOT measured here.

    venv/bin/python comparison/02_tgf_on_data/matrix_relations.py
"""
import json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "comparison/00_common"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
from evaluation.tgf.relmarkers import relation_table  # noqa: E402

M = "models/sentence_parser/"
FILES = {"T-ours": {"v2_adapter_3876_not_in_comparison": M + "2026-12-11_v2/predictions.jsonl", "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-ours.jsonl", "Model_Our_UMR": M + "2026-12-14_our_v2_2712/predictions_on_T-ours.jsonl"},
         "T-release": {"v2_adapter_3876_not_in_comparison": M + "2026-12-11_v2/predictions_on_T-release.jsonl", "Model_UMR": M + "2026-12-14_release_clean/predictions_on_T-release.jsonl", "Model_Our_UMR": M + "2026-12-14_our_v2_2712/predictions_on_T-release.jsonl"}}
out = {}
for t, sysf in FILES.items():
    recs = {k: [json.loads(l) for l in open(ROOT / v)] for k, v in sysf.items()}
    first = next(iter(recs.values()))
    sets = {"gold": [{"text": r["text"], "graph": r["gold"]} for r in first]}
    for k, rr in recs.items():
        sets[k] = [{"text": r["text"], "graph": r.get("constrained") or ""} for r in rr]
    for k, rows in sets.items():
        tab = relation_table(rows, "umr-release")
        out[f"{k} on {t}"] = tab
        print(t, k, {f: (v["cues_in_text"], v["recall"], v["support"]) for f, v in tab.items()}, flush=True)
(config.results_dir("02_tgf_on_data") / "matrix_relations.json").write_text(json.dumps(out, indent=1))
