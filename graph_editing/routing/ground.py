"""Grounding: what in the document is the prompt talking about?

1. Analyse the prompt with spaCy (POS, lemmas, noun chunks, proper names, numbers): candidate
  ENTITIES (names, proper/common nouns), FRAMES (verbs,
   predicate adjectives), NUMBERS. No keyword lists: instruction words ("change", "replace") simply
   fail to ground in the document.
2. Ground each candidate in the vocabulary of the document graphs: entities (names), frames (lemma
  of every `-01` node), concepts (other nodes), numbers.
   exact (same normalised lemma / name tokens) -> score 1.0; otherwise embedding similarity
   (bge-base) of the word with the vocabulary item, accepted
   from SEM_THRESHOLD (0.80: died~die 0.80, illness~disease 0.86; unrelated words stay <= 0.78).
3. Candidates that ground nowhere are NOVEL material (xray, smallpox, 300): what the user wants to
  bring in, for the planner.
4. Sentences are scored from the groundings: sum of kind weight x grounding score x idf(item) over
  the items a sentence contains.
"""

import hashlib
import math
import re

import numpy as np

from graph_editing.routing.index import CACHE, DENSE_MODEL, norm, tokens

SEM_THRESHOLD = 0.80
KIND_WEIGHT = {
    "entity": 3.0,
    "number": 2.0,
    "frame": 2.0,
    "concept": 1.5,
    "text": 1.0,
    "date": 2.5,
    "fact": 5.0,
    # "text": the word occurs in the sentence text but the graph has no such node (graphs are imperfect)
}
# a value the prompt says should REPLACE another ("2022 should be 2021": 2021) is not evidence about
# where to edit
NEW_VALUE_FACTOR = 0.15
# semantic neighbours of a word that ALREADY has an exact match are added only above this (abortions
# ~ abort)
SEM_EXTRA = 0.85
CONTENT_POS = {"NOUN", "PROPN", "VERB", "ADJ", "NUM"}
_nlp = None
COARSE = {"NOUN": "N", "PROPN": "N", "VERB": "V", "ADJ": "A", "NUM": "M"}


def nlp():
    global _nlp
    if _nlp is None:
        import spacy

        # parser/tagger/lemmatizer are enough; names are matched against the graph's own names
        _nlp = spacy.load("en_core_web_sm", disable=["ner"])
    return _nlp


MONTHS = {
    m: i + 1
    for i, m in enumerate(
        "january february march april may june july august september october november december".split()
    )
}
MONTHS.update({m[:3]: i for m, i in list(MONTHS.items())})
DATE_RE = re.compile(
    r"\b(?:(?P<m1>"
    + "|".join(MONTHS)
    + r")\.?(?:\s+(?P<d1>\d{1,2})(?:st|nd|rd|th)?)?(?:,?\s+(?P<y1>(?:1[5-9]|20)\d\d))?|(?P<y2>(?:1[5-9]|20)\d\d))\b",
    re.I,
)


def prompt_dates(prompt):
    """[(char start, char end, (year, month, day))] with None for missing parts: 'July 6, 2022',
    'March 2017', 'in March', '2022'. Month alone needs a capital or a following year/day."""
    out = []
    for m in DATE_RE.finditer(prompt):
        y = m.group("y1") or m.group("y2")
        mo = MONTHS.get(m.group("m1").lower()) if m.group("m1") else None
        d = m.group("d1")
        if (
            m.group("m1")
            and m.group("m1").lower() == "may"
            and not (y or d or m.group("m1")[0].isupper())
        ):
            continue  # the modal verb "may"
        out.append((m.start(), m.end(), (int(y) if y else None, mo, int(d) if d else None)))
    return out


def label_match(a, b):
    """Same label, or one is the stem of the other (abortion ~ abort, dehydration ~ dehydrate):
    common prefix >= 4 chars and >= 75% of the shorter."""
    if a == b:
        return True
    p = 0
    for x, y in zip(a, b):
        if x != y:
            break
        p += 1
    return p >= 4 and p >= 0.75 * min(len(a), len(b))


