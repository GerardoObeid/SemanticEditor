"""Reference-free check of relation LABELS from discourse cues (English). Exploratory component, not part of TGF-core.

A closed set of cues in the text implies a relation in the graph: because / due to -> cause; if / unless -> condition;
although / though / despite -> concession; in order to / so that / infinitive of purpose -> purpose; when / while / after /
before / until / once -> temporal. Recall = share of cue occurrences (counted per sentence, min of the two counts) found as a
graph relation of that family. Support (graph relations that have a cue) is reported but low by nature: many relations are
legitimately written without these cues. The profile decides which edge labels and concepts count (formats.py).
"""
import collections
import math

import penman
from penman.models.noop import model as NOOP

from evaluation.tgf.formats import PROFILES

CUES = {"cause": ["because", "due to", "owing to"], "condition": ["if", "unless"], "concession": ["although", "though", "despite"],
        "purpose": ["in order to", "so that", "so as to"], "temporal": ["when", "while", "after", "before", "until", "once"]}
OK_DEP = {"mark", "prep", "advmod", "pcomp"}
_NLP = None


def _nlp():
    global _NLP
    if _NLP is None:
        import spacy
        _NLP = spacy.load("en_core_web_sm", disable=["ner", "lemmatizer"])
    return _NLP


def cues_in(text, nlp=None):
    doc = (nlp or _nlp())(text)
    low = [t.lower_ for t in doc]
    out = collections.Counter()
    for fam, words in CUES.items():
        for w in words:
            parts = w.split()
            for i in range(len(doc) - len(parts) + 1):
                if low[i:i + len(parts)] == parts and (len(parts) > 1 or doc[i].dep_ in OK_DEP):
                    out[fam] += 1
    for t in doc:   # infinitive of purpose: "to" as auxiliary of an adverbial clause
        if t.lower_ == "to" and t.dep_ == "aux" and t.head.dep_ == "advcl":
            out["purpose"] += 1
    return out


def graph_relations(graph, profile):
    c = collections.Counter()
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return c
    edges = collections.Counter(r for _, r, _ in g.edges())
    inst = collections.Counter(x for _, _, x in g.instances())
    for fam in CUES:
        c[fam] = sum(edges[e] for e in profile.rel_edges.get(fam, ())) + sum(inst[k] for k in profile.rel_concepts.get(fam, ()))
    return c


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]


def relation_table(rows, fmt="umr", nlp=None):
    """rows: dicts with text and graph. Returns per family: cues, matched, graph relations, recall (+ Wilson 95 %), support."""
    profile = PROFILES[fmt]
    tot = {f: [0, 0, 0] for f in CUES}   # cues, matched, graph relations
    cache = {}
    for r in rows:
        ct = cache.setdefault(r["text"], cues_in(r["text"], nlp))
        gr = graph_relations(r["graph"], profile)
        for f in CUES:
            tot[f][0] += ct[f]
            tot[f][1] += min(ct[f], gr[f])
            tot[f][2] += gr[f]
    return {f: {"cues_in_text": t, "matched": m, "relations_in_graph": g, "recall": round(m / t, 3) if t else None,
                "recall_95": wilson(m, t), "support": round(m / g, 3) if g else None} for f, (t, m, g) in tot.items()}
