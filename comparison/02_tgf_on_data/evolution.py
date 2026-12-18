"""Experiment 02f: the data line AMR (converted) -> UMR release gold -> ours, all scored with the SAME metric and the same rules.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 NUM30_SNAPSHOT=<dir> venv/bin/python comparison/02_tgf_on_data/evolution.py

Groups (distinct texts, documents = files):
  amr_converted : the release's `partial` blocks (auto-converted from AMR), non-Minecraft files only (standing decision: Minecraft is excluded), deduplicated by text
  release_gold  : the release's native gold, deduplicated by text (414)
  ours_v1, ours_v3
Reported per group: TGF-core (rules 1.1, equal weights over NAME NUM NEG EVT) with document bootstrap, per-category F, the same with the text DETOKENISED before
extraction (the release text is whitespace-tokenised and ours is not: this is the fairness check), and NUM / TIME under rules 3.1 (regex module, no model).
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/01_perturbation"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import num30_compare as C  # noqa: E402
import sets  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import numbers as N  # noqa: E402

OUT = config.results_dir("02_tgf_on_data")
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
spec = importlib.util.spec_from_file_location("prep", ROOT / "umr_data/prepare_data.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def amr_converted():
    rows, seen = [], set()
    for f in sorted((ROOT / "umr_data/data/english").glob("*.umr")):
        if "minecraft" in f.read_text(errors="ignore").lower():
            continue
        for lines in P.read_blocks(f):
            b = P.parse_block(lines)
            if b["tier"] == "partial" and b["text"] and b["sent_graph"] and "umr-empty" not in b["sent_graph"] and b["text"] not in seen:
                seen.add(b["text"])
                rows.append({"text": b["text"], "graph": b["sent_graph"], "doc_id": f.stem, "id": f"{f.stem}-{len(rows)}"})
    return rows


def tgf_block(rows, ts, detok):
    T.set_rules("1.1")
    texts = [N.detokenize(r["text"]) if detok else r["text"] for r in rows]
    per = []
    cnt, val = T.collect([(t, r["graph"]) for t, r in zip(texts, rows)], ts, {}, per)
    res = T.scores(cnt, val, CORE)
    D = stats.by_document(per, [r["doc_id"] for r in rows])
    rng = np.random.default_rng(config.SEED)
    b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    return {"tgf": round(float(res["TGF"]), 3) if "TGF" in res else None, "scores": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in res.items() if k != "TGF"},
            "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)]}


def main():
    ts = C.text_side.__wrapped__() if hasattr(C.text_side, "__wrapped__") else None
    ts = T.TextSide()
    groups = {
        "amr_converted (release partial, non-Minecraft)": amr_converted(),
        "release_gold (native, deduplicated)": [{**r, "doc_id": r["file"], "id": r["file"]} for r in sets.release_gold_all()],
        "ours_v1": [{**r, "doc_id": r.get("doc_id") or (r.get("sent_id") or r.get("uid") or "").split("-")[0]} for r in sets.v1_all()],
        "ours_v3": C.load_jsonl("dataset/data/v3/sentences.jsonl"),
    }
    out = {}
    for name, rows in groups.items():
        out[name] = {"sentences": len(rows), "documents": len({r["doc_id"] for r in rows})}
        out[name]["as_given"] = tgf_block(rows, ts, False)
        print(name, out[name]["sentences"], json.dumps(out[name]["as_given"]), flush=True)
        if name.startswith(("amr", "release")):
            out[name]["detokenised"] = tgf_block(rows, ts, True)
            print("   detokenised", json.dumps(out[name]["detokenised"]), flush=True)
        # NUM (3.0) and the 3.1 split, regex only
        for cat in (None, "NUM", "TIME"):
            docs = {}
            for r in rows:
                tm, gv = N.anchors_text(r["text"], cat), N.anchors_graph(r["graph"], cat)
                if gv is None:
                    gv = N.NumList([])
                    gv.optional = []
                rr, ss = N.match(tm, gv)
                docs.setdefault(r["doc_id"], np.zeros(4))
                docs[r["doc_id"]] += np.array([len(tm), min(rr, len(tm)), len(gv), min(ss, len(gv))], dtype=float)
            D = np.array(list(docs.values()))
            f = lambda c: 2 * (c[1] / max(c[0], 1e-9)) * (c[3] / max(c[2], 1e-9)) / ((c[1] / max(c[0], 1e-9)) + (c[3] / max(c[2], 1e-9)) + 1e-9)
            rng = np.random.default_rng(config.SEED)
            b = [f(D[rng.integers(0, len(D), len(D))].sum(axis=0)) for _ in range(config.BOOTSTRAP_DRAWS)]
            out[name][f"num31_{cat or 'all3.0'}"] = {"F": round(float(f(D.sum(axis=0))), 3), "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)], "t": int(D.sum(axis=0)[0]), "g": int(D.sum(axis=0)[2])}
    json.dump(out, open(OUT / "evolution.json", "w"), indent=1)


if __name__ == "__main__":
    main()
