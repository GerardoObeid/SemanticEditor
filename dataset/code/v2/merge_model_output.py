"""Bring the expansion's model output up to date, without any model.

1. Documents parsed again (a Kaggle run over a subset, e.g. after the splitting fix) replace their
   earlier rows in dataset/data/v3/expansion/model_output/{sentences,documents}.jsonl.
2. Every sentence gets the issues of the v2 gate (`dataset/code/v2/check_v2.py`, the one the
   reviewed data passes): `gate_v2` (hard issues) and `flags_v2` (items to look at). The pipeline's
   own `gate_issues` come from the older v1 checker, which does not know `:possessor`, so most of
   them are false alarms; they are kept as they are.
3. summary.json is written again from the merged files.

    venv/bin/python dataset/code/v2/merge_model_output.py [RUN_OUT_FOLDER]

RUN_OUT_FOLDER: the unzipped `out/` of the subset run (with sentences.jsonl and documents.jsonl).
Without it, only steps 2 and 3 run. A copy of the earlier files is kept as *.before_merge.jsonl.
"""

import json
import shutil
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402

MO = ROOT / "dataset/data/v3/expansion/model_output"
EXP = ROOT / "dataset/data/v3/expansion"


def read(p):
    return [json.loads(line) for line in open(p)]


def main(run=None):
    sents, docs = read(MO / "sentences.jsonl"), read(MO / "documents.jsonl")
    if run:
        run = Path(run)
        new_s, new_d = read(run / "sentences.jsonl"), read(run / "documents.jsonl")
        redone = {d["doc_id"] for d in new_d}
        for name in ("sentences", "documents"):
            Path(MO / "history" / f"{name}.before_merge.jsonl").parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(MO / f"{name}.jsonl", MO / "history" / f"{name}.before_merge.jsonl")
        order = [json.loads(line)["doc_id"] for line in open(EXP / "sentences.jsonl")]
        rank = {d: i for i, d in enumerate(dict.fromkeys(order))}
        sents = sorted([s for s in sents if s["doc_id"] not in redone] + new_s,
                       key=lambda s: (rank.get(s["doc_id"], 1e9), s["n"]))
        docs = sorted([d for d in docs if d["doc_id"] not in redone] + new_d,
                      key=lambda d: rank.get(d["doc_id"], 1e9))
        print(f"replaced {len(redone)} documents ({len(new_s)} sentences)")
    for s in sents:
        s["gate_v2"] = sorted(G.check(s["graph"])) if s["graph"] else ["no_valid_graph"]
        s["flags_v2"] = sorted(G.flags(s["graph"], s["text"])) if s["graph"] else []
    for name, rows in (("sentences", sents), ("documents", docs)):
        with open(MO / f"{name}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    summary = {
        "documents": len(docs),
        "sentences": len(sents),
        "no_valid_graph": sum(not s["valid"] for s in sents),
        "hf_fallback": sum(s.get("decoder") == "hf_fallback" for s in sents),
        "beam_retry": sum(bool(s["beam_retry"]) for s in sents),
        "sentences_with_v2_gate_issues": sum(bool(s["gate_v2"]) for s in sents),
        "sentences_with_v2_flags": sum(bool(s["flags_v2"]) for s in sents),
        "v2_gate_issues_by_type": dict(Counter(i.split(":")[0] for s in sents for i in s["gate_v2"]).most_common()),
        "v2_flags_by_type": dict(Counter(i.split(":")[0] for s in sents for i in s["flags_v2"]).most_common()),
        "sentences_with_v1_gate_issues (pipeline, mostly :possessor false alarms)": sum("gate_issues" in s["flags"] for s in sents),
        "documents_with_validator_problems": sum(d["n_problems"] > 0 for d in docs),
        "documents_with_left_out_sentences": sum(bool(d["left_out"]) for d in docs),
    }
    (MO / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
