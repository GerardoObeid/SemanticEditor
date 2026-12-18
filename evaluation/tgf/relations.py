"""REL: relation fidelity between a text and a graph (see comparison/01_perturbation/README.md, 01g).

Reference-free. Needs: a graph in PENMAN, the text, a spaCy pipeline with a dependency parser, and node-to-word alignments
(by default computed with the rule-based aligner, so every graph is treated alike). REL-link ignores role labels (formalism-free);
REL-role uses a small profile of allowed roles (the PropBank/UMR one is below) and may be left out for other formalisms.

    r = RelationSide(nlp)
    c = r.counts(text, graph)      # {"LINK": [pairs, recalled, edges, supported], "ROLE": [checked, agree], "unjudged": n}
"""

import re
from collections import defaultdict, deque
from pathlib import Path
import sys

import penman
from penman.models.noop import model as NOOP

ROOT = Path(__file__).resolve().parents[2]
EPS = 1e-9
CONTENT = {"NOUN", "PROPN", "PRON", "NUM", "VERB", "ADJ"}
KIND = {"nsubj": "subj", "csubj": "subj", "nsubjpass": "subjpass", "csubjpass": "subjpass",
        "dobj": "obj", "dative": "obj", "oprd": "obj", "ccomp": "clause", "xcomp": "clause", "advcl": "clause",
        "amod": "mod", "poss": "mod", "nummod": "mod", "conj": "conj"}
ARG = re.compile(r"^:ARG\d$")


def text_pairs(doc):
    """[(head_index, dep_index, kind)] over content words (0-indexed positions in the whitespace words)."""
    out = []
    for t in doc:
        if t.dep_ == "prep" and t.head.pos_ in CONTENT:
            for c in t.children:
                if c.dep_ == "pobj" and c.pos_ in CONTENT:
                    out.append((t.head.i, c.i, "obl"))
        elif t.dep_ == "agent":
            for c in t.children:
                if c.dep_ == "pobj" and c.pos_ in CONTENT:
                    out.append((t.head.i, c.i, "obl"))
        elif t.dep_ in KIND and t.pos_ in CONTENT and t.head.pos_ in CONTENT and t.head.i != t.i:
            out.append((t.head.i, t.i, KIND[t.dep_]))
    return out


def tree_distance(doc, i, j):
    def chain(k):
        c = [k]
        while doc[c[-1]].head.i != c[-1]:
            c.append(doc[c[-1]].head.i)
        return c
    a, b = chain(i), chain(j)
    common = set(a) & set(b)
    if not common:
        return 99
    return min(a.index(x) + b.index(x) for x in common)


def graph_parts(graph):
    """({var: concept}, [(src, role, tgt)] between instance nodes, inverse roles flipped, name machinery skipped)."""
    g = penman.decode(graph, model=NOOP)
    inst = {s: c for s, r, c in g.triples if r == ":instance"}
    names = {s for s, c in inst.items() if c == "name"}
    edges = []
    for s, r, t in g.triples:
        if r == ":instance" or t not in inst or s in names or t in names:
            continue
        if r.endswith("-of"):
            s, r, t = t, r[:-3], s
        edges.append((s, r, t))
    return inst, edges


def within(adj, a_set, b_set, limit=2):
    """True when some node of a_set reaches some node of b_set in at most `limit` undirected steps."""
    for a in a_set:
        seen, q = {a: 0}, deque([a])
        while q:
            n = q.popleft()
            if n in b_set and n != a:
                return True
            if seen[n] < limit:
                for m in adj[n]:
                    if m not in seen:
                        seen[m] = seen[n] + 1
                        q.append(m)
    return False


class RelationSide:
    def __init__(self, nlp, aligner=None):
        self.nlp = nlp
        self.cache = {}
        if aligner is None:
            sys.path.insert(0, str(ROOT))
            from pipeline import aligner as aligner_module
            aligner = aligner_module.align
        self.align = aligner

    def parse(self, text):
        if text not in self.cache:
            words = text.split()
            from spacy.tokens import Doc
            doc = Doc(self.nlp.vocab, words=words)
            for _, proc in self.nlp.pipeline:
                doc = proc(doc)
            self.cache[text] = (doc, text_pairs(doc))
        return self.cache[text]

    def counts(self, text, graph):
        doc, pairs = self.parse(text)
        out = {"LINK": [len(pairs), 0, 0, 0], "ROLE": [0, 0], "unjudged": 0,
               "KIND": {}}
        for _, _, k in pairs:
            out["KIND"].setdefault(k, [0, 0])[0] += 1
        try:
            inst, edges = graph_parts(graph)
            al = self.align(graph, text)
        except Exception:
            return out                      # unreadable graph: every text pair is missed, nothing to support
        at_word = defaultdict(set)
        words_of = {}
        for v, (s, e) in al.items():
            if v in inst and s > 0:
                words_of[v] = list(range(s - 1, e))
                for w in range(s - 1, e):
                    at_word[w].add(v)
        adj = defaultdict(set)
        for a, _, b in edges:
            adj[a].add(b)
            adj[b].add(a)
        direct = defaultdict(list)
        for a, r, b in edges:
            direct[(a, b)].append(r)
            direct[(b, a)].append("~" + r)
        has_obj = {h for h, _, k in pairs if k == "obj"}
        for h, d, k in pairs:
            H, D = at_word.get(h, set()), at_word.get(d, set())
            if H and D and within(adj, H, D):
                out["LINK"][1] += 1
                out["KIND"][k][1] += 1
                if k in ("subj", "subjpass", "obj"):
                    roles = [r for a in H for b in D for r in direct.get((a, b), []) if not r.startswith("~")]
                    roles = [r for r in roles if ARG.match(r)]
                    if roles:
                        out["ROLE"][0] += 1
                        ok = (k == "subj" and h in has_obj and ":ARG0" in roles) or \
                             (k == "subj" and h not in has_obj) or \
                             (k in ("subjpass", "obj") and any(r != ":ARG0" for r in roles))
                        out["ROLE"][1] += int(ok)
        for a, r, b in edges:
            if a not in words_of or b not in words_of:
                out["unjudged"] += 1
                continue
            out["LINK"][2] += 1
            if any(tree_distance(doc, i, j) <= 2 for i in words_of[a] for j in words_of[b]):
                out["LINK"][3] += 1
        return out


def link_scores(counts):
    """{"R","S","F","present"} from summed LINK counts [pairs, recalled, edges, supported]."""
    t, r, g, s = counts
    R = r / t if t else 1.0
    S = s / g if g else 1.0
    return {"R": round(R, 3), "S": round(S, 3), "F": round(2 * R * S / (R + S + EPS), 3), "present": bool(t or g)}


def role_score(counts):
    return round(counts[1] / counts[0], 3) if counts[0] else None
