"""Experiment 01p: damage by a fixed number of edits per sentence (1, 3, 5) in a fixed number of sentences, TGF-C and TGF-R. Rule in README.md (01p, written first).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/01_perturbation/inject_k.py
Output: results/<date>/01_perturbation/inject_k.json
"""
import json
import os
import random
import sys
from pathlib import Path

import numpy as np
import penman
import spacy
from penman.models.noop import model as NOOP

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import operators as O  # noqa: E402
import rel as RL  # noqa: E402
import scorer  # noqa: E402
import run as R  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import relations as REL  # noqa: E402
from evaluation.tgf.formats import PROFILES  # noqa: E402
from evaluation.tgf.relmarkers import relation_table  # noqa: E402

RULES = os.environ.get("TGF_RULES", "1.1")
SUFFIX = "" if RULES == "1.1" else "_r" + RULES.replace(".", "")
T.set_rules(RULES)
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
N_SENT, KS, DRAWS = 24, (1, 3, 5), config.BOOTSTRAP_DRAWS
CUE_LABELS = set().union(*PROFILES["umr-release"].rel_edges.values())
OPS = [o for o in O.OPERATORS if O.GROUP[o] == "TGF-visible" and not o.startswith("SAY")] + ["ROLE-swap", "ASPECT-chg", "MODAL-chg", "REWIRE", "CUE-relabel"] + list(O.EXTRA_OPERATORS)


def cue_relabel(graph, rng):
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return None
    idx = [i for i, (s, r, t) in enumerate(g.triples) if r in CUE_LABELS]
    if not idx:
        return None
    i = rng.choice(idx)
    tr = list(g.triples)
    s, r, t = tr[i]
    tr[i] = (s, ":mod", t)
    try:
        out = penman.encode(penman.Graph(tr, top=g.top), model=NOOP)
        penman.decode(out, model=NOOP)
    except Exception:
        return None
    return out


def one_edit(graph, op, rng, pool):
    return cue_relabel(graph, rng) if op == "CUE-relabel" else O.apply(graph, op, rng, pool)


def multi(graph, op, k, uid, pool):
    g, n = graph, 0
    for j in range(k):
        new = one_edit(g, op, random.Random(f"{config.SEED}|k|{op}|{uid}|{j}"), pool)
        if new is None or new == g:
            break
        g, n = new, n + 1
    return g, n


def cue_recall(rows, graphs):
    tab = relation_table([{"text": r["text"], "graph": g} for r, g in zip(rows, graphs)], "umr-release")
    t = sum(v["cues_in_text"] for v in tab.values())
    m = sum(v["matched"] for v in tab.values())
    return m / t if t else float("nan")


def main():
    rows = sets.t_ours()
    docs = [r["doc_id"] for r in rows]
    ts = T.TextSide()
    cache = {}
    side = REL.RelationSide(spacy.load("en_core_web_sm"))
    gold = [r["graph"] for r in rows]
    base_c = R.per_sentence_counts(rows, gold, ts, cache)
    base_r = RL.counts_for(side, rows, gold)
    tb = np.sum(base_r, axis=0)
    out = {"sentences": len(rows), "n_damaged": N_SENT, "ks": list(KS),
           "start": {"TGF": round(T.tgf_only(R.sum_counts(base_c), CORE), 4), "F_link": round(RL.link_f(tb), 4), "rho": round(RL.role(tb), 4),
                     "cue_recall": round(cue_recall(rows, gold), 4)}, "ops": {}}
    print("start", out["start"], flush=True)
    pool = sorted({c for r in rows for c in R._events(r["graph"])})
    for op in OPS:
        elig = [i for i, r in enumerate(rows) if multi(r["graph"], op, 1, r["uid"], pool)[1] == 1]
        order = sorted(elig, key=lambda i: random.Random(f"{config.SEED}|order|k|{op}|{rows[i]['uid']}").random())
        hit = order[:N_SENT]
        res = {"eligible": len(elig), "damaged": len(hit), "by_k": {}}
        for k in KS:
            new, applied = {}, []
            for i in hit:
                g, n = multi(rows[i]["graph"], op, k, rows[i]["uid"], pool)
                new[i] = g
                applied.append(n)
            items = [R.per_sentence_counts([rows[i]], [new[i]], ts, cache)[0] if i in new else base_c[i] for i in range(len(rows))]
            tgf_after = T.tgf_only(R.sum_counts(items), CORE)
            ci = stats.doc_bootstrap_drop(base_c, items, docs, CORE, DRAWS, config.SEED)
            graphs = [new.get(i, gold[i]) for i in range(len(rows))]
            rv = [RL.vec(side.counts(rows[i]["text"], new[i])) if i in new else base_r[i] for i in range(len(rows))]
            ti = np.sum(rv, axis=0)
            res["by_k"][str(k)] = {"mean_edits_applied": round(float(np.mean(applied)), 2), "TGF": round(float(tgf_after), 4), "TGF_ci_drop": ci,
                                   "F_link": round(RL.link_f(ti), 4), "rho": round(RL.role(ti), 4), "cue_recall": round(cue_recall(rows, graphs), 4),
                                   "smatch": round(scorer.smatch_views(graphs, gold)["plain"], 4)}
        out["ops"][op] = res
        print(op, json.dumps(res), flush=True)
    (config.results_dir("01_perturbation") / f"inject_k{SUFFIX}.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
