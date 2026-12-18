"""Score ANY sentences.jsonl with TGF-core and list what is missing, per sentence. Read-only on the input.

    cd <project root>
    OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 \\
    venv/bin/python comparison/02_tgf_on_data/score_file.py --input dataset/data/v3/sentences.jsonl --out comparison/results/2026-12-10/04_v3_review_lists [--limit N]

Input: one JSON per line with `text` and `graph` and an id in `sent_id` or `uid`. Rows with an unreadable graph are scored as an empty graph and flagged.
Output (in --out):
  sentence_scores.jsonl      per sentence: id, unreadable, counts [text, recalled, graph, supported] per category (NAME NUM NEG EVT SAY, rules 1.1),
                             tgf (TGF-core of the sentence, None when nothing to judge), mismatches (text anchors not found + graph anchors not supported; use this to RANK,
                             the geometric mean collapses on 1-2 anchors), and the lists below
  missing_quantities.json    text quantities with no matching quantity in the graph (rules 2.0 NUM: dates and clock times are a separate TIME list), with token span
  missing_event_verbs.json   text verbs (spaCy VERB) with no event concept in the graph, with token span
  summary.json               corpus TGF-core with document bootstrap interval, per-category F, counts
Rules: ranking and counts use the headline rules 1.1; the quantity and TIME lists use the exploratory rules 2.0 (fewer false misses: "no one", numbers inside names, "9 p.m."). The verb list is noisy by design:
auxiliaries and light verbs the annotation expresses as an attribute or abstract predicate also show up; read it as candidates, not errors.
"""
import argparse
import collections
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
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
CATS4 = ("NAME", "NUM", "NEG", "EVT")


def spans_for(doc, wanted, key):
    """First token of the text for every wanted value; key(token) -> value string or None."""
    out, used = [], set()
    for v in wanted:
        for t in doc:
            if t.i not in used and key(t) == v:
                used.add(t.i)
                out.append({"token": t.text, "char_start": t.idx, "char_end": t.idx + len(t.text)})
                break
        else:
            out.append({"token": None, "char_start": None, "char_end": None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out if os.path.isabs(a.out) else ROOT / a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for line in open(ROOT / a.input if not os.path.isabs(a.input) else a.input):
        r = json.loads(line)
        rows.append({"id": r.get("sent_id") or r.get("uid"), "doc_id": r.get("doc_id") or (r.get("sent_id") or r.get("uid") or "").split("-")[0],
                     "text": r["text"], "graph": r.get("graph") or ""})
        if a.limit and len(rows) >= a.limit:
            break
    print(len(rows), "sentences", flush=True)

    # pass 1: headline rules 1.1 (needs GLiNER for names)
    T.set_rules("1.1")
    ts = T.TextSide()
    per, items, unreadable = [], [], 0
    for k, r in enumerate(rows):
        ta, lemmas, _ = ts.anchors(r["text"])
        ga = T.graph_anchors(r["graph"])
        bad = ga is None
        unreadable += bad
        ga = ga or {c: [] for c in T.CATS}
        one = {}
        for c in T.CATS:
            rec, sup = T.match(c, ta[c], ga[c], lemmas, r["text"])
            one[c] = [len(ta[c]), min(rec, len(ta[c])), len(ga[c]), min(sup, len(ga[c]))]
        per.append(one)
        mism = sum((v[0] - v[1]) + (v[2] - v[3]) for c, v in one.items() if c in CATS4)
        # missing event verbs (item level)
        gw = [T.evt_words(c) for c in ga["EVT"]]
        miss_v = [v for v in ta["EVT"] if not any(v in w for w in gw)]
        items.append({"id": r["id"], "doc_id": r["doc_id"], "unreadable": bad, "counts": one, "tgf": T.sentence_tgf(one, CORE), "mismatches": mism, "_verbs": miss_v})
        if (k + 1) % 500 == 0:
            print(k + 1, flush=True)

    # pass 2: quantity and TIME lists with rules 2.0 (spaCy only)
    nlp = ts.nlp
    fast = T.TextSide.__new__(T.TextSide)
    fast.nlp = nlp
    fast.gl = type("G", (), {"predict_entities": lambda self, t, labels=None, threshold=0: []})()
    T.set_rules("2.0")
    q_list, v_list = [], []
    for r, it in zip(rows, items):
        doc = nlp(r["text"])
        f = fast.anchors(r["text"])[0]
        ga = T.graph_anchors(r["graph"]) or {"NUM": [], "TIME": []}
        for cat in ("NUM", "TIME"):
            miss = list((collections.Counter(f[cat]) - collections.Counter(ga.get(cat, []))).elements())
            if miss:
                if cat == "NUM":
                    sp = spans_for(doc, miss, lambda t: str(T.num_norm(t.text)) if (t.like_num or t.lower_ in T.NUMWORDS) else None)
                else:
                    sp = [{"token": None}] * len(miss)
                q_list.append({"sent_id": r["id"], "text": r["text"], "kind": "quantity" if cat == "NUM" else "date_or_time",
                               "missing": [{"value": v, **s} for v, s in zip(miss, sp)], "what": f"the text has this {'quantity' if cat == 'NUM' else 'date/time anchor'} and the graph has no matching one (rules 2.0)"})
        if it["_verbs"]:
            sp = spans_for(doc, it["_verbs"], lambda t: t.lemma_.lower() if t.pos_ == "VERB" else None)
            v_list.append({"sent_id": r["id"], "text": r["text"], "missing": [{"verb_lemma": v, **s} for v, s in zip(it["_verbs"], sp)],
                           "what": "the text has this verb and no event concept in the graph carries it (candidate; may be expressed otherwise)"})
    T.set_rules("1.1")
    with open(out / "sentence_scores.jsonl", "w") as f:
        for it in items:
            it.pop("_verbs")
            f.write(json.dumps(it) + "\n")
    (out / "missing_quantities.json").write_text(json.dumps(q_list, indent=1, ensure_ascii=False))
    (out / "missing_event_verbs.json").write_text(json.dumps(v_list, indent=1, ensure_ascii=False))
    D = stats.by_document(per, [r["doc_id"] for r in rows])
    cnt = {c: [int(x) for x in D.sum(axis=0)[i]] for i, c in enumerate(T.CATS)}
    res = T.scores(cnt, [0] * 7, CORE)
    rng = np.random.default_rng(config.SEED)
    boot = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
    summary = {"input": a.input, "sentences": len(rows), "documents": len(D), "unreadable_graphs": unreadable, "TGF_core": res["TGF"],
               "doc_bootstrap_95": [round(float(np.percentile(boot, 2.5)), 3), round(float(np.percentile(boot, 97.5)), 3)],
               "F": {c: res[c]["F"] for c in CATS4}, "anchors_text_graph": {c: [res[c]["text"], res[c]["graph"]] for c in CATS4},
               "sentences_with_missing_quantity_or_time": len(q_list), "sentences_with_unmatched_verb": len(v_list)}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
