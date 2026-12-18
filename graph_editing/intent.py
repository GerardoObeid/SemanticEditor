"""What a prompt asks for, read from its own graph instead of from its wording.

The sentence parser turns the prompt into a UMR graph like any other sentence. That graph says, without a
list of verbs or phrasings:

  * whether it is a command (`:mode imperative`) or a statement of how things are;
  * the content it talks about, as subgraphs: "Replace 'I don't have GPUs' with 'I am using EURECOM GPUs'"
    has two (`:ARG1`, the old content, and `:ARG2`, the new one); "Remove the part that says ..." has one.

The old content is searched in the graphs of the document by meaning (same predicates, same names, same
polarity, same structure), the new content IS a graph, and the words come from the alignments: the words of
the old content from the document's alignment, the words of the new content from the prompt's. A statement
is compared with the document and the places where it says the opposite of a sentence are reported.

    read(prompt_text, prompt_graph)                    -> Intent
    plan(document, intent, tool)                       -> previews for a replacement or a removal
    conflicts(document, intent)                        -> where a statement and the document disagree

The prompt graph comes from the caller's parser (`insert.pipeline_parser()` here); this module does not
parse. Matching is by predicate (without its sense number), name, polarity and structure; it has no list of
verbs, so it works for any wording the parser reads.
"""

import re
from dataclasses import dataclass, field

import penman

from graph_editing.graph import alignment
from graph_editing.graph.doc_graph import Sentence, lemma
from graph_editing.graph.graph_ops import MODEL
from graph_editing.insert import next_unit, rename_variables

ARGUMENTS = (":ARG1", ":ARG2", ":ARG3")
MATCH_AT_LEAST = 0.6  # share of the nodes of the prompt's content that must be found in a sentence
QUOTES = "\"'`‘’“”"


@dataclass
class Intent:
    sentence: Sentence  # the prompt as a sentence: text, graph, alignment
    root: str
    imperative: bool
    arguments: list = field(default_factory=list)  # [(role, var)] of the root's content arguments

    @property
    def predicate(self):
        return lemma(self.sentence.nodes[self.root])


def read(prompt_text, prompt_graph):
    """The prompt as an Intent; raises ValueError when the graph does not parse."""
    sentence = Sentence.build(0, prompt_text, prompt_graph, "prompt")
    if sentence.pg is None:
        raise ValueError("the graph of the prompt does not parse")
    sentence.align = alignment.align(prompt_graph, prompt_text)
    root = sentence.pg.top
    arguments = sorted(
        [(role, var) for role, var in sentence.children.get(root, []) if role in ARGUMENTS],
        key=lambda pair: ARGUMENTS.index(pair[0]),
    )
    imperative = sentence.attrs.get(root, {}).get(":mode") == "imperative"
    return Intent(sentence, root, imperative, arguments)


def subtree(sentence, var):
    """(inner, outer): the nodes below `var`, and those among them that something outside the subtree also
    points to (a speaker, an entity mentioned before). The outer ones are references, not content.
    """
    inner, todo = set(), [var]
    while todo:
        node = todo.pop()
        if node not in inner:
            inner.add(node)
            todo += [child for _, child in sentence.children.get(node, [])]
    outer = {
        n for n in inner if n != var and any(p not in inner for p, _ in sentence.parents.get(n, []))
    }
    return inner, outer


class _Match:
    def __init__(self, index, root, mapping, anchors, score, count, prompt_root):
        self.index, self.root, self.mapping, self.anchors = index, root, mapping, anchors
        self.score, self.count, self.prompt_root = score, count, prompt_root


def _same(prompt, var, sentence, node):
    """Do two nodes say the same thing: the same name or predicate, and the same polarity? (A `name` node is
    never content by itself: it belongs to the entity it names.)"""
    if "name" in (prompt.nodes[var], sentence.nodes[node]):
        return False
    if prompt.names.get(var) or sentence.names.get(node):
        return (
            bool(prompt.names.get(var))
            and prompt.names.get(var, "").lower() == sentence.names.get(node, "").lower()
        )
    if lemma(prompt.nodes[var]) != lemma(sentence.nodes[node]):
        return False
    return prompt.attrs.get(var, {}).get(":polarity") == sentence.attrs.get(node, {}).get(
        ":polarity"
    )


def _below(sentence, node, depth=2):
    found, level = [], [node]
    for _ in range(depth):
        level = [child for n in level for _, child in sentence.children.get(n, [])]
        found += level
    return found


