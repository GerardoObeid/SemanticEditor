"""Experiment 02d: where does the NUM category lose? For every text number (rules 1.1) that the graph does not carry as a number,
say whether its digits appear ANYWHERE in the graph (then it is a convention/extractor matter) or NOWHERE (candidate annotation miss),
and what kind of number it is. Also the graph numbers that the text does not have. Descriptive; nothing is decided here.

    venv/bin/python comparison/02_tgf_on_data/number_misses.py
"""
import collections
import json
import os
import re
import sys
from pathlib import Path

import penman
import spacy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf.metric import num_norm  # noqa: E402

NAME_ENTS = {"PERSON", "ORG", "GPE", "LOC", "FAC", "PRODUCT", "EVENT", "WORK_OF_ART", "NORP", "LAW", "LANGUAGE"}


def kind(tok):
    w = tok.lower_
    if not (w[:1].isdigit() or w[:1] == "-" and w[1:2].isdigit()):
        return "number word (one, two, ...)"
    n = num_norm(tok.text)
    try:
        v = float(n)
    except Exception:
        return "other"
    if tok.ent_type_ in NAME_ENTS:
        return "inside a name or title"
    if 1900 <= v <= 2100 and float(v).is_integer() and "," not in tok.text:
        return "year"
    if tok.ent_type_ in ("MONEY", "PERCENT", "QUANTITY"):
        return "money / percent / quantity"
    if tok.ent_type_ in ("TIME", "DATE"):
        return "time or date part"
    return "small integer (<=10)" if v <= 10 and float(v).is_integer() else "other number"


def main():
    T.set_rules("1.1")
    nlp = spacy.load("en_core_web_sm")
    ts = T.TextSide.__new__(T.TextSide)
    ts.nlp = nlp
    ts.gl = type("G", (), {"predict_entities": lambda self, t, labels=None, threshold=0: []})()
    release = [{**r, "doc_id": r["file"]} for r in sets.release_gold_all()]
    out = {}
    for name, rows in {"v2": sets.v2_all(), "release deduplicated": release}.items():
        by_kind = collections.Counter()
        carried = collections.Counter()
        absent_kind = collections.Counter()
        total = hits = 0
        extra_n = graph_n = 0
        samples = collections.defaultdict(list)
        extra_samples = []
        for r in rows:
            ta, _, _ = ts.anchors(r["text"])
            ga = T.graph_anchors(r["graph"]) or {"NUM": []}
            tn, gn = collections.Counter(ta["NUM"]), collections.Counter(ga["NUM"])
            total += sum(tn.values())
            hits += sum((tn & gn).values())
            graph_n += sum(gn.values())
            missing = tn - gn
            surplus = gn - tn
            extra_n += sum(surplus.values())
            if surplus and len(extra_samples) < 400:
                extra_samples.append((r["text"], list(surplus), r["graph"]))
            if missing:
                doc = nlp(r["text"])
                toks = {}
                for t in doc:
                    if t.like_num or t.lower_ in T.NUMWORDS:
                        toks.setdefault(num_norm(t.text), t)
                where = {}
                try:
                    g = penman.decode(r["graph"], model=T.NOOP)
                    for _, rel, tgt in g.attributes():
                        v = num_norm(tgt) if isinstance(tgt, str) else None
                        if tgt and tgt.startswith('"'):
                            for d in re.findall(r"\d+(?:\.\d+)?", tgt):
                                where.setdefault(str(num_norm(d)), "inside a quoted string (name)")
                        elif v is not None:
                            where.setdefault(str(v), "attribute " + rel)
                    for _, rel, c in g.instances():
                        v = num_norm(c) if isinstance(c, str) else None
                        if v is not None:
                            where.setdefault(str(v), "as a concept")
                except Exception:
                    pass
                for n, c in missing.items():
                    t = toks.get(n)
                    k = kind(t) if t is not None else "after joining scale words"
                    by_kind[k] += c
                    sn = str(n)
                    place = where.get(sn) or where.get(sn[:-2] if sn.endswith(".0") else sn)
                    carried[(k, place or "NOWHERE")] += c
                    present = place is not None
                    if not present:
                        absent_kind[k] += c
                        if len(samples[k]) < 6:
                            samples[k].append((r["text"][:160], n))
        out[name] = {"text_numbers": total, "found": hits, "missed": total - hits, "graph_numbers": graph_n, "graph_numbers_not_in_text": extra_n,
                     "missed_by_kind": dict(by_kind.most_common()), "missed_and_digits_absent_from_graph": dict(absent_kind.most_common()),
                     "missed_by_kind_and_where_the_graph_has_it": {f"{a} | {b}": c for (a, b), c in carried.most_common()},
                     "samples_absent": {k: v for k, v in samples.items()},
                     "unsupported_graph_number_samples": [(a[:120], b) for a, b, _ in extra_samples[:10]]}
    (config.results_dir("02_tgf_on_data") / "number_misses.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for k, v in out.items():
        print("\n==", k, {x: v[x] for x in ("text_numbers", "found", "missed", "graph_numbers", "graph_numbers_not_in_text")})
        print(" missed by kind:", v["missed_by_kind"])
        print(" missed AND digits absent from graph:", v["missed_and_digits_absent_from_graph"])
        for a, c in list(v["missed_by_kind_and_where_the_graph_has_it"].items())[:14]:
            print("   ", c, a)


if __name__ == "__main__":
    main()
