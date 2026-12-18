"""Checking an edit by reading the new text back: parse it and look for what the edit should have made.

The edited graph says what the new sentence must mean; the sentence parser says what it means. A negated
event is seen again when the parse has a node of the same predicate with `:polarity -`. This checks one
fact at a time (a whole-graph Smatch moves by about 0.02 for one attribute, less than the parser's own
error, so it cannot tell).

`negation_recovered(text, concept, parse)` needs a function text -> graph (`insert.pipeline_parser()`).
"""

import re

import penman

from graph_editing.graph.graph_ops import MODEL


def predicate(concept):
    """`decide-01` -> `decide`."""
    return re.sub(r"-\d+$", "", concept)


def negated_predicates(graph):
    """The predicates (without sense number) that carry `:polarity -` in the graph."""
    parsed = penman.decode(graph, model=MODEL)
    concepts = {s: t for s, r, t in parsed.triples if r == ":instance"}
    return {
        predicate(concepts[s])
        for s, r, t in parsed.triples
        if r == ":polarity" and t == "-" and s in concepts
    }


def negation_recovered(text, concept, parse):
    """True when the parse of `text` has the predicate of `concept` negated; None when the sentence
    could not be parsed."""
    graph = parse(text)
    if not graph:
        return None
    return predicate(concept) in negated_predicates(graph)


def negation_in_text(text, concept):
    """A fast check (spaCy, milliseconds) that the sentence negates the predicate: a word of that
    predicate has a negation attached to it or to its auxiliary. It reads the surface, so it is
    approximate; `negation_recovered` (the parser) is the slower and stricter check."""
    from graph_editing.routing.ground import nlp

    lemma = predicate(concept)
    for token in nlp()(text):
        if token.lemma_.lower() != lemma.lower() or token.pos_ not in ("VERB", "AUX"):
            continue
        if any(c.dep_ == "neg" for c in token.children) or any(
            c.dep_ == "neg"
            for head in token.children
            if head.dep_ in ("aux", "auxpass")
            for c in head.children
        ):
            return True
        if token.i and token.doc[token.i - 1].lower_ in ("not", "never", "n't"):
            return True
    return False
