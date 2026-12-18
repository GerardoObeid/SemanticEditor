"""Experiment 01k: relation-label markers (see README 01k). Exploratory; reads v3 and release gold.

    venv/bin/python comparison/01_perturbation/rel_markers.py
"""
import collections
import json
import os
import random
import re
import sys
from pathlib import Path

import penman
import spacy
from penman.models.noop import model as NOOP

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import sets  # noqa: E402

CUES = {":cause": ["because", "due to", "owing to"], ":condition": ["if", "unless"], ":concession": ["although", "though", "despite"],
        ":purpose": ["in order to", "so that", "so as to"], ":temporal": ["when", "while", "after", "before", "until", "once"]}
OK_DEP = {"mark", "prep", "advmod", "pcomp"}
SWAP = {":cause": ":purpose", ":condition": ":concession", ":purpose": ":manner"}
nlp = spacy.load("en_core_web_sm", disable=["ner", "lemmatizer"])


def cues_in(text):
    doc = nlp(text)
    low = [t.lower_ for t in doc]
    out = collections.Counter()
    for rel, words in CUES.items():
        for w in words:
            parts = w.split()
            for i in range(len(doc) - len(parts) + 1):
                if low[i:i + len(parts)] == parts and (len(parts) > 1 or doc[i].dep_ in OK_DEP):
                    out[rel] += 1
    for t in doc:   # infinitive of purpose: "to" as auxiliary of an adverbial clause
        if t.lower_ == "to" and t.dep_ == "aux" and t.head.dep_ == "advcl":
            out[":purpose"] += 1
    return out


def graph_rels(graph):
    c = collections.Counter()
    try:
        for _, role, _ in penman.decode(graph, model=NOOP).edges():
            if role in CUES:
                c[role] += 1
    except Exception:   # unreadable graph: no relations
        pass
    return c


def relabel(graph, rel, share, rng):
    spots = [m.start(1) for m in re.finditer(r"(?m)^\s*(" + re.escape(rel) + r")\s", graph)]
    chosen = {p for p in spots if rng.random() < share}
    out, last = [], 0
    for p in sorted(chosen):
        out.append(graph[last:p])
        out.append(SWAP[rel])
        last = p + len(rel)
    out.append(graph[last:])
    return "".join(out)


def agreement(rows, cue_cache):
    tot = {r: [0, 0, 0, 0] for r in CUES}   # cues, recalled, graph relations, supported
    for r in rows:
        ct = cue_cache[r["text"]]
        gr = graph_rels(r["graph"])
        for rel in CUES:
            t, g = ct[rel], gr[rel]
            m = min(t, g)
            tot[rel][0] += t
            tot[rel][1] += m
            tot[rel][2] += g
            tot[rel][3] += m
    out = {}
    for rel, (t, rc, g, s) in tot.items():
        out[rel] = {"cues_in_text": t, "matched": rc, "relations_in_graph": g, "recall": round(rc / t, 3) if t else None, "support": round(s / g, 3) if g else None}
    return out


def main():
    release = [{"text": r["text"], "graph": r["graph"], "doc_id": r["file"]} for r in sets.release_gold_all()]
    v3 = [json.loads(l) for l in open(ROOT / "dataset/data/v3/sentences.jsonl")]
    res = {}
    cache = {}
    for name, rows in (("v3", v3), ("release gold", release)):
        for r in rows:
            cache.setdefault(r["text"], cues_in(r["text"]))
        res[name] = agreement(rows, cache)
        print(name, json.dumps(res[name]), flush=True)
    rng = random.Random(config.SEED)
    res["relabel"] = {}
    for rel in SWAP:
        for share in (0.25, 0.5):
            rows = [{**r, "graph": relabel(r["graph"], rel, share, random.Random(f"{config.SEED}|{rel}|{r['sent_id']}"))} for r in v3]
            a = agreement(rows, cache)[rel]
            res["relabel"][f"{rel} -> {SWAP[rel]} at {int(share * 100)} %"] = a
            print(rel, share, a, flush=True)
    # examples of graph relations without a cue (v3)
    ex = collections.defaultdict(list)
    for r in v3:
        ct = cue_cache = cache[r["text"]]
        gr = graph_rels(r["graph"])
        for rel in CUES:
            if gr[rel] > ct[rel] and len(ex[rel]) < 4:
                ex[rel].append((r["sent_id"], r["text"][:130]))
    res["examples_graph_relation_without_cue"] = ex
    (config.results_dir("01_perturbation") / "rel_markers.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
