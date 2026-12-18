"""Detectors of probable errors in sentence graphs, from the text and the word alignments. No LLM.

    venv/bin/python dataset/code/v2/detectors.py SENTENCES.jsonl OUT.jsonl

SENTENCES: one line per sentence with `graph`, `alignment` ({var: [first, last]}, 1-indexed, 0-0 =
none) and the tokens in `tokens` (v2/v3) or `words` (model output); id in `sent_id` or `uid`.
OUT: one line per alert {id, detector, var, concept, words, what}.

The text is parsed with spaCy on the given tokens (so token i of spaCy is token i+1 of the
alignment). Detectors:
  D6 wrong_word   an event concept `lemma-NN` aligned to words whose lemma is neither the frame
                  lemma nor one of the PropBank aliases of any roleset of that lemma
  D7 role_swap    active clause: the syntactic subject is aligned to the event's :ARG1 and the
                  object to its :ARG0; passive: the passive subject is :ARG0 and the by-agent :ARG1
  D3 negation     `not / n't / never` attached to the aligned verb, but the event has no
                  `:polarity -` and an affirmative strength
  D9 hedge        a modal auxiliary or hedge adverb attached to the aligned verb (may, might,
                  could, probably, possibly...) while the event is full-affirmative
  D9 habitual     a frequency adverb attached to the aligned verb (always, usually, often, every
                  day...) while :aspect is not habitual
  D9 progressive  `be` + -ing on the aligned verb while :aspect is performance
Detectors D1-D5 (numbers, dates, names, negation, events at sentence level) are TGF-core's lists
(comparison/02_tgf_on_data/score_file.py); D11 is the official validator.
"""

import json
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

import penman
import spacy
from spacy.tokens import Doc

logging.disable(logging.CRITICAL)
ROOT = Path(__file__).resolve().parents[3]

ALIASES = defaultdict(set)
for line in open(ROOT / "propbank/data/frames.jsonl"):
    r = json.loads(line)
    lem = r["lemma"]
    ALIASES[lem].add(lem.replace("_", " "))
    for _, a in r.get("aliases", []):
        ALIASES[lem].add(a.replace("_", " ").lower())

HEDGE = {"may", "might", "could", "should", "probably", "possibly", "perhaps", "maybe", "likely", "presumably", "reportedly", "allegedly", "apparently", "seemingly"}
NEG = {"not", "n't", "never", "no"}
HABIT = {"always", "usually", "often", "sometimes", "generally", "typically", "regularly", "frequently", "normally", "daily", "weekly", "routinely", "constantly"}

nlp = spacy.load("en_core_web_sm")
from nltk.stem import PorterStemmer  # noqa: E402

_ST = PorterStemmer()


def stems(s):
    """Stems of the parts of a word or lemma ('co-host', 'go_to_sleep', 'protesters')."""
    s = s.lower().replace("our", "or")  # labour/labor, colour/color
    parts = [x for x in re.split(r"[\s_\-]+", s) if x]
    out = {_ST.stem(x) for x in parts} | {_ST.stem(s.replace("-", "").replace("_", ""))}
    for x in parts:  # re-sentenced, pre-washing, un-attended, co-host
        for pre in ("re", "pre", "un", "co", "over", "under", "out", "mis", "dis"):
            if x.startswith(pre) and len(x) - len(pre) >= 4:
                out.add(_ST.stem(x[len(pre):]))
    return out


def same_word(lem, words):
    """True when the aligned words are a form of the frame lemma or of one of its aliases."""
    target = set()
    for a in ALIASES.get(lem, set()) | {lem}:
        target |= stems(a)
    got = set()
    for w in words:
        got |= stems(w)
    if target & got:
        return True
    # derivations the stemmer misses (protesters/protest, enforcement/enforce): shared prefix of 5+
    return any(min(len(a), len(b)) >= 5 and a[:5] == b[:5] for a in target for b in got)


def parse(tokens):
    doc = Doc(nlp.vocab, words=tokens)
    for _, proc in nlp.pipeline:
        doc = proc(doc)
    return doc


def info(graph):
    g = penman.decode(graph)
    inst = {v: c for v, _, c in g.instances()}
    attrs = defaultdict(dict)
    for v, r, x in g.attributes():
        attrs[v][r] = x
    args = defaultdict(dict)
    for s, r, t in g.edges():
        if re.fullmatch(r":ARG\d", r):
            args[s][r] = t
    return inst, attrs, args


def span(al, v):
    a = al.get(v)
    if not a or a[0] == 0:
        return []
    return list(range(a[0] - 1, a[1]))


def head_token(doc, idx):
    """The syntactic head among aligned tokens: the one whose head is outside the span."""
    s = set(idx)
    for i in idx:
        if doc[i].head.i not in s or doc[i].head.i == i:
            return doc[i]
    return doc[idx[0]] if idx else None


