"""Detector: content words of the sentence with no node in the graph (the "something is missing"
error of the blind sample).

    venv/bin/python dataset/code/v2/missing_content.py

A word is flagged when (1) spaCy tags it NOUN, PROPN, VERB, ADJ, NUM or a content ADV, (2) no node is
aligned to it, and (3) no concept, name op or value of the graph shares its stem (first 5 letters of
the lemma, or a PropBank alias), so a node with a wrong alignment does not count as missing.
Discourse markers (R13), auxiliaries, copulas and light words are skipped. Run on v3 too, to see the
rate on reviewed gold. Writes comparison/results/2026-12-13_detectors/missing_content_{expansion,v3}.jsonl.
"""

import json
import re
from pathlib import Path

import spacy

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "comparison/results/2026-12-13_detectors"
SKIP = set("""be have do get make go say also however so then well just even still yet thus therefore
instead moreover furthermore indeed actually really very too quite rather already now here there way
thing one lot kind sort bit let will would can could may might must shall should""".split())
NLP = spacy.load("en_core_web_sm", disable=["ner"])


def stems(graph):
    s = set()
    for c in re.findall(r"/ ([^\s()]+)", graph):
        base = re.sub(r"-\d+$", "", c)
        for part in re.split(r"[-_]", base):
            if len(part) >= 3:
                s.add(part[:5].lower())
    for v in re.findall(r'"([^"]+)"', graph):
        for w in re.findall(r"[A-Za-z]+|\d+", v):
            s.add(w[:5].lower())
    for v in re.findall(r":(?:quant|value|year|month|day|op\d)\s+([\d.]+)", graph):
        s.add(v[:5])
    return s


def run(rows, uid, words_key, name):
    out, n_s, n_f = [], 0, 0
    for s in rows:
        g = s.get("graph")
        if not g or s.get("excluded"):
            continue
        words = s[words_key] if isinstance(s[words_key], list) else eval(s[words_key])
        al = s.get("alignment") or {}
        if isinstance(al, str):
            al = eval(al)
        covered = set()
        for a, b in al.values():
            if a:
                covered.update(range(a, b + 1))
        doc = NLP(" ".join(words))
        st = stems(g)
        flags = []
        i = 0
        for tok in doc:
            # map spaCy tokens back to word positions (words are already tokenised)
            i = len(" ".join(words)[:tok.idx].split()) + 1
            lem = tok.lemma_.lower()
            if tok.pos_ not in ("NOUN", "PROPN", "VERB", "ADJ", "NUM", "ADV") or lem in SKIP or len(lem) < 3:
                continue
            if i in covered or lem[:5] in st or tok.text.lower()[:5] in st:
                continue
            flags.append({"word": tok.text, "pos": tok.pos_, "index": i})
        n_s += 1
        if flags:
            n_f += 1
            out.append({"uid": s[uid], "text": s["text"], "missing": flags})
    with open(OUT / f"missing_content_{name}.jsonl", "w") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    words = sum(len(r["missing"]) for r in out)
    print(f"{name}: {n_f} of {n_s} sentences ({n_f/n_s:.1%}) have content words with no node; {words} words")


if __name__ == "__main__":
    D = ROOT / "dataset/data"
    run([json.loads(l) for l in open(D / "v3/expansion/model_output/sentences.jsonl")], "uid", "words", "expansion")
    run([json.loads(l) for l in open(D / "v3/reviewed/sentences.jsonl")], "sent_id", "tokens", "v3")
