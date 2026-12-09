"""Lookup structure over the sentence graphs of one or many documents + prompt-vs-sentence search.

Built once from the graphs (milliseconds for ~500 sentences), then every query is a few dict
lookups:
  frames     concept (kill-01) -> [(sentence, var)]          lemma2frames  kill -> {kill-01,
  kill-02}
  entities   normalised name ("red cross") -> Entity(name, types, mentions)      (types: the concept
  that carries :name, e.g. country)
  postings   field -> term -> [(sentence, var)]   fields: name (name tokens), concept (lemma of
  every non-name node), number, word (sentence text)
Lexical score = sum over matched terms of field weight * idf (exact evidence from the graph, with
the nodes that matched).
Dense score  = cosine of the prompt with a "card" of each sentence (text + concepts + names) using
bge-base (cached on disk, optional:
               without it, or with dense=False, only the lexical part is used). Dense catches
               paraphrase ("who died" ~ kill-01 / die-01).
hybrid = 0.6 * lexical + 0.4 * dense, each min-max normalised among the searched sentences.
"""

import hashlib
import math
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from graph_editing.graph.doc_graph import lemma

CACHE = Path(__file__).resolve().parents[1] / ".cache"
DENSE_MODEL = "BAAI/bge-base-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "
WEIGHT = {"name": 3.0, "concept": 2.0, "number": 2.0, "word": 0.7}
FRAME_RE = re.compile(r"-\d\d$")
STOP = set(
    """a an the of to in on at for and or but with without from by is are was were be been it its this that these those
make change replace instead say write rewrite sentence sentences paragraph text article document please also then so as about into
all every everywhere whole entire throughout one first last second third more less not no do does did should would can could
remove delete add insert drop put move merge split shorten expand rephrase reword new old""".split()
)


def norm(w):
    """Light stemmer, applied to BOTH sides: killed/kills/killing -> kill, died/die -> di, stopping
    -> stop."""
    w = w.lower()
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    if len(w) >= 3 and w.endswith("e"):
        w = w[:-1]
    if len(w) >= 4 and w[-1] == w[-2] and w[-1] not in "aeiouls":
        w = w[:-1]
    return w


def tokens(text):
    """[(raw, normalised)] content tokens; numbers lose thousands separators (1,500 -> 1500)."""
    out = []
    for w in re.findall(r"\d[\d,]*(?:\.\d+)?|[A-Za-z][A-Za-z'-]*", text):
        w = re.sub(r"['’]s$", "", w).rstrip("'")  # possessive: Mississippi's -> Mississippi
        if not w:
            continue
        if w[0].isdigit():
            out.append((w, w.replace(",", "")))
        elif w.lower() not in STOP and len(w) > 1:
            out.append((w, norm(w)))
            if "-" in w:  # neo-fascist: also its parts, so "fascist" finds it
                out += [(p, norm(p)) for p in w.split("-") if len(p) > 1 and p.lower() not in STOP]
    return out


@dataclass
class Entity:
    name: str
    types: Counter = field(default_factory=Counter)
    mentions: list = field(default_factory=list)  # [(global sentence id, var)]


@dataclass
class Fact:
    """One event of a sentence graph with its participants: who did what to whom. `args` maps
    ARG0/ARG1/... to the labels (name tokens, concept
    lemmas, normalised) of the participant and of what hangs below it (depth 3, coordination
    followed), so 'provide(ARG0=JWHO, ARG1=abortion)' is
    found although the abortion is under `service` under `and`."""

    g: int
    var: str
    frame: str  # normalised frame lemma
    lemma: str
    args: dict = field(default_factory=dict)


@dataclass
class Hit:
    g: int
    doc: str
    idx: int
    lex: float = 0.0
    dense: float = 0.0
    score: float = 0.0
    reasons: list = field(default_factory=list)
    nodes: list = field(default_factory=list)
    exact: bool = (
        False  # evidence from a name / concept / number of the graph, not only words of the text
    )


