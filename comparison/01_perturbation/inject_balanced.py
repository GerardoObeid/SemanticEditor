"""Experiment 01r: damage test on a balanced subset of perfect sentences (README 01r, written first).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/01_perturbation/inject_balanced.py
Output: results/<date>/01_perturbation/inject_balanced.json
"""
import json
import math
import os
import random
import sys
from pathlib import Path

import numpy as np
import spacy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/02_tgf_on_data"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import inject_k as K  # noqa: E402
import num30_compare as C  # noqa: E402
import operators as O  # noqa: E402
import rel as RL  # noqa: E402
import run as R  # noqa: E402
import scorer  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import relations as REL  # noqa: E402

T.set_rules(K.RULES)
SUFFIX = K.SUFFIX
CORE = K.CORE
FRACS = (0.25, 0.5, 1.0)


CATOP = {"NAME-del": "NAME", "NAME-chg": "NAME", "INS-NAME": "NAME", "NUM-del": "NUM", "NUM-chg": "NUM", "INS-NUM": "NUM",
         "NEG-drop": "NEG", "NEG-add": "NEG", "EVT-rep": "EVT", "EVT-del": "EVT", "INS-EVT": "EVT"}
INSERT = {"INS-NAME", "INS-NUM", "INS-EVT", "NEG-add"}


def perfect(one):
    return all(one[c][0] >= 1 and one[c][1] == one[c][0] and one[c][3] == one[c][2] for c in ("NAME", "NUM", "NEG", "EVT"))


def main():
    ts = T.TextSide()
    cache = {}
    pool = [r for r in C.load_jsonl("dataset/data/v3/reviewed/sentences.jsonl") if r.get("text") and r.get("graph")]
    print("pool", len(pool), flush=True)
    import pickle
    pk = Path(os.environ.get("BAL_CACHE", os.path.join(__import__("tempfile").gettempdir(), "bal_per.pkl")))
    if pk.exists():
        per = pickle.load(open(pk, "rb"))
    else:
        per = R.per_sentence_counts(pool, [r["graph"] for r in pool], ts, cache)
        pickle.dump(per, open(pk, "wb"))
    cand = [i for i, one in enumerate(per) if perfect(one)]
    print("perfect candidates", len(cand), flush=True)
    rows = [pool[i] for i in cand]
    texts_anchors = [per[i] for i in cand]
    for j, r in enumerate(rows):
        r["uid"] = r.get("uid") or r.get("id") or f"b{j}"
    gold = [r["graph"] for r in rows]
    base_c = R.per_sentence_counts(rows, gold, ts, cache)
    cnt = R.sum_counts(base_c)
    side = REL.RelationSide(spacy.load("en_core_web_sm"))
    base_r = RL.counts_for(side, rows, gold)
    tb = np.sum(base_r, axis=0)
    out = {"pool": len(pool), "candidates": len(cand), "sentences": len(rows),
           "anchors": {c: cnt[c] for c in ("NAME", "NUM", "NEG", "EVT")},
           "start": {"TGF": round(T.tgf_only(cnt, CORE), 4), "F_link": round(RL.link_f(tb), 4), "rho": round(RL.role(tb), 4),
                     "cue_recall": round(K.cue_recall(rows, gold), 4)}, "ops": {}}
    print("start", out["start"], out["anchors"], flush=True)
    evpool = sorted({c for r in rows for c in R._events(r["graph"])})
    for op in K.OPS:
        order = sorted(range(len(rows)), key=lambda i: random.Random(f"{config.SEED}|order|b|{op}|{rows[i]['uid']}").random())
        cat = CATOP.get(op)
        total = cnt[cat][0] if cat else len(rows)
        res = {"by_f": {}}
        for f in FRACS:
            n = max(1, math.ceil(f * total))
            new, got = {}, 0
            for i in order:
                if got >= n:
                    break
                cap = 5 if op in INSERT else (texts_anchors[i][cat][0] if cat else 1)
                k = min(n - got, cap)
                g, a = K.multi(rows[i]["graph"], op, k, rows[i]["uid"], evpool)
                if a:
                    new[i] = g
                    got += a
            if not new:
                continue
            items = [R.per_sentence_counts([rows[i]], [new[i]], ts, cache)[0] if i in new else base_c[i] for i in range(len(rows))]
            graphs = [new.get(i, gold[i]) for i in range(len(rows))]
            rv = [RL.vec(side.counts(rows[i]["text"], new[i])) if i in new else base_r[i] for i in range(len(rows))]
            ti = np.sum(rv, axis=0)
            res["by_f"][str(f)] = {"edits": got, "target": n, "sentences_damaged": len(new), "TGF": round(float(T.tgf_only(R.sum_counts(items), CORE)), 4),
                                   "smatch": round(scorer.smatch_views(graphs, gold)["plain"], 4),
                                   "F_link": round(RL.link_f(ti), 4), "rho": round(RL.role(ti), 4), "cue_recall": round(K.cue_recall(rows, graphs), 4)}
        out["ops"][op] = res
        print(op, json.dumps(res), flush=True)
    (config.results_dir("01_perturbation") / f"inject_balanced{SUFFIX}.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
