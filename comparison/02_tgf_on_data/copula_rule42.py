"""Experiment 01ac (exploratory): rules 4.2 = 4.1 + a text verb "be"/"have" is found in the graph when the graph has an abstract -91/-92 predicate
(UMR writes copular, existential and possessive clauses with abstract predicates, which are not event anchors). Only recall of EVT changes; the same rule for every set.
Sets: release gold, v1, v2, v3 reviewed, AMR-converted not included. Models: T-ours (v3 labels), T-release (60, one sentence out).

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/copula_rule42.py
Output: results/<date>/02_tgf_on_data/copula_rule42.json
"""
import json, os, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/01_perturbation", "comparison/02_tgf_on_data", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config, sets, stats  # noqa: E402
import num30_compare as C  # noqa: E402
import matrix_v3test as MV  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}


def did(r):
    return r.get("doc_id") or r.get("file") or str(r.get("id", "")).split("-")[0]


def sets_():
    rel = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all() if r.get("graph") and r.get("text")]
    v1 = [{**r, "doc_id": did(r)} for r in sets.v1_all() if r.get("text") and r.get("graph")]
    v2 = [{**r, "doc_id": did(r)} for r in sets.v2_all() if r.get("text") and r.get("graph")]
    v3 = [{**r, "doc_id": did(r)} for r in C.load_jsonl("dataset/data/v3/reviewed/sentences.jsonl") if r.get("text") and r.get("graph")]
    return {"release_gold": rel, "v1": v1, "v2": v2, "v3_reviewed": v3}


def block(pairs, docs, ts, rules):
    T.set_rules(rules)
    per = []
    cnt, val = T.collect(pairs, ts, {}, per)
    res = T.scores(cnt, val, CORE)
    D = stats.by_document(per, docs)
    rng = np.random.default_rng(config.SEED)
    b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    return {"TGF": round(res["TGF"], 3), "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)],
            "F": {c: res[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")}, "EVT_R": res["EVT"]["R"]}


ts = T.TextSide()
out = {}
for name, rows in sets_().items():
    pairs = [(r["text"], r["graph"]) for r in rows]; docs = [r["doc_id"] for r in rows]
    out[name] = {rl: block(pairs, docs, ts, rl) for rl in ("4.1", "4.2")}
    print(name, len(rows), {rl: (v["TGF"], v["F"]["EVT"], v["EVT_R"]) for rl, v in out[name].items()}, flush=True)
for tname, systems in MV.SYS.items():
    data = {k: MV.load(v) for k, v in systems.items()}
    uids = sorted(data["Model_Our_UMR_v3"])
    docs = [u.split(":")[0] if tname == "T-release" else u.split("-")[0] for u in uids]
    texts = [data["Model_Our_UMR_v3"][u]["text"] for u in uids]
    for sname in ("Model_Our_UMR_v3", "Model_UMR"):
        pairs = [(t, data[sname][u].get("constrained") or "") for t, u in zip(texts, uids)]
        out[f"{sname} on {tname}"] = {rl: block(pairs, docs, ts, rl) for rl in ("4.1", "4.2")}
        print(sname, tname, {rl: (v["TGF"], v["ci"], v["F"]) for rl, v in out[f"{sname} on {tname}"].items()}, flush=True)
(config.results_dir("02_tgf_on_data") / "copula_rule42.json").write_text(json.dumps(out, indent=1))