def _span_idx(tok):
    """Indices of the content tokens under `tok` (its whole phrase)."""
    return {t.i for t in tok.subtree if t.pos_ in ("NOUN", "PROPN", "NUM", "PRON") or t.like_num}


def old_new(doc):
    """({token index}, {token index}): which phrases the prompt says are OLD (to be replaced) and
    NEW (what replaces them), from the syntax:
    'X instead of Y' (X new, Y old), 'V <old> with/to/for/by <new>', '<number|name> should be
    <number|name>' (subject old, complement new),
    '<new> not <old>' for two values of the same kind. Not a keyword list for intent: only the
    old/new roles of values are read.
    """
    old, new = set(), set()
    for t in doc:
        if t.lower_ == "instead":
            pob = [
                o
                for c in t.children
                if c.dep_ == "prep" and c.lower_ == "of"
                for o in c.children
                if o.dep_ == "pobj"
            ]
            if pob:
                old |= _span_idx(pob[0])
                obj = [c for c in t.head.children if c.dep_ in ("dobj", "attr", "oprd")]
                if obj:
                    new |= _span_idx(obj[0])
        if t.pos_ == "VERB":
            obj = [c for c in t.children if c.dep_ in ("dobj", "nsubjpass")]
            prep = [
                c
                for c in t.children
                if c.dep_ in ("prep", "dative") and c.lower_ in ("with", "to", "for", "by", "into")
            ]
            if obj and prep:
                po = [c for c in prep[0].children if c.dep_ == "pobj"]
                if po:
                    old |= _span_idx(obj[0])
                    new |= _span_idx(po[0])
        if t.lemma_ == "be" or t.dep_ == "ROOT":
            subj = [c for c in t.children if c.dep_ in ("nsubj", "nsubjpass")]
            comp = [c for c in t.children if c.dep_ in ("attr", "acomp", "oprd")]
            if subj and comp:
                a, b = _span_idx(subj[0]), _span_idx(comp[0])

                def nums(ids):
                    return any(doc[i].like_num or doc[i].pos_ == "NUM" for i in ids)

                if (
                    a
                    and b
                    and ((nums(a) and nums(b)) or (all(doc[i].pos_ == "PROPN" for i in a | b)))
                ):
                    old |= a
                    new |= b
    for i, t in enumerate(doc):
        if (
            t.lower_ == "instead" and i + 1 < len(doc) and doc[i + 1].lower_ == "of"
        ):  # token-level: "<new> instead of <old>" (quotes, verbs, odd parses)
            c = [
                j
                for j in range(i + 2, len(doc))
                if not doc[j].is_punct and not doc[j].is_space and doc[j].pos_ not in ("DET", "ADP")
            ]
            b = [
                j
                for j in range(i - 1, -1, -1)
                if not doc[j].is_punct
                and not doc[j].is_space
                and doc[j].pos_ not in ("DET", "ADP", "AUX")
            ]
            if c and b:
                old.add(doc[c[0]].i)
                new.add(doc[b[0]].i)
        if t.pos_ == "VERB":  # "<old> should be called <new>"
            obj = [c for c in t.children if c.dep_ in ("dobj", "nsubjpass")]
            op = [c for c in t.children if c.dep_ in ("oprd", "xcomp", "attr")]
            if obj and op and t.lemma_ in ("call", "name", "rename", "label", "term"):
                old |= _span_idx(obj[0])
                new |= _span_idx(op[0])
        if t.lower_ == "not" and 0 < i < len(doc) - 1:
            left = next(
                (
                    doc[j]
                    for j in range(i - 1, -1, -1)
                    if doc[j].pos_ in ("NUM", "PROPN") or doc[j].like_num
                ),
                None,
            )
            if left is not None:
                if left.like_num or left.pos_ == "NUM":

                    def same(x):
                        return x.like_num or x.pos_ == "NUM"

                else:

                    def same(x):
                        return x.pos_ == "PROPN"

                right = next(
                    (doc[j] for j in range(i + 1, min(len(doc), i + 5)) if same(doc[j])), None
                )
                if right is not None:
                    new.add(left.i)
                    old.add(right.i)
    return old - new, new - old


