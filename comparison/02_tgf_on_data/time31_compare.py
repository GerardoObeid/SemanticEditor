"""Experiment 02e (rules 3.1, see comparison/01_perturbation/README.md section 01o): NUM (quantities) and TIME (everything temporal)
of TGF-core on v3, the expansion and the release gold. No spaCy: only comparison/../evaluation/tgf/numbers.py.

    NUM30_SNAPSHOT=<dir with v3_sentences.jsonl and expansion_sentences.jsonl> venv/bin/python comparison/02_tgf_on_data/time31_compare.py

Writes results/<date>/02_tgf_on_data/time31_compare.json and time31_missing_<set>_<cat>.jsonl (every required mention left missing).
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
import num30_compare as C  # noqa: E402
from evaluation.tgf import numbers as N  # noqa: E402

OUT = config.results_dir("02_tgf_on_data")


def f_of(c):
    t, r, g, s = c
    R, S = (r / t if t else 0), (s / g if g else 0)
    return 2 * R * S / (R + S + 1e-9)


def kind_of(m):
    if m.kind in ("month", "weekday"):
        return m.kind
    if m.kind == "clock":
        return "clock"
    if m.kind == "decade":
        return "decade"
    if re.fullmatch(r"\d{4}", m.value or "") and 1500 <= int(m.value) <= 2100:
        return "year"
    return "other temporal" if m.cat == "TIME" else "quantity"


import re  # noqa: E402


def run(name, rows):
    res, docs, miss, bykind = {}, {"NUM": {}, "TIME": {}}, {"NUM": [], "TIME": []}, {}
    for r in rows:
        tms = N.extract_all(r["text"]) if False else None
        for cat in ("NUM", "TIME"):
            tm, gv = N.anchors_text(r["text"], cat), N.anchors_graph(r["graph"], cat)
            if gv is None:
                gv = N.NumList([])
                gv.optional = []
            rr, ss = N.match(tm, gv)
            c = np.array([len(tm), min(rr, len(tm)), len(gv), min(ss, len(gv))], dtype=float)
            docs[cat].setdefault(r["doc_id"], np.zeros(4))
            docs[cat][r["doc_id"]] += c
            if cat == "TIME":
                verdict = N._assign(tm, tm.optional, gv, gv.optional)["verdict"]
                for m in tm:
                    k = kind_of(m)
                    d = bykind.setdefault(k, [0, 0])
                    d[0] += 1
                    d[1] += verdict[id(m)] == "covered_by_value"
            else:
                verdict = N._assign(tm, tm.optional, gv, gv.optional)["verdict"]
            for m in tm:
                if verdict[id(m)] == "missing":
                    miss[cat].append({"set": name, "sent_id": r["id"], "text": r["text"], "token": m.token, "value": m.value, "cat": cat})
    rng = np.random.default_rng(config.SEED)
    for cat in ("NUM", "TIME"):
        D = np.array(list(docs[cat].values()))
        tot = D.sum(axis=0)
        b = [f_of(D[rng.integers(0, len(D), len(D))].sum(axis=0)) for _ in range(config.BOOTSTRAP_DRAWS)]
        t, rc, g, s = tot
        res[cat] = {"t": int(t), "r": int(rc), "g": int(g), "s": int(s), "R": round(rc / t, 3) if t else None, "S": round(s / g, 3) if g else None,
                    "F": round(f_of(tot), 3), "ci": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)]}
        short = name.split(" ")[0]
        with open(OUT / f"time31_missing_{short}_{cat}.jsonl", "w") as f:
            for m in miss[cat]:
                f.write(json.dumps(m) + "\n")
    res["TIME_recall_by_kind"] = {k: {"t": v[0], "recall": round(v[1] / v[0], 3)} for k, v in sorted(bykind.items())}
    return res


def main():
    sets_ = {"v3": C.load_jsonl("dataset/data/v3/sentences.jsonl"),
             "expansion": C.load_jsonl("dataset/data/expansion/model_output/sentences.jsonl", drop_excluded=True),
             "release gold (dedup 414)": [{**r, "doc_id": r["file"], "id": r["file"]} for r in C.sets.release_gold_all()]}
    out = {}
    for name, rows in sets_.items():
        out[name] = {"sentences": len(rows), **run(name, rows)}
        print(name, json.dumps(out[name]), flush=True)
    json.dump(out, open(OUT / "time31_compare.json", "w"), indent=1)


if __name__ == "__main__":
    main()
