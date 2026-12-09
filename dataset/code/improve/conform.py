"""Deterministic conformance rules (no model). conform(graph, text, sent_no) -> (graph, actions,
issues).

Rules, in this order (guidelines/OUR_GUIDELINES.md):
  canonical   canonicalize.canonicalise: spellings, variable names, order (:modal-strength is KEPT
  since 2026-11-29: it is part of the sentence graph)
  say_unwrap  a root say-01 is KEPT when the sentence has an overt speech cue (said, told, according
  to, ...);
              otherwise it is an invented wrapper (DEP-28): the graph becomes the subtree of its
              :ARG1.
              Not done (action say_unwrap_failed) when there is no :ARG1 or the content uses a
              variable defined outside it.
  placeholder a person/thing node with no children that is the target of one edge is deleted
  (C-rule: bare placeholder).
  abstract_aspect  every abstract predicate (-91/-92, not a coordinator) gets :aspect state when it
  has none (A3, A5 step 3)
  nonevent_cleanup  :aspect/:modal-strength dropped on
  coordinators/person/thing/name/-entity/-quantity; one-word concepts with capitals lowercased
  frame_00    an event concept lemma-NN that is not in the PropBank inventory becomes lemma-00
  (C11/C13, DEP-29); -91/-92 abstract
              predicates are left alone. The sense number is lost; that is the price of a consistent
              structure.
issues = checker issues that are left, WITHOUT the aspect ones (aspect is decided afterwards, by a closed question to a model).
Everything else the checker reports (role not in frame, forbidden concept, concept form...) is left
for the repair step.
"""

import re, sys
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gate"))
import standardize as S
from check import check, FRAMES, ABSTRACT, COORD

CUE = re.compile(
    r"\b(said|says|say|saying|told|tells|tell|telling|asked|asks|ask|asking|replied|replies|reply|stated|states|announced|announces|added|adds|claimed|claims|"
    r"declared|declares|explained|explains|noted|notes|reported|reports|warned|warns|suggested|suggests|argued|argues|insisted|insists|denied|denies|"
    r"shouted|whispered|cried|exclaimed|answered|mentioned|wrote|writes|according to|called|announce|state|claim|declare|explain|note|report|warn|suggest|argue)\b",
    re.I,
)


def _inst(g):
    return {s: t for s, r, t in g.triples if r == ":instance"}


def _reach(triples, root, inst):
    seen = {root}
    todo = [root]
    while todo:
        v = todo.pop()
        for s, r, t in triples:
            if s == v and r != ":instance" and isinstance(t, str) and t in inst and t not in seen:
                seen.add(t)
                todo.append(t)
    return seen


def say_unwrap(g, text):
    inst = _inst(g)
    if inst.get(g.top) != "say-01" or CUE.search(text):
        return g, None
    arg1 = [t for s, r, t in g.triples if s == g.top and r == ":ARG1" and t in inst]
    if not arg1:
        return g, "say_unwrap_failed:no_arg1"
    keep = _reach(g.triples, arg1[0], inst)
    tr = [x for x in g.triples if x[0] in keep]
    used = {t for s, r, t in tr if r != ":instance" and isinstance(t, str) and t in inst}
    if used - keep:
        return g, "say_unwrap_failed:content_uses_outside_variable"
    return penman.Graph(tr, top=arg1[0]), "say_unwrap"


def drop_placeholders(g):
    inst = _inst(g)
    tr = list(g.triples)
    n = 0
    for v, c in inst.items():
        if c not in ("person", "thing") or v == g.top:
            continue
        if any(s == v and r != ":instance" for s, r, t in tr):
            continue
        inc = [x for x in tr if x[2] == v and x[1] != ":instance"]
        if len(inc) == 1:
            tr = [x for x in tr if x != inc[0] and not (x[0] == v and x[1] == ":instance")]
            n += 1
    return penman.Graph(tr, top=g.top), n


def frames_to_00(g):
    inst = _inst(g)
    ren = {}
    for v, c in inst.items():
        if not isinstance(c, str) or not re.search(r"-\d\d$", c):
            continue
        if (
            c in FRAMES
            or c.endswith(("-00", "-91", "-92"))
            or c in ABSTRACT
            or c in COORD
            or c.endswith(("-entity", "-quantity"))
        ):
            continue
        ren[v] = c[:-3] + "-00"
    return penman.Graph(
        [(s, r, ren[s]) if (r == ":instance" and s in ren) else (s, r, t) for s, r, t in g.triples],
        top=g.top,
    ), len(ren)


