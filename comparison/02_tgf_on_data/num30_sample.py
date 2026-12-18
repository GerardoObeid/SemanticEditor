"""Draw the hand-labelling samples for 01n (seed 0): 50+50 "missing" mentions under rules 3.0 (v3, expansion) and 30+30 text
quantities counted as misses under rules 1.1. Run after num30_compare.py (it reads its num30_missing_*.jsonl).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/num30_sample.py
"""
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
import num30_compare as C  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import numbers as N  # noqa: E402

OUT = C.OUT


def graph_nums(graph):
    gv = N.graph_values(graph) or []
    return ["%s=%s%s" % (x.role, x.raw.strip('"'), "*" if x.optional else "") for x in gv]


def main():
    rows = {"v3": C.load_jsonl("dataset/data/v3/sentences.jsonl"),
            "expansion": C.load_jsonl("dataset/data/expansion/model_output/sentences.jsonl", drop_excluded=True)}
    by_id = {k: {r["id"]: r for r in v} for k, v in rows.items()}
    rng = random.Random(int(os.environ.get("NUM30_SEED", "0")))
    after = []
    for k in ("v3", "expansion"):
        items = [json.loads(l) for l in open(OUT / f"num30_missing_{k}.jsonl")]
        items = [it for it in items if it["sent_id"] in by_id[k]]   # the expansion file is edited by another session: skip rows excluded since the compare run
        for it in rng.sample(items, min(int(os.environ.get("NUM30_CAP", "60")), len(items))):
            r = by_id[k][it["sent_id"]]
            after.append({"set": k, "sent_id": it["sent_id"], "token": it["token"], "value": it["value"], "text": r["text"], "graph_numbers": graph_nums(r["graph"])})
    tag = os.environ.get("NUM30_TAG", "")
    # the S side: graph values nothing in the text accounts for (30 per set)
    uns = []
    for k in ("v3", "expansion"):
        cand = []
        for r in rows[k]:
            for x in (N.unsupported(r["text"], r["graph"]) or []):
                cand.append({"set": k, "sent_id": r["id"], "role": x.role, "value": str(x), "raw": x.raw, "text": r["text"], "graph_numbers": graph_nums(r["graph"])})
        print(k, "unsupported graph values", len(cand), flush=True)
        uns += rng.sample(cand, min(30, len(cand)))
    json.dump(uns, open(OUT / f"num30_sample_unsupported{tag}.json", "w"), indent=1)
    json.dump(after, open(OUT / f"num30_sample_after{tag}.json", "w"), indent=1)
    # before: rules 1.1
    T.set_rules("1.1")
    ts = C.text_side()
    before = []
    for k in ("v3", "expansion"):
        cand = []
        for r in rows[k]:
            ta = ts.anchors(r["text"])[0]["NUM"]
            ga = T.graph_anchors(r["graph"]) or {"NUM": []}
            miss = list((Counter(ta) - Counter(ga["NUM"])).elements())
            for v in miss:
                cand.append({"set": k, "sent_id": r["id"], "value": v, "text": r["text"], "graph_numbers": graph_nums(r["graph"])})
        print(k, "rules 1.1 misses", len(cand), flush=True)
        before += rng.sample(cand, min(30, len(cand)))
    json.dump(before, open(OUT / f"num30_sample_before{tag}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