def detect(rid, tokens, graph, al):
    out = []
    inst, attrs, args = info(graph)
    doc = parse(tokens)

    def alert(det, v, what):
        out.append({"id": rid, "detector": det, "var": v, "concept": inst.get(v),
                    "words": " ".join(tokens[i] for i in span(al, v)), "what": what})

    for v, c in inst.items():
        if not isinstance(c, str):
            continue
        m = re.fullmatch(r"(.+)-(\d\d)", c)
        idx = span(al, v)
        if not idx:
            continue
        if m and not c.endswith(("-91", "-92")):
            lem = m.group(1)
            words = {doc[i].lemma_.lower() for i in idx} | {doc[i].text.lower() for i in idx}
            phrase = " ".join(doc[i].lemma_.lower() for i in idx)
            ok = ALIASES.get(lem, {lem.replace("_", " ")}) | {lem.replace("_", " ")}
            if m.group(2) != "00" and not (words & ok or phrase in ok or same_word(lem, [tokens[i] for i in idx] + list(words))):
                func = all(doc[i].pos_ in ("ADP", "AUX", "DET", "PRON", "NUM", "PART", "CCONJ", "SCONJ", "PUNCT", "X") or len(tokens[i]) < 2 for i in idx)
                alert("D6a_aligned_to_function_word" if func else "D6b_other_word", v,
                      f"{c} aligned to '{' '.join(tokens[i] for i in idx)}' (lemmas {sorted(words)})")
        tok = head_token(doc, idx)
        if tok is None or tok.pos_ not in ("VERB", "AUX", "ADJ"):
            continue
        kids = list(tok.children)
        a = attrs.get(v, {})
        strength = str(a.get(":modal-strength", ""))
        # D7 role swap
        subj = [k for k in kids if k.dep_ in ("nsubj",)]
        obj = [k for k in kids if k.dep_ in ("dobj", "obj")]
        npass = [k for k in kids if k.dep_ == "nsubjpass"]
        agent = [g for k in kids if k.dep_ == "agent" for g in k.children if g.dep_ == "pobj"]
        tok_of = {}
        for role, t in args.get(v, {}).items():
            for i in span(al, t):
                tok_of[i] = role
        if subj and obj and tok_of.get(subj[0].i) == ":ARG1" and tok_of.get(obj[0].i) == ":ARG0":
            alert("D7_role_swap", v, f"active: subject '{subj[0].text}' is :ARG1 and object '{obj[0].text}' is :ARG0")
        if npass and agent and tok_of.get(npass[0].i) == ":ARG0" and tok_of.get(agent[0].i) == ":ARG1":
            alert("D7_role_swap", v, f"passive: subject '{npass[0].text}' is :ARG0 and agent '{agent[0].text}' is :ARG1")
        if ":aspect" not in a:
            continue
        # D3 negation on this verb
        neg = [k for k in kids if k.dep_ == "neg" or k.lower_ in ("never",)]
        if neg and a.get(":polarity") != "-" and not strength.endswith("negative"):
            alert("D3_negation", v, f"'{neg[0].text}' on the verb, no :polarity - and strength {strength or 'none'}")
        # D9 hedge
        hed = [k for k in kids if k.lower_ in HEDGE and k.dep_ in ("aux", "advmod")]
        if hed and strength == "full-affirmative":
            alert("D9_hedge", v, f"'{hed[0].text}' on the verb, strength full-affirmative")
        # D9 habitual
        hab = [k for k in kids if k.lower_ in HABIT and k.dep_ == "advmod"]
        if hab and a.get(":aspect") != "habitual":
            alert("D9_habitual", v, f"'{hab[0].text}' on the verb, aspect {a.get(':aspect')}")
        # D9 progressive
        prog = tok.tag_ == "VBG" and any(k.dep_ == "aux" and k.lemma_ == "be" for k in kids)
        if prog and a.get(":aspect") == "performance":
            alert("D9_progressive", v, "be + -ing on the verb, aspect performance")
    return out


def main(inp, outp):
    n = 0
    with open(outp, "w") as f:
        for line in open(inp):
            r = json.loads(line)
            if not r.get("graph"):
                continue
            toks = r.get("tokens") or r.get("words")
            rid = r.get("sent_id") or r.get("uid")
            try:
                for a in detect(rid, toks, r["graph"], r.get("alignment", {})):
                    f.write(json.dumps({**a, "text": r["text"]}, ensure_ascii=False) + "\n")
                    n += 1
            except Exception as e:
                f.write(json.dumps({"id": rid, "detector": "error", "what": str(e)[:200]}) + "\n")
    print(n, "alerts")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
