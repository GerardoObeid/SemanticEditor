"""Experiment 01ae, step 1: TGF-R counts per sentence (graphs BEFORE the review, expansion). Read only, no LLM.
Per sentence: LINK [pairs, recalled, edges, supported], ROLE [checked, agree], CUE [cues in text, matched], with the alignments stored in the file.

    COMPARISON_DATE=2026-12-17 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/review_doc_counts.py
Output: results/2026-12-17/02_tgf_on_data/review_doc_rel.npz (rows in the order of review_meta.json)
"""
import json, os, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import spacy  # noqa: E402
from evaluation.tgf import relations as RL, relmarkers as RM  # noqa: E402
from evaluation.tgf.formats import PROFILES  # noqa: E402

BEFORE = Path(os.environ.get("SEMPROJ_ARCHIVE", Path.home() / "Desktop/SEMPROJ_archive")) / "2026-12-17_review_lite/before_pilot/expansion_sentences.jsonl"
OUT = config.results_dir("02_tgf_on_data")
meta = json.load(open(OUT / "review_meta.json"))
rows = {r["uid"]: r for r in map(json.loads, open(BEFORE))}
nlp = spacy.load("en_core_web_sm")
side = RL.RelationSide(nlp, aligner=lambda g, t: {})
prof = PROFILES["umr-release"]
res = []
for i, m in enumerate(meta):
    r = rows[m["uid"]]
    words = r["words"] if isinstance(r["words"], list) else r["text"].split()
    text = " ".join(words)
    al = {k: tuple(v) for k, v in (r.get("alignment") or {}).items()}
    side.align = lambda g, t, al=al: al
    c = side.counts(text, r["graph"] or "")
    ct = RM.cues_in(text, nlp)
    gr = RM.graph_relations(r["graph"] or "", prof)
    cues = sum(ct.values()); matched = sum(min(ct[f], gr[f]) for f in RM.CUES)
    res.append(c["LINK"] + c["ROLE"] + [cues, matched])
    if i % 2000 == 0:
        print(i, flush=True)
np.savez(OUT / "review_doc_rel.npz", rel=np.array(res, dtype=np.int32))
print("saved", len(res))