class GraphIndex:
    def __init__(self, docs, dense=None, cache=True):
        """docs: [DocGraph]. dense: True / False / None (None = use it if the model loads)."""
        self.docs = {d.doc_id: d for d in docs}
        self.sents = [s for d in docs for s in d.sentences]
        self.doc_of = [d.doc_id for d in docs for _ in d.sentences]
        self.slice = {}
        a = 0
        for d in docs:
            self.slice[d.doc_id] = (a, a + len(d.sentences))
            a += len(d.sentences)
        self.frames = defaultdict(list)
        self.lemma2frames = defaultdict(set)
        self.entities = {}
        self.frame_lemma = defaultdict(
            list
            # kill -> [(sentence, var)] for every frame node whose lemma is kill (kill-01, kill-02...)
        )
        self.concept_lemma = defaultdict(list)
        self.dates = defaultdict(
            list
            # ('y', 2022) / ('ym', 2022, 7) / ('ymd', 2022, 7, 6) / ('m', 7) -> [(sentence, var)] from
            # date-entity nodes
        )
        self.facts = []  # [Fact]
        self.facts_by_frame = defaultdict(
            list
            # normalised frame lemma -> [index into facts]   # dog -> [(sentence, var)] for non-frame
            # concepts
        )
        self.post = {f: defaultdict(list) for f in WEIGHT}
        self.cards = []
        for g, s in enumerate(self.sents):
            self._add(g, s)
        n = max(len(self.sents), 1)
        self.idf = {
            f: {t: math.log(1 + n / len({p[0] for p in ps})) for t, ps in d.items()}
            for f, d in self.post.items()
        }
        self.emb = None
        self._dense_wanted, self._cache, self._model = dense, cache, None

    # ---------------------------------------------------------------- build
    def _add(self, g, s):
        lemmas = []
        for var, c in s.nodes.items():
            if c == "name":
                continue
            lem = lemma(c)
            lemmas.append(lem)
            self.post["concept"][norm(lem)].append((g, var))
            (self.frame_lemma if c != lem else self.concept_lemma)[lem].append((g, var))
            if c != lem:
                self.frames[c].append((g, var))
                self.lemma2frames[lem].add(c)
        for var, name in s.names.items():
            key = " ".join(n for _, n in tokens(name)) or name.lower()
            e = self.entities.setdefault(key, Entity(name))
            e.types[lemma(s.nodes[var])] += 1
            e.mentions.append((g, var))
            for _, n in tokens(name):
                self.post["name"][n].append((g, var))
        for src, role, tgt in (s.pg.triples if s.pg else []):
            if (
                role != ":instance"
                and isinstance(tgt, str)
                and re.fullmatch(r"-?\d[\d,]*(?:\.\d+)?", tgt)
            ):
                self.post["number"][tgt.replace(",", "")].append((g, src))
        seen = set()
        for _, n in tokens(s.text):
            if n not in seen:
                seen.add(n)
                self.post["word"][n].append((g, None))
        self._add_dates(g, s)
        self._add_facts(g, s)
        names = ", ".join(s.names.values())
        self.cards.append(f"{s.text} | {' '.join(sorted(set(lemmas)))} | {names}")

    def _add_dates(self, g, s):
        for var, c in s.nodes.items():
            if c != "date-entity":
                continue
            a = s.attrs.get(var, {})
            y, m, d = (a.get(k) for k in (":year", ":month", ":day"))
            y, m, d = (int(x) if x and str(x).isdigit() else None for x in (y, m, d))
            if y:
                self.dates[("y", y)].append((g, var))
            if y and m:
                self.dates[("ym", y, m)].append((g, var))
            if y and m and d:
                self.dates[("ymd", y, m, d)].append((g, var))
            if m:
                self.dates[("m", m)].append((g, var))

    def _labels(self, s, var, depth=3):
        """Normalised labels of a node and what hangs below it: name words and concept lemmas (not
        `name` nodes), following everything but inverse roles."""
        out, todo = set(), [(var, 0)]
        while todo:
            v, dpt = todo.pop()
            c = s.nodes.get(v)
            if c and c != "name":
                out.add(norm(lemma(c)))
            if v in s.names:
                out |= {n for _, n in tokens(s.names[v])}
                out.add(" ".join(n for _, n in tokens(s.names[v])))
            if dpt < depth:
                todo += [
                    (ch, dpt + 1)
                    for role, ch in s.children.get(v, [])
                    if not role.endswith("-of") and role not in (":name",)
                ]
        return out

    def _add_facts(self, g, s):
        if s.pg is None:
            return
        per = {}
        for src, role, tgt in s.pg.triples:
            if role == ":instance" or tgt not in s.nodes:
                continue
            m = re.fullmatch(r":(ARG\d)", role)
            if m and FRAME_RE.search(s.nodes.get(src, "")):
                per.setdefault(src, {}).setdefault(m.group(1), set()).update(self._labels(s, tgt))
            m = re.fullmatch(r":(ARG\d)-of", role)
            if m and FRAME_RE.search(
                s.nodes.get(tgt, "")
            ):  # (n :ARG0-of (x / affect-01)): n is the ARG0 of x
                per.setdefault(tgt, {}).setdefault(m.group(1), set()).update(self._labels(s, src))
        for var, args in per.items():
            lem = lemma(s.nodes[var])
            self.facts_by_frame[norm(lem)].append(len(self.facts))
            self.facts.append(Fact(g, var, norm(lem), lem, args))

    # ---------------------------------------------------------------- lexical
    def lexical(self, prompt, lo=0, hi=None, drop=()):
        """{g: Hit} for sentences in [lo, hi) with any term of the prompt in their postings."""
        hi = len(self.sents) if hi is None else hi
        toks = [(w, n) for w, n in tokens(prompt) if n not in drop]
        qterms = {n for _, n in toks}
        hits = {}

        def add(g, w, reason, var, exact):
            if not lo <= g < hi:
                return
            h = hits.get(g)
            if h is None:
                h = hits[g] = Hit(g, self.doc_of[g], self.sents[g].idx)
            if reason not in h.reasons:
                h.reasons.append(reason)
                h.lex += w
            if var and var not in h.nodes:
                h.nodes.append(var)
            h.exact = h.exact or exact

        # entities: ALL tokens of the name must be in the prompt (partial name tokens count less)
        for key, e in self.entities.items():
            nt = key.split()
            if nt and all(t in qterms for t in nt):
                idf = max(self.idf["name"].get(t, 0) for t in nt)
                for g, var in e.mentions:
                    add(
                        g,
                        WEIGHT["name"] * idf * (1 + 0.2 * (len(nt) - 1)),
                        f"name:{e.name}",
                        var,
                        True,
                    )
        for _, t in toks:
            for g, var in self.post["name"].get(
                t, ()
            ):  # part of a longer name ("mousepox" in "mousepox virus"): weaker
                if f"name:{self.sents[g].names.get(var)}" not in (
                    hits[g].reasons if g in hits else ()
                ):
                    add(g, 1.0 * self.idf["name"][t], f"name-part:{t}", var, True)
            for f in ("concept", "number"):
                for g, var in self.post[f].get(t, ()):
                    add(g, WEIGHT[f] * self.idf[f][t], f"{f}:{t}", var, True)
            for g, _ in self.post["word"].get(t, ()):
                add(g, WEIGHT["word"] * self.idf["word"][t], f"word:{t}", None, False)
        return hits

    # ---------------------------------------------------------------- dense
    def _embedder(self):
        if self._model is None:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(DENSE_MODEL, device="cpu")
        return self._model

    def dense_ready(self):
        """Load or compute the sentence embeddings (cached by content hash). Returns False if dense
        is off or unavailable."""
        if self.emb is not None:
            return True
        if self._dense_wanted is False:
            return False
        try:
            key = hashlib.sha1(("\n".join(self.cards) + DENSE_MODEL).encode()).hexdigest()[:16]
            f = CACHE / f"emb_{key}.npy"
            if self._cache and f.exists():
                self.emb = np.load(f)
            else:
                self.emb = (
                    self._embedder()
                    .encode(
                        self.cards, batch_size=64, normalize_embeddings=True, convert_to_numpy=True
                    )
                    .astype(np.float32)
                )
                if self._cache:
                    CACHE.mkdir(exist_ok=True)
                    np.save(f, self.emb)
            return True
        except Exception as e:  # no model offline, no torch...: lexical only
            if self._dense_wanted:
                raise
            self._dense_wanted = False
            self.dense_error = f"{type(e).__name__}: {e}"
            return False

    def dense(self, prompt, lo, hi):
        q = self._embedder().encode(
            [QUERY_PREFIX + prompt], normalize_embeddings=True, convert_to_numpy=True
        )[0]
        return self.emb[lo:hi] @ q

    # ---------------------------------------------------------------- search
    def search(self, prompt, doc_id=None, drop=()):
        """Hits for the prompt, best first. Restricted to one document if doc_id is given. Every
        sentence of the range gets a dense score when available."""
        lo, hi = self.slice[doc_id] if doc_id else (0, len(self.sents))
        hits = self.lexical(prompt, lo, hi, drop)
        if self.dense_ready():
            cos = self.dense(prompt, lo, hi)
            for g in range(lo, hi):
                h = hits.get(g) or Hit(g, self.doc_of[g], self.sents[g].idx)
                h.dense = float(cos[g - lo])
                hits[g] = h
            c0, c1 = float(cos.min()), float(cos.max())
            lmax = max((h.lex for h in hits.values()), default=0) or 1.0
            for h in hits.values():
                dn = (h.dense - c0) / (c1 - c0) if c1 > c0 else 0.0
                h.score = 0.6 * h.lex / lmax + 0.4 * dn
        else:
            for h in hits.values():
                h.score = h.lex
        return sorted(hits.values(), key=lambda h: -h.score)

    def best_doc(self, prompt):
        """Which document the prompt is about: sum of the 3 best hybrid scores per document."""
        per = defaultdict(list)
        for h in self.search(prompt):
            per[h.doc].append(h.score)
        return (
            max(per, key=lambda d: sum(sorted(per[d], reverse=True)[:3]))
            if per
            else next(iter(self.docs))
        )

    def stats(self):
        return {
            "sentences": len(self.sents),
            "frames": len(self.frames),
            "entities": len(self.entities),
            "dates": len(self.dates),
            "facts": len(self.facts),
            **{f"terms_{f}": len(p) for f, p in self.post.items()},
        }
