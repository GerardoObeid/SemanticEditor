"""Experiment 01l: label robustness (rule and predictions: README.md section 01l, written first).

    venv/bin/python comparison/01_perturbation/label_robustness.py
"""
import json
import os
import sys
from pathlib import Path

os.environ["TGF_RULES"] = "1.1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import core  # noqa: E402
import config  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf.labels import to_ours, to_release  # noqa: E402
from evaluation.tgf.relmarkers import relation_table  # noqa: E402

CORE = core.CORE


def table(rows, ts, cache):
    per = []
    cnt, val = T.collect([(r["text"], r["graph"]) for r in rows], ts, cache, per)
    res = T.scores(cnt, val, CORE)
    return res, per, [r["doc_id"] for r in rows]


def main():
    T.set_rules("1.1")
    ts, cache = T.TextSide(), {}
    release = [{"text": r["text"], "graph": r["graph"], "doc_id": r["file"]} for r in sets.release_gold_all()]
    v3 = [json.loads(l) for l in open(ROOT / "dataset/data/v3/sentences.jsonl")]
    v3 = [{"text": r["text"], "graph": r["graph"], "doc_id": r["doc_id"]} for r in v3]
    worlds = {"release (release labels, raw)": release, "release converted to our labels": [{**r, "graph": to_ours(r["graph"])} for r in release],
              "v3 (our labels, raw)": v3, "v3 converted to release labels": [{**r, "graph": to_release(r["graph"])} for r in v3]}
    out, per = {}, {}
    for k, rows in worlds.items():
        res, p, docs = table(rows, ts, cache)
        per[k] = (p, docs)
        out[k] = {"TGF_core": res["TGF"], "F": {c: res[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")},
                  "anchors": {c: [res[c]["text"], res[c]["graph"]] for c in ("NAME", "NUM", "NEG", "EVT")}, "doc_ci": core.doc_ci(p, docs, CORE)}
        print(k, out[k]["TGF_core"], out[k]["F"], out[k]["doc_ci"], flush=True)
    for name, a, b in (("our labels: v3 minus release converted", "v3 (our labels, raw)", "release converted to our labels"),
                       ("release labels: v3 converted minus release raw", "v3 converted to release labels", "release (release labels, raw)"),
                       ("mixed (as before): v3 raw minus release raw", "v3 (our labels, raw)", "release (release labels, raw)")):
        out[name] = core.independent_doc_diff_ci(per[a][0], per[a][1], per[b][0], per[b][1], CORE)
        print(name, out[name], flush=True)
    rel_rows = [{"text": r["text"], "graph": r["graph"]} for r in release]
    out["relation cue recall, release gold, profile umr"] = relation_table(rel_rows, "umr")
    out["relation cue recall, release gold, profile umr-release"] = relation_table(rel_rows, "umr-release")
    for k in ("relation cue recall, release gold, profile umr", "relation cue recall, release gold, profile umr-release"):
        print(k, {f: (v["cues_in_text"], v["recall"], v["recall_95"]) for f, v in out[k].items()}, flush=True)
    (config.results_dir("01_perturbation") / "label_robustness.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
