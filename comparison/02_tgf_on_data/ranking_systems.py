"""Experiment 03a (validation, first look): do TGF-C and Smatch order the stored parsers the same way? Four real systems on T-ours.
Systems: v2 adapter (2026-12-11), adapter 2026-12-05, first adapter 2026-11-28, and Model_UMR (the SAME recipe trained on the UMR release data,
2026-12-14); same 311 sentences, same decoding, gold of the v2 file. Smatch is computed on graphs mapped to our label convention
(comparison/00_common/mapping.py) and, for every system, also unmapped. No decision rule: with four systems this is a first look, not a validation.

    venv/bin/python comparison/02_tgf_on_data/ranking_systems.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/01_perturbation"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import mapping  # noqa: E402
import scorer  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import numbers as N  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
SYSTEMS = {"v2 adapter (2026-12-11)": "models/sentence_parser/2026-12-11_v2/predictions.jsonl",
           "adapter 2026-12-05": "models/sentence_parser/2026-12-05/predictions_on_T-ours.jsonl",
           "first adapter 2026-11-28": "models/sentence_parser/2026-11-28/predictions_on_T-ours.jsonl",
           "Model_UMR (UMR release data, 2026-12-14)": "models/sentence_parser/2026-12-14_release_clean/predictions_on_T-ours.jsonl"}


def load(path):
    return {r["uid"]: r for r in map(json.loads, open(ROOT / path))}


def main():
    T.set_rules("1.1")
    ts = T.TextSide()
    cache = {}
    data = {k: load(v) for k, v in SYSTEMS.items()}
    uids = sorted(next(iter(data.values())))
    docs = [u.split("-")[0] for u in uids]
    texts = [data["v2 adapter (2026-12-11)"][u]["text"] for u in uids]
    golds = [data["v2 adapter (2026-12-11)"][u]["gold"] for u in uids]
    out, per, smatch_s, mism = {}, {}, {}, {}
    sets_ = dict(data)
    sets_["gold (reference, not a system)"] = None
    for name in sets_:
        graphs = golds if sets_[name] is None else [(data[name][u].get("constrained") or "") for u in uids]
        p = []
        cnt, val = T.collect(list(zip(texts, graphs)), ts, cache, p)
        res = T.scores(cnt, val, CORE)
        unreadable = sum(1 for g in graphs if T.graph_anchors(g) is None)
        row = {"TGF_C": res["TGF"], "F": {c: res[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")}, "unreadable_graphs": unreadable}
        D = stats.by_document(p, docs)
        rng = np.random.default_rng(config.SEED)
        b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
        row["TGF_C_95"] = [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)]
        per[name] = D
        mism[name] = [sum((o[c][0] - o[c][1]) + (o[c][2] - o[c][3]) for c in ("NAME", "NUM", "NEG", "EVT")) for o in p]
        if sets_[name] is not None:
            mg = [mapping.to_ours(g) if g else g for g in graphs]
            row["Smatch_unmapped"] = round(scorer.smatch_views(graphs, golds)["plain"], 4)
            sm = scorer.smatch_views(mg, golds)
            row["Smatch"] = round(sm["plain"], 4)
            smatch_s[name] = [scorer.smatch_views([g], [gd])["plain"] for g, gd in zip(mg, golds)]
        nm = [N.anchors_text(t) for t in texts]
        ng = [N.anchors_graph(g) or N.NumList([]) for g in graphs]
        tt = sum(len(x) for x in nm); rr = sum(min(N.match(x, y)[0], len(x)) for x, y in zip(nm, ng))
        gg = sum(len(y) for y in ng); ss = sum(min(N.match(x, y)[1], len(y)) for x, y in zip(nm, ng))
        R_, S_ = rr / max(tt, 1), ss / max(gg, 1)
        row["NUM_F_rules_3.0"] = round(2 * R_ * S_ / (R_ + S_ + 1e-9), 3)
        out[name] = row
        print(name, row, flush=True)
    names = list(SYSTEMS)
    # paired differences of TGF-C between systems (same documents resampled together)
    rng = np.random.default_rng(config.SEED)
    idx = [rng.integers(0, len(per[names[0]]), len(per[names[0]])) for _ in range(config.BOOTSTRAP_DRAWS)]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            d = [stats._tgf(per[names[i]][k].sum(axis=0), CORE) - stats._tgf(per[names[j]][k].sum(axis=0), CORE) for k in idx]
            out[f"TGF-C difference {names[i]} minus {names[j]}"] = [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]
            print("diff", names[i], "-", names[j], out[f"TGF-C difference {names[i]} minus {names[j]}"], flush=True)
    by_s = sorted(names, key=lambda n: -out[n]["Smatch"])
    by_t = sorted(names, key=lambda n: -out[n]["TGF_C"])
    out["order by Smatch"], out["order by TGF-C"] = by_s, by_t
    # per-sentence agreement: fewer mismatches against higher Smatch, pooled and per system
    allm = sum((mism[n] for n in names), [])
    alls = sum((smatch_s[n] for n in names), [])
    out["per-sentence Spearman (minus mismatches vs Smatch), pooled over the systems"] = round(stats.spearman(list(-np.array(allm)), alls), 3)
    for n in names:
        out[f"per-sentence Spearman, {n}"] = round(stats.spearman(list(-np.array(mism[n])), smatch_s[n]), 3)
    print({k: v for k, v in out.items() if k.startswith("order") or "Spearman" in k}, flush=True)
    (config.results_dir("02_tgf_on_data") / "ranking_systems.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