def abstract_aspect(g):
    """A3 + A5 step 3: an abstract predicate (-91/-92, not a coordinator) is an event and a state.
    Adds :aspect state where it is missing."""
    from check import is_event

    inst = _inst(g)
    has = {s for s, r, t in g.triples if r == ":aspect"}
    add = [
        (v, ":aspect", "state")
        for v, c in inst.items()
        if isinstance(c, str) and c.endswith(("-91", "-92")) and is_event(c) and v not in has
    ]
    return penman.Graph(list(g.triples) + add, top=g.top), len(add)


def nonevent_cleanup(g):
    """Two closed-class repairs the judge should not pay for (2026-11-29). (1) :aspect and
    :modal-strength on a node that cannot be an event (coordinators, person, thing, name, -entity,
    -quantity):
    both are dropped (events are the nodes with :aspect; modal strength lives only there). (2) a
    one-word concept with capitals (Pope, CEO, Nordic) is lowercased (concept_form).
    """
    from check import is_event

    inst = _inst(g)
    bad = {v for v, c in inst.items() if isinstance(c, str) and not is_event(c)}
    tr = [x for x in g.triples if not (x[0] in bad and x[1] in (":aspect", ":modal-strength"))]
    n = len(g.triples) - len(tr)
    ren = {
        v: c.lower()
        for v, c in inst.items()
        if isinstance(c, str) and re.fullmatch(r"[A-Za-z][A-Za-z-]*", c) and c != c.lower()
    }
    tr = [(s_, r, ren[s_]) if (r == ":instance" and s_ in ren) else (s_, r, t) for s_, r, t in tr]
    return penman.Graph(tr, top=g.top), n, len(ren)


def add_abstract_aspect(graph_str, sent_no=1):
    """string -> (string, number of nodes changed); used by build_ours_gold format."""
    pg, n = abstract_aspect(penman.decode(graph_str))
    return (S.C.canonicalise(penman.encode(pg), sent_no)[0] if n else graph_str), n


_NLP = [None]


def _nlp():
    if _NLP[0] is None:
        import spacy

        _NLP[0] = spacy.load("en_core_web_sm", disable=["ner"])
    return _NLP[0]


