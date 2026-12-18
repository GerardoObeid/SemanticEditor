"""Experiment 01ad, step 1: TGF anchor counts of every non-excluded sentence of the expansion BEFORE and AFTER the review of 2026-12-17 (rules 4.1).
Read only: the two sentence files and the reviewer's labels. Output: per-sentence counts (N, 5, 4) = categories NAME NUM NEG EVT SAY x [text anchors, recalled, graph anchors, supported].

    COMPARISON_DATE=2026-12-17 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/review_counts.py
Output: results/2026-12-17/02_tgf_on_data/review_counts.npz and review_meta.json
"""
import json, os, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/01_perturbation", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

BEFORE = Path(os.environ.get("SEMPROJ_ARCHIVE", Path.home() / "Desktop/SEMPROJ_archive")) / "2026-12-17_review_lite/before_pilot/expansion_sentences.jsonl"
AFTER = ROOT / "dataset/data/v3/expansion/model_output/sentences.jsonl"
LABELS = Path(os.environ.get("SEMPROJ_ARCHIVE", Path.home() / "Desktop/SEMPROJ_archive")) / "2026-12-17_review_lite/review_labels.jsonl"


def read(p):
    return {r["uid"]: r for r in map(json.loads, open(p))}


before, after = read(BEFORE), read(AFTER)
labels = {r["uid"]: r for r in map(json.loads, open(LABELS))}
excluded = {u for u, r in {**before, **after}.items() if r.get("excluded")}
uids = sorted(u for u in after if u in before and u not in excluded)
assert all(before[u]["text"] == after[u]["text"] for u in uids), "text differs between before and after"
print(len(uids), "sentences;", len(excluded), "excluded;", sum(u in labels for u in uids), "labelled;", flush=True)

T.set_rules("4.1")
ts = T.TextSide()
cache = {}
arr = {}
for name, src in (("before", before), ("after", after)):
    per = []
    T.collect([(src[u]["text"], src[u].get("graph") or "") for u in uids], ts, cache, per)
    arr[name] = np.array([[one[c] for c in T.CATS] for one in per], dtype=np.int32)
    print(name, arr[name].shape, flush=True)
meta = [{"uid": u, "doc_id": after[u]["doc_id"], "words": after[u].get("words"), "graph_changed": before[u].get("graph") != after[u].get("graph"),
         "label": labels.get(u)} for u in uids]
out = config.results_dir("02_tgf_on_data")
np.savez(out / "review_counts.npz", before=arr["before"], after=arr["after"], cats=np.array(T.CATS))
(out / "review_meta.json").write_text(json.dumps(meta))
print("saved", out)