def _match_node(prompt, var, inner, outer, sentence, node, taken):
    """(matched content nodes, mapping, anchors): `var` against `node` and the nodes below it."""
    if not _same(prompt, var, sentence, node):
        return 0, {}, {}
    count, mapping, anchors = 1, {var: node}, {}
    for _, child in prompt.children.get(var, []):
        if child not in inner:
            continue
        best = (0, {}, {})
        for candidate in _below(sentence, node):
            if candidate in taken or candidate in mapping.values():
                continue
            if child in outer:  # a reference: it tells which node of the document it stands for
                if lemma(prompt.nodes[child]) == lemma(sentence.nodes[candidate]) and not best[2]:
                    best = (0, {}, {child: candidate})
                continue
            found = _match_node(
                prompt, child, inner, outer, sentence, candidate, taken | set(mapping.values())
            )
            if found[0] > best[0]:
                best = found
        count += best[0]
        mapping.update(best[1])
        anchors.update(best[2])
    return count, mapping, anchors


def find(document, intent, var):
    """The best place in the document for the content of `var` (a subgraph of the prompt), or None. Any
    node below `var` may be the root of the content that is found: "the part that says I have GPUs" is
    a wrapper (`part`, `say-01`) around content the document does not describe in those words, and the
    wrapper simply does not match. The largest match wins."""
    prompt = intent.sentence
    whole, whole_outer = subtree(prompt, var)
    best = None
    for root in sorted(v for v in whole - whole_outer if prompt.nodes[v] != "name"):
        inner, outer = subtree(prompt, root)
        size = len([v for v in inner - outer if prompt.nodes[v] != "name"])
        for sentence in document.sentences:
            for node in sentence.nodes:
                count, mapping, anchors = _match_node(
                    prompt, root, inner, outer, sentence, node, set()
                )
                if (
                    count
                    and count / size >= MATCH_AT_LEAST
                    and (best is None or (count, count / size) > (best.count, best.score))
                ):
                    best = _Match(sentence.idx, node, mapping, anchors, count / size, count, root)
    return best


def argument_graph(intent, var, anchors, unit):
    """The content of `var` as a PENMAN graph for the document: references become the document nodes they
    stand for (`anchors`), the other nodes get variables that are new in the document."""
    prompt = intent.sentence
    inner, outer = subtree(prompt, var)
    keep = inner - {n for n in outer if n in anchors}
    triples = [
        (s, r, anchors.get(t, t) if t in outer else t)
        for s, r, t in prompt.pg.triples
        if s in keep and (r != ":instance" or s in keep)
    ]
    triples = [(s, r, t) for s, r, t in triples if s in keep]
    graph = penman.encode(penman.Graph(triples, top=var), model=MODEL)
    return rename_variables(graph, unit)


# ---------------------------------------------------------------- the words
def prompt_words(intent, var):
    """The words of the prompt that express the content of `var` (its phrase), quotes removed."""
    prompt = intent.sentence
    inner, outer = subtree(prompt, var)
    span = constituent(prompt, inner - outer, lemma(prompt.nodes[var]))
    if span is None:
        return None
    words = " ".join(prompt.text.split()[span[0] - 1 : span[1]])
    return re.sub(rf"[{re.escape(QUOTES)}.!?,;:\s]+$", "", words.strip(QUOTES + " "))


def constituent(sentence, nodes, predicate=None, with_conjunction=False):
    """(first, last) 1-based over text.split(): the words of the phrase that the aligned words of `nodes`
    head. The syntactic subtree of the head word (spaCy) gives the whole phrase, with its subject, its
    auxiliaries and its negation, which the alignment does not cover. When `predicate` (a lemma) is given
    and the phrase is the one of a predicate whose own word is not aligned, the head is the nearest
    ancestor with that lemma ("have" for `have-91`). With `with_conjunction`, a coordinated phrase takes
    the "and" (or comma) that joins it to the one before, so that deleting it leaves no dangling "and".
    """
    from graph_editing.routing.ground import nlp

    words = sentence.text.split()
    starts, position = [], 0
    for word in words:
        start = sentence.text.index(word, position)
        starts.append((start, start + len(word)))
        position = start + len(word)
    spans = [sentence.align[n] for n in nodes if sentence.align.get(n, (0, 0))[0]]
    if not spans:
        return None
    first, last = min(a for a, _ in spans), max(b for _, b in spans)
    doc = nlp()(sentence.text)
    inside = [t for t in doc if starts[first - 1][0] <= t.idx < starts[last - 1][1]]
    if not inside:
        return None
    head = min(inside, key=lambda t: sum(1 for _ in t.ancestors))
    if predicate:
        head = next(
            (t for t in [head, *head.ancestors] if t.lemma_.lower() == predicate.lower()), head
        )
    left, right = head.left_edge.idx, head.right_edge.idx + len(head.right_edge)
    if with_conjunction and head.left_edge.i:
        joiner = doc[
            head.left_edge.i - 1
        ]  # the "and" right before the phrase, and a comma before it
        if joiner.dep_ == "cc" or joiner.lower_ in ("and", "or", "but"):
            left = joiner.idx
            if joiner.i and doc[joiner.i - 1].text == ",":
                left = doc[joiner.i - 1].idx
    covered = [i for i, (a, b) in enumerate(starts, 1) if a < right and b > left]
    return (min(covered), max(covered)) if covered else None


