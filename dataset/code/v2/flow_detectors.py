"""Detectors for flows A (missing content) and B (attachment), on the expansion and v3 (for the
baseline rate on reviewed gold).

    venv/bin/python dataset/code/v2/flow_detectors.py

A: a NOUN/VERB/ADJ/PROPN of the sentence with no node aligned to it and no concept, name word or value
   in the graph sharing its first 4 letters (lemma or surface), skipping prepositional verbs (using,
   according, including ...), light verbs, discourse words and words inside quotation marks.
B: a clause verb in spaCy (advcl, acl, relcl, xcomp, ccomp, conj of a verb) whose aligned node is
   neither linked to the node aligned to its syntactic head nor to that head's own parent/children:
   the clause probably hangs from the wrong node in the graph.
Writes comparison/results/2026-12-13_detectors/flow_{A,B}_{expansion,v3}.jsonl.
"""

import json
import re
from pathlib import Path

import penman
import spacy
import logging

logging.disable(logging.CRITICAL)
ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "comparison/results/2026-12-13_detectors"
NLP = spacy.load("en_core_web_sm", disable=["ner"])
SKIP = set("""be have do get make go say also however so then well just even still yet thus therefore
instead moreover furthermore indeed actually really very too quite rather already now here there way
thing one lot kind sort bit let will would can could may might must shall should using including based
according regarding compared depending related following given concerning considering involving
excluding called named known take took taken taking give gave giving made keep kept put set come came
got time day part number use""".split())


def stems(graph):
    s = set()
    for c in re.findall(r"/ ([^\s()]+)", graph):
        for p in re.split(r"[-_]", re.sub(r"-\d+$", "", c)):
            if len(p) >= 3:
                s.add(p[:4].lower())
    for v in re.findall(r'"([^"]+)"', graph):
        for w in re.findall(r"[A-Za-z]+", v):
            s.add(w[:4].lower())
    return s


def quoted(text):
    spans = []
    for m in re.finditer(r'"[^"]+"|“[^”]+”', text):
        spans.append((m.start(), m.end()))
    return spans


def run(rows, uid, wk, name):
    A, B, n = [], [], 0
    for s in rows:
        g = s.get("graph")
        if not g or s.get("excluded"):
            continue
        n += 1
        words = s[wk] if isinstance(s[wk], list) else eval(s[wk])
        al = s.get("alignment") or {}
        if isinstance(al, str):
            al = eval(al)
        tok2var = {}
        for v, (a, b) in al.items():
            if a:
                for i in range(a, b + 1):
                    tok2var.setdefault(i, v)
        text = " ".join(words)
        doc = NLP(text)
        qs = quoted(text)
        st = stems(g)
        try:
            t = penman.decode(g)
        except Exception:
            continue
        nbr = {}
        for x, r, y in t.edges():
            nbr.setdefault(x, set()).add(y)
            nbr.setdefault(y, set()).add(x)
        idx = lambda tok: len(text[:tok.idx].split()) + 1
        miss, att = [], []
        for tok in doc:
            i = idx(tok)
            lem = tok.lemma_.lower()
            if tok.pos_ in ("NOUN", "VERB", "ADJ", "PROPN") and lem not in SKIP and len(lem) >= 3 \
                    and i not in tok2var and lem[:4] not in st and tok.text.lower()[:4] not in st \
                    and not any(a <= tok.idx < b for a, b in qs):
                miss.append({"word": tok.text, "pos": tok.pos_, "index": i})
            if tok.pos_ == "VERB" and tok.dep_ in ("advcl", "acl", "relcl", "xcomp", "ccomp") and tok.head is not tok:
                v, h = tok2var.get(i), tok2var.get(idx(tok.head))
                if v and h and v != h:
                    near = nbr.get(h, set()) | {h}
                    for z in list(near):
                        near |= nbr.get(z, set())
                    if v not in near:
                        att.append({"clause_word": tok.text, "index": i, "node": v, "head_word": tok.head.text,
                                    "head_index": idx(tok.head), "head_node": h, "dep": tok.dep_})
        if miss:
            A.append({"uid": s[uid], "missing": miss})
        if att:
            B.append({"uid": s[uid], "attach": att})
    for k, L in (("A", A), ("B", B)):
        with open(OUT / f"flow_{k}_{name}.jsonl", "w") as f:
            for r in L:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{name}: A {len(A)} ({len(A)/n:.1%})  B {len(B)} ({len(B)/n:.1%}) of {n}")


if __name__ == "__main__":
    D = ROOT / "dataset/data"
    run([json.loads(l) for l in open(D / "v3/expansion/model_output/sentences.jsonl")], "uid", "words", "expansion")
    run([json.loads(l) for l in open(D / "v3/reviewed/sentences.jsonl")], "sent_id", "tokens", "v3")
