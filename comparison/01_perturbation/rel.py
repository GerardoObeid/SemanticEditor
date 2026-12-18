"""Experiment 01g: REL (relation fidelity) acceptance tests R1-R5; rule in README.md (written first).

    venv/bin/python comparison/01_perturbation/rel.py
Output: results/<date>/01_perturbation/rel.{json,md}. No model call; the aligner, spaCy parser and stored parses are the only inputs.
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
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import config  # noqa: E402
import operators as O  # noqa: E402
import run as R  # noqa: E402
import scorer  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
import wordlist  # noqa: E402
from evaluation.tgf import relations as REL  # noqa: E402

DRAWS = config.BOOTSTRAP_DRAWS
OPS = ["ROLE-swap", "REWIRE", "RENAME-vars", "REORDER", "EVT-del", "NAME-del", "NEG-drop", "ASPECT-chg"]
SEVS = (0.25, 0.50)


def vec(c):
    return np.array(c["LINK"] + c["ROLE"], dtype=float)            # pairs rec edges sup | checked agree


def link_f(v):
    return REL.link_scores(list(v[:4]))["F"]


def role(v):
    return v[5] / v[4] if v[4] else float("nan")


def doc_arrays(vecs, docs):
    by = {}
    for v, d in zip(vecs, docs):
        by.setdefault(d, []).append(v)
    return np.array([np.sum(x, axis=0) for _, x in sorted(by.items())])


def drop_ci(base, items, docs, stat):
    B, I = doc_arrays(base, docs), doc_arrays(items, docs)
    rng = np.random.default_rng(config.SEED)
    out = []
    for _ in range(DRAWS):
        idx = rng.integers(0, len(B), len(B))
        out.append(stat(B[idx].sum(axis=0)) - stat(I[idx].sum(axis=0)))
    out = [x for x in out if not math.isnan(x)]
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def counts_for(side, rows, graphs):
    return [vec(side.counts(r["text"], g)) for r, g in zip(rows, graphs)]


def damage(side, name, rows, base):
    docs = [r["doc_id"] for r in rows]
    pool = sorted({c for r in rows for c in R._events(r["graph"])})
    out = {}
    for op in OPS:
        changed = R.perturb_set(rows, op, pool)
        order = sorted(changed, key=lambda i: random.Random(f"{config.SEED}|order|{op}|{rows[i]['uid']}").random())
        fresh = {i: vec(side.counts(rows[i]["text"], changed[i])) for i in changed}
        res = {"eligible": len(order)}
        for sev in SEVS:
            hit = set(order[:math.ceil(sev * len(order))])
            items = [fresh[i] if i in hit else base[i] for i in range(len(rows))]
            tb, ti = np.sum(base, axis=0), np.sum(items, axis=0)
            res[str(sev)] = {"link_drop": round(link_f(tb) - link_f(ti), 4), "link_ci": drop_ci(base, items, docs, link_f),
                             "role_drop": round(role(tb) - role(ti), 4), "role_ci": drop_ci(base, items, docs, role)}
        out[op] = res
    return out


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return round(float(np.corrcoef(ra, rb)[0, 1]), 3)


def main():
    nlp = spacy.load("en_core_web_sm")
    side = REL.RelationSide(nlp)
    out = {"rule": "README 01g"}
    sets_ = {"T-ours": sets.t_ours(), "T-release": sets.t_release()}
    bases = {}
    for name, rows in sets_.items():
        base = counts_for(side, rows, [r["graph"] for r in rows])
        bases[name] = base
        tot = np.sum(base, axis=0)
        unjudged = sum(side.counts(r["text"], r["graph"])["unjudged"] for r in rows[:0])
        out[name] = {"sentences": len(rows), "gold": {"link": REL.link_scores(list(tot[:4])), "role": round(float(role(tot)), 3)},
                     "damage": damage(side, name, rows, base)}
        wl = counts_for(side, rows, [wordlist.cheap(r["text"], nlp) for r in rows])
        tw = np.sum(wl, axis=0)
        out[name]["wordlist_cheap"] = {"link": REL.link_scores(list(tw[:4])), "role": role(tw) if tw[4] else None}
    # R4/R5: stored v2 adapter parse of T-ours
    inputs = config.results_dir("00_common") / "inputs"
    parsed = {r["uid"]: r for r in map(json.loads, open(inputs / "v2_adapter_T-ours_predictions.jsonl"))}
    rows = sets_["T-ours"]
    preds = [(parsed.get(r["uid"]) or {}).get("constrained") or "" for r in rows]
    pv = counts_for(side, rows, preds)
    tp = np.sum(pv, axis=0)
    out["T-ours"]["v2_adapter"] = {"link": REL.link_scores(list(tp[:4])), "role": round(float(role(tp)), 3)}
    sm = [scorer.smatch_views([p or None], [r["graph"]])["plain"] for p, r in zip(preds, rows)]
    lf = [REL.link_scores(list(v[:4]))["F"] for v in pv]
    out["T-ours"]["R5_spearman_link_vs_smatch_per_sentence"] = spearman(lf, sm)
    path = config.results_dir("01_perturbation")
    (path / "rel.json").write_text(json.dumps(out, indent=1, default=float))
    L = ["# 01g REL acceptance tests", ""]
    for name in sets_:
        d = out[name]
        L += [f"## {name} ({d['sentences']} sentences)", f"gold: link {d['gold']['link']}, role agreement {d['gold']['role']}",
              f"word list (cheap): link {d['wordlist_cheap']['link']}, role {d['wordlist_cheap']['role']}"]
        if "v2_adapter" in d:
            L.append(f"v2 adapter parse: link {d['v2_adapter']['link']}, role {d['v2_adapter']['role']}; R5 Spearman link-F vs Smatch per sentence {d['R5_spearman_link_vs_smatch_per_sentence']}")
        L += ["", "| operator | eligible | link drop 25 % [CI] | role drop 25 % [CI] | link drop 50 % | role drop 50 % |", "|---|---|---|---|---|---|"]
        for op, x in d["damage"].items():
            a, b = x["0.25"], x["0.5"]
            L.append(f"| {op} | {x['eligible']} | {a['link_drop']} {a['link_ci']} | {a['role_drop']} {a['role_ci']} | {b['link_drop']} | {b['role_drop']} |")
        L.append("")
    (path / "rel.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
