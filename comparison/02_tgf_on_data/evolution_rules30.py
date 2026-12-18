"""Experiment 02g: the full TGF-C (all four categories) of the data line under rules 3.0 (NUM by numbers.py), next to rules 1.1 of 02f.
Same groups and bootstrap as evolution.py; only the rules version changes.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/evolution_rules30.py
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evolution as E  # noqa: E402

orig = E.T.set_rules
E.T.set_rules = lambda v: orig("3.0")
ts = E.T.TextSide()
groups = {
    "amr_converted": E.amr_converted(),
    "release_gold": [{**r, "doc_id": r["file"], "id": r["file"]} for r in E.sets.release_gold_all()],
    "ours_v1": [{**r, "doc_id": r.get("doc_id") or (r.get("sent_id") or r.get("uid") or "").split("-")[0]} for r in E.sets.v1_all()],
    "ours_v3": E.C.load_jsonl("dataset/data/v3/sentences.jsonl"),
}
out = {}
for name, rows in groups.items():
    out[name] = {"sentences": len(rows), "rules_3.0": E.tgf_block(rows, ts, False)}
    print(name, len(rows), json.dumps(out[name]["rules_3.0"]), flush=True)
(E.OUT / "evolution_rules30.json").write_text(json.dumps(out, indent=1))
