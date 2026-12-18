"""Graphs built from the text alone, with no parsing: the adversary of a metric that checks anchors.

    oracle(anchors)   uses TGF's own text-side anchors: an upper bound by construction (it copies what
                      the metric looks for), kept to show what "gaming" looks like
    cheap(text, nlp)  capitalised words, digits, negation words and spaCy verbs only (no GLiNER)
Both return one PENMAN string: an `and` of unconnected entity and event nodes.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluation.tgf import metric as T  # noqa: E402


def _build(names, numbers, negs, events):
    parts = []
    for i, lemma in enumerate(events):
        neg = " :polarity -" if i < negs else ""
        parts.append(f"(e{i} / {lemma}-01{neg})")
    for i, name in enumerate(names):
        ops = " ".join(f':op{j + 1} "{w}"' for j, w in enumerate(name.split()))
        parts.append(f"(p{i} / person :name (m{i} / name {ops}))")
    for i, value in enumerate(numbers):
        parts.append(f"(q{i} / thing :quant {value})")
    if not parts:
        parts = ["(t / thing)"]
    for i in range(max(0, negs - len(events))):   # negations with no event to attach to
        parts.append(f"(n{i} / thing :polarity -)")
    body = "\n".join(f"    :op{i + 1} {p}" for i, p in enumerate(parts))
    return f"(a / and\n{body})"


def oracle(anchors):
    return _build(anchors["NAME"], anchors["NUM"], len(anchors["NEG"]),
                  [re.sub(r"[^a-z_]", "", v) or "x" for v in anchors["EVT"]])


def cheap(text, nlp):
    words = text.split()
    names, cur = [], []
    for i, w in enumerate(words):
        clean = re.sub(r"[^\w]", "", w)
        if clean[:1].isupper() and i > 0:
            cur.append(clean)
        else:
            if cur:
                names.append(" ".join(cur))
            cur = []
    if cur:
        names.append(" ".join(cur))
    numbers = [re.sub(r",", "", w) for w in words if re.fullmatch(r"\d[\d,]*(\.\d+)?", w)]
    negs = sum(1 for w in words if w.lower() in T.NEG_WORDS)
    events = [t.lemma_.lower() for t in nlp(text) if t.pos_ == "VERB" and t.lemma_.isalpha()]
    return _build(names, numbers, negs, events)