class Grounding:
    __slots__ = ("span", "kind", "item", "score", "how", "sites", "idf", "pos", "ti", "role")

    def __init__(self, span, kind, item, score, how, sites, idf=1.0, pos="", ti=-1):
        (
            self.span,
            self.kind,
            self.item,
            self.score,
            self.how,
            self.sites,
            self.idf,
            self.pos,
            self.ti,
        ) = (span, kind, item, score, how, sites, idf, pos, ti)
        self.role = ""  # "old" / "new" when the prompt says one value replaces another

    def __repr__(self):
        return f"{self.span!r}->{self.kind}:{self.item} {self.score:.2f} ({self.how}, {len(self.sites)} nodes)"

    def to_dict(self):
        return {
            "span": self.span,
            "kind": self.kind,
            "item": self.item,
            "score": round(self.score, 2),
            "how": self.how,
            "nodes": len(self.sites),
            **({"role": self.role} if self.role else {}),
        }


class Grounder:
    def __init__(self, index):
        self.ix = index
        self._pos = {}
        items = []  # (kind, text, postings)
        for key, e in index.entities.items():
            items.append(("entity", e.name, e.mentions))
        for lem, post in index.frame_lemma.items():
            items.append(("frame", lem, post))
        for lem, post in index.concept_lemma.items():
            items.append(("concept", lem, post))
        self.items = items
        self.idf = [
            math.log(1 + len(index.sents) / max(1, len({g for g, _ in p}))) for _, _, p in items
        ]
        self.exact = {}  # normalised key -> [item idx] (names also by each name token, weaker)
        self.part = {}
        for i, (kind, text, _) in enumerate(items):
            toks = [n for _, n in tokens(text)] or [text.lower()]
            if kind == "entity":
                self.exact.setdefault(" ".join(toks), []).append(i)
                if len(toks) > 1:
                    for t in toks:
                        self.part.setdefault(t, []).append(i)
            else:
                self.exact.setdefault(norm(text), []).append(i)
        self.sub = (
            {}
            # contiguous sub-names: "supreme court" -> {"Supreme Court of United States"} (stop words
            # "of/the" skipped)
        )
        for i, (kind, text, _) in enumerate(items):
            if kind == "entity":
                toks = [n for _, n in tokens(text) if n not in ("of", "the", "for", "and")]
                for a in range(len(toks)):
                    for b in range(a + 2, len(toks) + 1):
                        if b - a < len(toks):
                            self.sub.setdefault(" ".join(toks[a:b]), []).append(i)
        self.acr = (
            {}
            # acronym of a multi-word name: "Procter & Gamble" -> pg, "Jackson Women's Health
            # Organization" -> jwho
        )
        for i, (kind, text, _) in enumerate(items):
            if kind == "entity":
                ws = [w for w, n in tokens(text) if n not in ("of", "the", "for", "and")]
                if len(ws) >= 2:
                    self.acr.setdefault("".join(w[0] for w in ws).lower(), []).append(i)
        # semantic matching only against frames / concepts
        self.vocab_idx = [i for i, it in enumerate(items) if it[0] != "entity"]
        texts = [items[i][1] for i in self.vocab_idx]
        key = hashlib.sha1(("\n".join(texts) + DENSE_MODEL).encode()).hexdigest()[:16]
        f = CACHE / f"vocab_{key}.npy"
        if f.exists():
            self.emb = np.load(f)
        else:
            self.emb = (
                index._embedder()
                .encode(texts, batch_size=128, normalize_embeddings=True, convert_to_numpy=True)
                .astype(np.float32)
            )
            CACHE.mkdir(exist_ok=True)
            np.save(f, self.emb)

    # ---------------------------------------------------------------- analysis of the prompt
    @staticmethod
    def imperative(t):
        """A verb that is the instruction itself ("say", "make", "remove"): the root of the request,
        or conjoined to it, with no subject of its own."""
        if t.pos_ != "VERB" or any(c.dep_ in ("nsubj", "nsubjpass", "expl") for c in t.children):
            return False
        return t.dep_ == "ROOT" or (t.dep_ == "conj" and Grounder.imperative(t.head))

    def candidates(self, prompt, drop=()):
        """[(surface, lemma, pos, token index)] content tokens of the prompt, minus the instruction
        verbs and operation words in `drop` (normalised)."""
        out = []
        for t in nlp()(prompt):
            if self.imperative(t):
                continue
            if (
                t.pos_ in CONTENT_POS
                and not t.like_num
                or (t.like_num and re.search(r"\d", t.text))
            ):
                lem = t.lemma_.lower() if t.pos_ != "PROPN" else t.text.lower()
                if norm(lem) in drop or norm(t.text) in drop:
                    continue
                out.append((t.text, lem, t.pos_, t.i))
        return out

    def ground(self, prompt, doc_id=None, drop=()):
        """-> (groundings, novel): groundings restricted to the sentences of `doc_id`; novel = spans
        that ground nowhere."""
        lo, hi = self.ix.slice[doc_id] if doc_id else (0, len(self.ix.sents))
        pdoc = nlp()(prompt)
        cands = self.candidates(prompt, drop)
        doc_toks = [t for t in pdoc]
        used, gs, novel = set(), [], []
        # 0. dates ("July 6, 2022", "March 2017", "2022"): matched against the date nodes of the
        #   graphs, not as loose numbers
        for a, b, (y, m, d) in prompt_dates(prompt):
            key = (
                ("ymd", y, m, d)
                if (y and m and d)
                else ("ym", y, m) if (y and m) else ("y", y) if y else ("m", m) if m else None
            )
            toks = [t.i for t in pdoc if a <= t.idx < b]
            used |= set(toks)
            p = [(g, v) for g, v in self.ix.dates.get(key, ()) if lo <= g < hi] if key else []
            if p:
                spec = 1.0 if (y and m and d) else 0.8 if (y and m) else 0.6
                gs.append(
                    Grounding(
                        prompt[a:b],
                        "date",
                        "-".join(str(x) for x in key[1:]),
                        spec,
                        "exact",
                        p,
                        math.log(1 + len(self.ix.sents) / max(1, len({g for g, _ in p}))),
                        "NUM",
                        toks[0] if toks else -1,
                    )
                )
            elif key:
                novel.append(prompt[a:b])

        def sites(i):
            return [(g, v) for g, v in self.items[i][2] if lo <= g < hi]

        # 1. multi-word names, longest first (surface tokens, same normalisation as the index)
        surf = [
            (t.i, norm(re.sub(r"[^\w'-]", "", t.text)))
            for t in doc_toks
            if not t.is_punct and not t.is_space and (t.text.lower() not in ("the", "a", "an"))
        ]
        for n in (4, 3, 2):
            for a in range(len(surf) - n + 1):
                span = surf[a : a + n]
                if any(i in used for i, _ in span):
                    continue
                for it in self.exact.get(" ".join(k for _, k in span), []):
                    if self.items[it][0] == "entity" and sites(it):
                        gs.append(
                            Grounding(
                                " ".join(doc_toks[i].text for i, _ in span),
                                "entity",
                                self.items[it][1],
                                1.0,
                                "exact",
                                sites(it),
                                self.idf[it],
                                "PROPN",
                                span[0][0],
                            )
                        )
                        used |= {i for i, _ in span}
                        for sub in self.sub.get(
                            " ".join(k for _, k in span if k not in ("of", "the")), []
                        ):  # longer names that CONTAIN this one too
                            if sub != it and sites(sub):
                                gs.append(
                                    Grounding(
                                        " ".join(doc_toks[i].text for i, _ in span),
                                        "entity",
                                        self.items[sub][1],
                                        0.9,
                                        "name-sub",
                                        sites(sub),
                                        self.idf[sub],
                                        "PROPN",
                                        span[0][0],
                                    )
                                )
        # 1b. a multi-word prompt name that is PART of a longer graph name ("Supreme Court" in
        # "Supreme Court of United States")
        for n in (3, 2):
            for a in range(len(surf) - n + 1):
                span = surf[a : a + n]
                if any(i in used for i, _ in span):
                    continue
                for it in self.sub.get(" ".join(k for _, k in span if k not in ("of", "the")), []):
                    if sites(it):
                        gs.append(
                            Grounding(
                                " ".join(doc_toks[i].text for i, _ in span),
                                "entity",
                                self.items[it][1],
                                0.9,
                                "name-sub",
                                sites(it),
                                self.idf[it],
                                "PROPN",
                                span[0][0],
                            )
                        )
                if any(g.span == " ".join(doc_toks[i].text for i, _ in span) for g in gs):
                    used |= {i for i, _ in span}
        # 2. single tokens: exact entity name, exact frame/concept lemma, entity-name part, number,
        #   then semantic
        for surface, lem, pos, i in cands:
            if i in used:
                continue
            k_s, k_l = norm(re.sub(r"[^\w'-]", "", surface)), norm(lem)
            hit = []
            if re.search(r"\d", surface):
                num = surface.replace(",", "")
                p = [(g, v) for g, v in self.ix.post["number"].get(num, ()) if lo <= g < hi]
                if p:
                    gs.append(
                        Grounding(
                            surface,
                            "number",
                            num,
                            1.0,
                            "exact",
                            p,
                            math.log(
                                1
                                + len(self.ix.sents)
                                / max(1, len({g for g, _ in self.ix.post["number"][num]}))
                            ),
                            "NUM",
                            i,
                        )
                    )
                    used.add(i)
                    continue
                novel.append(surface)
                continue
            for it in dict.fromkeys(
                self.exact.get(k_s, []) + self.exact.get(k_l, [])
            ):  # every exact item: frame AND concept of the same lemma
                if sites(it):
                    hit.append(
                        Grounding(
                            surface,
                            self.items[it][0],
                            self.items[it][1],
                            1.0,
                            "exact",
                            sites(it),
                            self.idf[it],
                            pos,
                            i,
                        )
                    )
            clean = re.sub(r"[^A-Za-z]", "", surface)
            if len(clean) >= 2 and (
                clean.isupper() or "&" in surface
            ):  # an acronym written as one: P&G, JWHO, NASA
                for it in self.acr.get(clean.lower(), []):
                    if sites(it) and self.items[it][1] not in {h.item for h in hit}:
                        hit.append(
                            Grounding(
                                surface,
                                "entity",
                                self.items[it][1],
                                0.9,
                                "acronym",
                                sites(it),
                                self.idf[it],
                                pos,
                                i,
                            )
                        )
            if (
                pos == "PROPN"
            ):  # also parts of longer names ("Mississippi" in "Jackson Mississippi")
                have = {h.item for h in hit}
                for it in self.part.get(k_s, []):
                    if sites(it) and self.items[it][1] not in have:
                        hit.append(
                            Grounding(
                                surface,
                                "entity",
                                self.items[it][1],
                                0.6,
                                "name-part",
                                sites(it),
                                self.idf[it],
                                pos,
                                i,
                            )
                        )
            if hit:
                gs.extend(hit)
                used.add(i)
        # 3. semantic grounding against frames / concepts of this document: words with no exact
        #   match from SEM_THRESHOLD, words that have one only from SEM_EXTRA
        exact_items = {(g.kind, g.item) for g in gs}
        grounded_idx = {i for i in used}
        rest = [c for c in cands if not re.search(r"\d", c[0])]
        if rest:
            q = self.ix._embedder().encode(
                [c[1] for c in rest], normalize_embeddings=True, convert_to_numpy=True
            )
            sim = q @ self.emb.T
            for c, row in zip(rest, sim):
                thr = SEM_EXTRA if c[3] in grounded_idx else SEM_THRESHOLD
                for j in np.argsort(-row)[:5]:
                    it = self.vocab_idx[j]
                    if row[j] < thr:
                        break
                    if sites(it) and (self.items[it][0], self.items[it][1]) not in exact_items:
                        gs.append(
                            Grounding(
                                c[0],
                                self.items[it][0],
                                self.items[it][1],
                                float(row[j]),
                                "semantic",
                                sites(it),
                                self.idf[it],
                                c[2],
                                c[3],
                            )
                        )
                        used.add(c[3])
                        break
                if c[3] not in used and c[2] in ("NOUN", "PROPN"):
                    novel.append(c[0])
        # 4. text evidence: content words that occur in the sentence TEXT (the graph may have
        #   mangled them: "JWHO" parsed as the name "Japan WHO")
        for surface, lem, pos, i in cands:
            if re.search(r"\d", surface) or pos == "VERB":
                continue
            for key in {norm(surface), norm(lem)}:
                post = [(g, None) for g, _ in self.ix.post["word"].get(key, ()) if lo <= g < hi]
                if post:
                    idf = math.log(1 + len(self.ix.sents) / max(1, len(post)))
                    gs.append(Grounding(surface, "text", key, 1.0, "text", post, idf, pos, i))
                    break
        gs.extend(self.facts_for(pdoc, gs, lo, hi))
        old, new = old_new(pdoc)
        for g in gs:
            if g.kind != "fact" and g.ti in new:
                g.role = "new"
            elif g.kind != "fact" and g.ti in old:
                g.role = "old"
        return gs, novel

    # ---------------------------------------------------------------- facts: who did what to whom
    def facts_for(self, pdoc, gs, lo, hi):
        """Facts of the PROMPT (predicate + its participants, from the dependency parse) matched
        with the facts of the graphs (frame + ARG labels):
        'JWHO does not provide abortions' ~ provide(ARG0=JWHO, ARG1=abort...) in one sentence but
        not provide(ARG0=person, ARG1=...JWHO...) in another.
        Only produced when at least one participant matches (frame-only matches are already frame
        groundings).
        """
        out = []
        sem = {}
        for g in gs:
            if g.kind == "frame":
                sem.setdefault(g.ti, set()).add(norm(g.item))
        for v in pdoc:
            if v.pos_ not in ("VERB", "AUX") or self.imperative(v):
                continue
            frames = {norm(v.lemma_.lower())} | sem.get(v.i, set())
            args = []  # (labels, role hint)
            for c in v.children:
                role = {
                    "nsubj": "ARG0",
                    "nsubjpass": "ARG1",
                    "dobj": "ARG1",
                    "attr": "ARG1",
                    "dative": "ARG2",
                }.get(c.dep_)
                if c.dep_ == "agent":
                    c, role = next((x for x in c.children if x.dep_ == "pobj"), c), "ARG0"
                if role is None and c.dep_ == "prep":
                    po = next((x for x in c.children if x.dep_ == "pobj"), None)
                    c, role = (po, None) if po is not None else (c, None)
                    if po is None:
                        continue
                if c.pos_ in ("PRON", "ADV", "PART") or c.like_num:
                    continue
                labels = {
                    norm(t.lemma_.lower())
                    for t in c.subtree
                    if t.pos_ in ("NOUN", "PROPN")
                    and t.dep_
                    in ("compound", "nsubj", "dobj", "pobj", "attr", "nsubjpass", "conj", "appos")
                    or t is c
                    and t.pos_ in ("NOUN", "PROPN")
                }
                labels |= {
                    norm(re.sub(r"[^\w'-]", "", t.text)) for t in c.subtree if t.pos_ == "PROPN"
                }
                if labels:
                    args.append((labels, role))
            if not args:
                continue
            for f in frames:
                for fi in self.ix.facts_by_frame.get(f, ()):
                    ft = self.ix.facts[fi]
                    if not lo <= ft.g < hi:
                        continue
                    hit = bonus = 0.0
                    for labels, role in args:
                        found = [
                            r
                            for r, ls in ft.args.items()
                            if any(label_match(a, b) for a in labels for b in ls)
                        ]
                        if found:
                            hit += 1
                            bonus += 0.5 if role in found else 0.0
                    if hit:
                        score = (1.0 + hit + bonus) / (1.0 + 1.5 * len(args))
                        out.append(
                            Grounding(
                                f"{v.text}({', '.join(sorted(a)[0] for a, _ in args)})",
                                "fact",
                                ft.lemma,
                                min(1.0, score),
                                "fact",
                                [(ft.g, ft.var)],
                                1.0,
                                "VERB",
                                v.i,
                            )
                        )
        return out

    # ---------------------------------------------------------------- sentences from groundings
    def sentence_pos(self, g):
        """{normalised lemma: {coarse POS}} of the words of sentence g (spaCy), cached: tells
        whether 'measures' is a noun or a verb THERE."""
        if g not in self._pos:
            m = {}
            for t in nlp()(self.ix.sents[g].text):
                if t.pos_ in CONTENT_POS:
                    m.setdefault(norm(t.lemma_.lower()), set()).add(COARSE[t.pos_])
            self._pos[g] = m
        return self._pos[g]

    def compatible(self, g, sent):
        """False if the sentence has the item's lemma ONLY with another part of speech than the
        prompt word (noun 'measures' vs verb 'measures')."""
        if (
            g.kind in ("entity", "number", "text", "date", "fact")
            or g.pos not in COARSE
            or g.how != "exact"
            # only EXACT lemma matches are checked: semantic ones may cross parts of speech
            # (investigations ~ investigate)
        ):
            return True
        have = self.sentence_pos(sent).get(norm(g.item))
        return have is None or COARSE[g.pos] in have

    def score(self, gs, doc_id=None, detail=False):
        """{global sentence id: (score, reasons, nodes)}; with detail=True {sentence: {"score",
        "why", "nodes", "parts"}} where `parts` lists, for every grounding that reached the
        sentence, what it contributed (kind, item, prompt span, how it matched, similarity score,
        idf, old/new role, weight, contribution): the explanation of the score.
        """
        out = {}
        for g in gs:
            w = (
                KIND_WEIGHT[g.kind]
                * g.score
                * g.idf
                * (NEW_VALUE_FACTOR if g.role == "new" else 1.0)
            )
            for sent, var in g.sites:
                if not self.compatible(g, sent):
                    continue
                e = out.setdefault(sent, {"score": 0.0, "why": [], "nodes": [], "parts": []})
                r = f"{g.kind}:{g.item}" + ("" if g.how in ("exact", "text") else f"~{g.span}")
                if r not in e["why"]:
                    e["score"] += w
                    e["why"].append(r)
                    e["parts"].append(
                        {
                            "span": g.span,
                            "kind": g.kind,
                            "item": g.item,
                            "how": g.how,
                            "similarity": round(g.score, 2),
                            "idf": round(g.idf, 2),
                            "role": g.role,
                            "weight": KIND_WEIGHT[g.kind],
                            "contribution": round(w, 2),
                        }
                    )
                if var is not None and var not in e["nodes"]:
                    e["nodes"].append(var)
        if detail:
            return out
        return {k: (v["score"], v["why"], v["nodes"]) for k, v in out.items()}