def consistency(graph_str, text, sent_no=1):
    """Deterministic convention rules that need the text (spaCy POS). -> (graph string, [change
    descriptions]).
    number_singular  :refer-number singular is written ONLY on pronoun-derived nodes (those with
    :refer-person); elsewhere it is dropped (A10: singular MAY be omitted).
                     Not done when the node would be left childless (a bare person/thing).
    number_plural    a common-noun node whose lemma occurs in the sentence ONLY as a plural noun
    (NNS/NNPS) and has no :refer-number gets :refer-number plural (A10 MUST).
                     Skipped for units of a quantity, names, quantities, events and when the lemma
                     also occurs as a singular noun (ambiguous).
    nominal_process  an event node (sense id, not abstract) whose lemma occurs in the sentence ONLY
    as a noun and whose aspect is dynamic (performance, activity, endeavor, habitual) gets :aspect
    process (A5 step 1);
                     a noun that was judged a state keeps state (DEP-06: nouns of states are not
                     events, and the rule cannot tell them apart by POS).
    """
    from check import is_event

    g = penman.decode(graph_str)
    tr = list(g.triples)
    inst = _inst(g)
    ch = []
    doc = _nlp()(text)
    nouns_pl = {t.lemma_.lower() for t in doc if t.tag_ in ("NNS", "NNPS")}
    nouns_sg = {t.lemma_.lower() for t in doc if t.tag_ in ("NN", "NNP")}
    other = {t.lemma_.lower() for t in doc if t.pos_ in ("VERB", "AUX", "ADJ", "ADV")}
    person = {s for s, r, t in tr if r == ":refer-person"}
    kids = lambda v: [x for x in tr if x[0] == v and x[1] != ":instance"]
    for s, r, t in list(tr):
        if r == ":refer-number" and t == "singular" and s not in person:
            if len([x for x in kids(s) if x[1] != ":refer-number"]) == 0 and inst.get(s) in (
                "person",
                "thing",
            ):
                continue  # would become a bare placeholder
            tr.remove((s, r, t))
            ch.append(f"number_singular: dropped on {inst.get(s)}")
    has_num = {s for s, r, t in tr if r == ":refer-number"}
    units = {t for s, r, t in tr if r == ":unit"}
    for v, c in inst.items():
        if not isinstance(c, str):
            continue
        if (
            v in has_num
            or v in units
            or re.search(r"-\d\d$", c)
            or c in ("and", "or", "name", "person", "thing")
            or c.endswith(("-entity", "-quantity"))
        ):
            continue
        if any(x[1] == ":name" for x in kids(v)):
            continue
        if c in nouns_pl and c not in nouns_sg:
            tr.append((v, ":refer-number", "plural"))
            ch.append(f"number_plural: {c}")
    has_asp = {s: t for s, r, t in tr if r == ":aspect"}
    for v, c in inst.items():
        m = re.match(r"(.+)-(\d\d)$", c) if isinstance(c, str) else None
        if not m or not is_event(c) or c.endswith(("-91", "-92")):
            continue
        lem = m.group(1).replace("-", " ")
        if (
            lem in (nouns_sg | nouns_pl)
            and lem not in other
            and has_asp.get(v) not in ("process", "state", None)
        ):  # dynamic aspect on a noun -> process; a noun judged state stays state
            tr = [x for x in tr if not (x[0] == v and x[1] == ":aspect")] + [
                (v, ":aspect", "process")
            ]
            ch.append(f"nominal_process: {c} {has_asp.get(v)} -> process")
    if not ch:
        return graph_str, []
    return S.C.canonicalise(penman.encode(penman.Graph(tr, top=g.top)), sent_no)[0], ch


def conform(graph, text, sent_no=1):
    acts = []
    try:
        g = S.C.canonicalise(graph, sent_no)[0]
    except Exception as e:
        return graph, [f"canonical_failed:{type(e).__name__}"], ["decode_error"]
    try:
        pg = penman.decode(g)
        pg, a = say_unwrap(pg, text)
        if a:
            acts.append(a)
        tot = 0
        for _ in range(
            5
        ):  # removing a placeholder can leave its parent childless: repeat to a fixpoint
            pg, n = drop_placeholders(pg)
            tot += n
            if not n:
                break
        if tot:
            acts.append(f"placeholder_x{tot}")
        pg, n = frames_to_00(pg)
        if n:
            acts.append(f"frame_00_x{n}")
        pg, n = abstract_aspect(pg)
        if n:
            acts.append(f"abstract_aspect_x{n}")
        pg, n, m = nonevent_cleanup(pg)
        if n:
            acts.append(f"nonevent_attrs_x{n}")
        if m:
            acts.append(f"lowercase_x{m}")
        g = S.C.canonicalise(penman.encode(pg), sent_no)[0]
        g, ch = consistency(g, text, sent_no)
        if ch:
            acts.append(f"consistency_x{len(ch)}")
    except Exception as e:
        acts.append(f"rule_error:{type(e).__name__}")
    return g, acts, [i for i in check(g) if not i.startswith("aspect_")]


if __name__ == "__main__":  # a quick statistic over data/parse_v2 (no write)
    import json, collections

    DG = HERE.parents[1]
    last = {}
    for l in open(DG / "data/parse_v2/ledger.jsonl"):
        r = json.loads(l)
        last[r["sent_id"]] = r
    ex = {json.loads(l)["sent_id"] for l in open(DG / "data/parse_v2/excluded.jsonl")}
    n = ok = 0
    acts = collections.Counter()
    left = collections.Counter()
    for s, r in last.items():
        if s in ex or not r.get("graph"):
            continue
        g, a, iss = conform(r["graph"], r["text"], S.C.sent_no(s))
        n += 1
        ok += not iss
        acts.update(x.split("_x")[0] for x in a)
        left.update({i.split(":")[0] for i in iss})
    print(f"{n} sentences, structure-clean (no aspect) after the rules: {ok} ({ok / n:.0%})")
    print("actions:", dict(acts))
    print("left:", left.most_common(8))
