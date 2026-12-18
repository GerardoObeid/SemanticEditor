"""Experiment 02d (rules 3.0, see comparison/01_perturbation/README.md section 01n): NUM of TGF-core with the old extractor
(rules 1.1, spaCy) and the new deterministic one (rules 3.0, regex), on v3, the expansion and the release gold.

    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/num30_compare.py

Only NUM is read; GLiNER is replaced by a stub (names are not scored here). Writes results/<date>/02_tgf_on_data/num30_compare.json
and, per dataset, the list of required mentions left as `missing` under 3.0 (num30_missing_<set>.jsonl) for the hand-labelled sample.
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import spacy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT / "comparison/01_perturbation"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import release_all_gold as RG  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import numbers as N  # noqa: E402

OUT = config.results_dir("02_tgf_on_data")


class StubGliner:
    def predict_entities(self, *a, **k):
        return []


def text_side():
    ts = T.TextSide.__new__(T.TextSide)
    ts.nlp = spacy.load("en_core_web_sm")
    ts.gl = StubGliner()
    return ts


def load_jsonl(path, drop_excluded=False):
    """Reads `path`; with NUM30_SNAPSHOT=<dir> the copies of v3 and the expansion taken at the start of the round are read instead
    (the expansion is edited by another session while we work, so a run and its hand-labelled sample must see the same bytes)."""
    rows = []
    snap = os.environ.get("NUM30_SNAPSHOT")
    if snap:
        path = Path(snap) / ("v3_sentences.jsonl" if "/v3/" in path else "expansion_sentences.jsonl")
    for line in open(path if os.path.isabs(str(path)) else ROOT / path):
        r = json.loads(line)
        if drop_excluded and r.get("excluded"):
            continue
        rows.append({"id": r.get("sent_id") or r.get("uid"), "doc_id": r.get("doc_id") or (r.get("sent_id") or r.get("uid")).split("-")[0],
                     "text": r["text"], "graph": r.get("graph") or "", "words": r.get("words") or r.get("tokens"),
                     "alignment": r.get("alignment")})
    return rows


def prf(c):
    t, r, g, s = c
    R, S = r / t if t else 0, s / g if g else 0
    return {"R": round(R, 3), "S": round(S, 3), "F": round(2 * R * S / (R + S + T.EPS), 3), "counts": list(map(int, c))}


def f_of(c):
    return prf(c)["F"]


def boot(per_doc):
    D = np.array(list(per_doc.values()))
    rng = np.random.default_rng(config.SEED)
    b = [f_of(D[rng.integers(0, len(D), len(D))].sum(axis=0)) for _ in range(config.BOOTSTRAP_DRAWS)]
    return [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)]


def score(rows, rules, ts):
    T.set_rules(rules)
    per = []
    T.collect([(r["text"], r["graph"]) for r in rows], ts, {}, per)
    docs = {}
    for r, one in zip(rows, per):
        docs.setdefault(r["doc_id"], np.zeros(4))
        docs[r["doc_id"]] += np.array(one["NUM"], dtype=float)
    tot = sum(docs.values())
    return {**prf(tot), "ci": boot(docs)}


def main():
    ts = text_side()
    sets_ = {
        "v3": load_jsonl("dataset/data/v3/sentences.jsonl"),
        "expansion": load_jsonl("dataset/data/expansion/model_output/sentences.jsonl", drop_excluded=True),
        "release gold (dedup 414)": [{**r, "doc_id": r["file"], "words": None, "alignment": None} for r in sets.release_gold_all()],
        "release gold (627, duplicates kept)": [{**r, "words": None, "alignment": None, "id": f"{r['doc_id']}-{i}"} for i, r in enumerate(RG.gold_rows())],
    }
    res = {}
    for name, rows in sets_.items():
        res[name] = {"sentences": len(rows)}
        for rules in ("1.1", "3.0"):
            res[name][rules] = score(rows, rules, ts)
        # audit under 3.0 (graph unreadable -> skipped)
        miss, kinds, tot = [], {}, 0
        for r in rows:
            a = N.audit(r["text"], r["graph"], r["words"], r["alignment"])
            if a is None:
                continue
            for m in a:
                tot += 1
                v = m["verdict"]
                key = v.split("(")[0] if not v.startswith("excluded") else v
                kinds[key] = kinds.get(key, 0) + 1
                if v == "missing":
                    miss.append({"set": name, "sent_id": r.get("id") or r.get("sent_id") or r.get("uid") or r["doc_id"], "text": r["text"], **{k: m[k] for k in ("token", "value", "char_start", "char_end")}})
        res[name]["audit_counts"] = dict(sorted(kinds.items()))
        res[name]["mentions"] = tot
        short = name.split(" ")[0] + ("_dup" if "627" in name else "")
        with open(OUT / f"num30_missing_{short}.jsonl", "w") as f:
            for m in miss:
                f.write(json.dumps(m) + "\n")
        print(name, json.dumps({k: res[name][k] for k in ("sentences", "1.1", "3.0", "audit_counts")}, indent=None), flush=True)
    json.dump(res, open(OUT / "num30_compare.json", "w"), indent=1)


if __name__ == "__main__":
    main()
