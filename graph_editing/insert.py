"""Adding a sentence: the user writes a simple sentence, the sentence parser gives its graph.

Writing words for a new graph is the hard direction; reading a sentence into a graph is what the
parser already does. So a new sentence is a text first:

    text  ->  parse (the project's sentence parser)  ->  graph with variables that are new in the document
          ->  alignment (the rule-based aligner)      ->  inserted after sentence `after`
          ->  the links it brings: modal strength from the graph, coreference by name, and, when a link
              model is given, the temporal and pronoun links

Nothing here changes the document it is given: `insert_sentence` returns a new DocGraph.

`parse` is any function text -> PENMAN graph (or None); `pipeline_parser()` makes one from the loaded
pipeline. `link_model(document, index)` may return more Link objects for the new sentence (the
document-level model); without it, temporal links and pronouns are left unlinked.
"""

import re
import string

import penman
from penman.layout import Push

from graph_editing.graph import alignment
from graph_editing.graph.doc_graph import DocGraph, Link, Sentence
from graph_editing.graph.graph_ops import MODEL
from graph_editing.graph.span_edit import normalise


def pipeline_parser():
    """text -> graph with the loaded sentence parser (Qwen3-1.7B + LoRA); loads the model on first use."""
    from pipeline import Pipeline

    stage = Pipeline(doclevel=False).sentence_parser

    def parse(text):
        result = stage.parse([text])[0]
        return result["graph"] if result["valid"] else None

    return parse


def next_unit(document):
    """The number the variables of a new sentence start with (s<n><letter>): one above every used one."""
    numbers = [int(m.group(1)) for v in document.var2sent() if (m := re.match(r"s(\d+)", v))]
    return max(numbers, default=0) + 1


def rename_variables(graph, unit):
    """The graph with its variables renamed to s<unit>a, s<unit>b, ... (unique in the document)."""
    parsed = penman.decode(graph, model=MODEL)  # the model that keeps :ARG1-of as written
    letters = list(string.ascii_lowercase) + [
        a + b for a in string.ascii_lowercase for b in string.ascii_lowercase
    ]
    names = {}
    for source in (s for s, r, t in parsed.triples if r == ":instance"):
        names[source] = f"s{unit}{letters[len(names)]}"

    def renamed(triple):
        source, role, target = triple
        return names.get(source, source), role, names.get(target, target)

    # the layout marks (which node is written inside which) move with their triples, so a node that is
    # mentioned twice keeps the role it was written with
    def mark(item):
        return Push(names.get(item.variable, item.variable)) if isinstance(item, Push) else item

    epidata = {renamed(t): [mark(m) for m in marks] for t, marks in parsed.epidata.items()}
    graph = penman.Graph(
        [renamed(t) for t in parsed.triples], top=names[parsed.top], epidata=epidata
    )
    return penman.encode(graph, model=MODEL)


def propose_links(document, index):
    """Links of sentence `index` that its graph and the earlier sentences settle: the modal strength of
    each event (from `:modal-strength`) and a same-entity link for each name an earlier sentence has.
    """
    sentence = document.sentences[index]
    links = []
    for var, attributes in sentence.attrs.items():
        if ":aspect" in attributes and ":modal-strength" in attributes:
            links.append(Link("modal", "author", attributes[":modal-strength"], var, -1, index))
    earlier = {}
    for other in document.sentences[:index]:
        for var, name in other.names.items():
            earlier[normalise(name)] = var  # the latest mention wins
    for var, name in sentence.names.items():
        if normalise(name) in earlier:
            links.append(Link("coref", var, "same-entity", earlier[normalise(name)], index, -1))
    return links


def insert_sentence(document, after, text, parse, link_model=None, sid=None):
    """(new document, report). `after` is the index of the sentence the new one follows (-1: at the
    start). report = {ok, why, index, sid, links}."""
    graph = parse(text)
    if not graph:
        return document, {"ok": False, "why": "the parser gave no valid graph for the sentence"}
    try:
        graph = rename_variables(graph, next_unit(document))
    except Exception as error:
        return document, {"ok": False, "why": f"the graph could not be read: {error}"}
    position = after + 1
    sid = sid or f"{document.doc_id}-new{len(document.sentences) + 1}"
    new = Sentence.build(position, text, graph, sid)
    if new.pg is None:
        return document, {"ok": False, "why": "the graph does not parse"}
    new.align = alignment.align(graph, text)
    sentences = list(document.sentences[:position]) + [new] + list(document.sentences[position:])
    for index, sentence in enumerate(sentences):
        sentence.idx = index
    inserted = DocGraph(document.doc_id, sentences, list(document.links))
    where = inserted.var2sent()
    for link in inserted.links:  # the sentences after the new one moved by one position
        link.src_sent, link.tgt_sent = where.get(link.src, -1), where.get(link.tgt, -1)
    added = propose_links(inserted, position) + (
        link_model(inserted, position) if link_model else []
    )
    for link in added:
        link.src_sent, link.tgt_sent = where.get(link.src, -1), where.get(link.tgt, -1)
    inserted.links.extend(added)
    return inserted, {"ok": True, "why": "", "index": position, "sid": sid, "links": len(added)}
