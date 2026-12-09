"""Build the training files of our own dataset (the 40 reviewed documents) in the format train_umr.py reads.
    venv/bin/python datasetGeneration/documents/current/build.py
Input : datasetGeneration/pipeline/6_improve/out/growth/wf2/final_all.json (final graphs) and split.json (30/2/8 documents, seed 0).
Output: data/{train,dev,test}.jsonl (tier gold, text tokenised as the model expects), data/inventory.jsonl (copy of umr_curated's), MANIFEST.json."""
import hashlib
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
W = ROOT / "datasetGeneration" / "pipeline" / "6_improve" / "out" / "growth" / "wf2"


def words(sentence):                      # same tokeniser as annotation/annotate_docs.py (the model was trained on tokenised text)
    return re.findall(r"\w+(?=n't)|n't|'\w+|[\w-]+|[^\w\s]", sentence)


sents = json.load(open(W / "final_all.json"))
split = json.load(open(W / "split.json"))
of = {d: k for k in ("train", "dev", "test") for d in split[k]}
out = {"train": [], "dev": [], "test": []}
for s in sents:
    out[of[s["doc_id"]]].append({"uid": s["uid"], "doc_id": s["doc_id"], "cluster": s["doc_id"], "tier": "gold",
                                 "text": " ".join(words(s["text"])), "text_raw": s["text"], "graph": s["graph"], "n_copies": 1})
manifest = {}
for k, rows in out.items():
    p = HERE / "data" / f"{k}.jsonl"
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    manifest[f"data/{k}.jsonl"] = {"records": len(rows), "docs": len({r["doc_id"] for r in rows}), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
shutil.copy(ROOT / "umr_curated" / "data" / "inventory.jsonl", HERE / "data" / "inventory.jsonl")
(HERE / "MANIFEST.json").write_text(json.dumps(manifest, indent=1))
print(manifest)