def swap_words(text, span, new):
    """The text with the words `span` (1-based, inclusive) replaced by `new`; the punctuation that stands at
    the end of the old words (a final stop, a comma) stays."""
    words = text.split()
    first, last = span
    tail = re.search(r"[.,;:!?)\]]+$", words[last - 1])
    lead = re.match(r"^[(\[]+", words[first - 1])
    replacement = ((lead.group() if lead else "") + new + (tail.group() if tail else "")).split(" ")
    return " ".join(words[: first - 1] + replacement + words[last:])


# ---------------------------------------------------------------- the plan
def plan(document, intent, tool):
    """[{index, node, op, old_span, old, new}]: the replacement or the removal the prompt describes, or [].
    `tool` is what the router chose; a prompt with two content arguments is a replacement whatever its verb.
    """
    if not intent.imperative or not intent.arguments:
        return []
    replacing = len(intent.arguments) >= 2 or tool == "replace_subgraph"
    removing = tool == "remove_subgraph" and not replacing
    if not (replacing or removing):
        return []
    old = find(document, intent, intent.arguments[0][1])
    if old is None:
        return []
    sentence = document.sentences[old.index]
    if not sentence.align:  # the caller sent no alignment: the rule-based aligner gives it
        sentence.align = alignment.align(sentence.graph, sentence.text)
    nodes = set(old.mapping.values())
    span = constituent(sentence, nodes, lemma(sentence.nodes[old.root]), with_conjunction=removing)
    item = {
        "index": old.index,
        "node": old.root,
        "score": round(old.score, 2),
        "nodes": sorted(nodes),
    }
    item["old_span"] = list(span) if span else None
    item["old"] = " ".join(sentence.text.split()[span[0] - 1 : span[1]]) if span else None
    if removing:
        item.update(op={"tool": "remove_subgraph", "node": old.root}, new="")
        return [item]
    new_var = intent.arguments[1][1]
    graph = argument_graph(intent, new_var, old.anchors, next_unit(document))
    item.update(
        op={"tool": "replace_subgraph", "node": old.root, "args": {"subgraph": graph}},
        new=prompt_words(intent, new_var),
    )
    return [item]


def conflicts(document, intent):
    """Where a statement and the document say opposite things about the same entity: the claim and a
    sentence use the same entity (or name) under predicates of which only one is negated. Each item is
    {index, node (the predicate of the document), entity, document_says, claim_says}; no edit is chosen.
    """
    prompt = intent.sentence
    found = []
    for var, concept in prompt.nodes.items():
        if var == intent.root:
            continue
        for sentence in document.sentences:
            for node in sentence.nodes:
                if not _same_entity(prompt, var, sentence, node):
                    continue
                claim_predicates = [
                    p
                    for p, _ in prompt.parents.get(var, [])
                    if ":aspect" in prompt.attrs.get(p, {})
                ]
                for parent, _ in sentence.parents.get(node, []):
                    negated = sentence.attrs.get(parent, {}).get(":polarity") == "-"
                    asserted = any(
                        prompt.attrs.get(p, {}).get(":polarity") != "-" for p in claim_predicates
                    )
                    if negated and asserted:
                        found.append(
                            {
                                "index": sentence.idx,
                                "node": parent,
                                "entity": lemma(concept),
                                "document_says": f"not {lemma(sentence.nodes[parent])} {lemma(sentence.nodes[node])}",
                                "claim_says": f"{', '.join(lemma(prompt.nodes[p]) for p in claim_predicates)} {lemma(concept)}",
                            }
                        )
    return found


def _same_entity(prompt, var, sentence, node):
    if prompt.names.get(var) or sentence.names.get(node):
        return (
            bool(prompt.names.get(var))
            and prompt.names.get(var, "").lower() == sentence.names.get(node, "").lower()
        )
    return (
        lemma(prompt.nodes[var]) == lemma(sentence.nodes[node])
        and prompt.nodes[var] not in ("person", "thing", "name")
        and re.match(r"[a-z]", prompt.nodes[var]) is not None
    )
