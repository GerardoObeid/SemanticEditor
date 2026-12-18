"""Our own documents as DocGraphs: the final sentence graphs, the document-level links and the word
alignments of each sentence.

  sentences  dataset/data/v2/sentences.jsonl   (doc_id, sent_id, text, graph, source_id)
  links      dataset/data/v2/documents.jsonl   (per document: temporal, modal, coreference, same event)
  alignments computed by the rule-based aligner (pipeline/aligner.py) on the final graph

The links are silver: model annotations that no person has reviewed. A coreference chain becomes one
link from every mention to the previous one, the same convention as the document-level files.
`source_id` is the id the sentence had before v2 (the held-out prompts of cli/eval_tools.py refer to it).
"""

import json
from functools import lru_cache

from graph_editing.graph import alignment
from graph_editing.graph.doc_graph import ROOT, DocGraph, Link, Sentence

DATA = ROOT / "dataset" / "data" / "v2"
SENTENCES = DATA / "sentences.jsonl"
DOCUMENTS = DATA / "documents.jsonl"
CONCEIVERS = {"root", "author", "null-conceiver"}  # document-level nodes that belong to no sentence


@lru_cache(maxsize=1)
def _rows_by_document():
    documents = {}
    with open(SENTENCES) as f:
        for line in f:
            row = json.loads(line)
            documents.setdefault(row["doc_id"], []).append(row)
    for rows in documents.values():
        rows.sort(key=lambda row: int(row["sent_id"].split("-s")[1]))
    return documents


@lru_cache(maxsize=1)
def _annotations():
    """{doc_id: the document-level annotation of documents.jsonl}"""
    with open(DOCUMENTS) as f:
        return {row["doc_id"]: row["doclevel"] for row in map(json.loads, f)}


def annotation(doc_id):
    """The document-level annotation of a document ({temporal, modal, coref, same_event, ...})."""
    return _annotations()[doc_id]


def document_ids():
    return sorted(_rows_by_document())


def links_from_annotation(annotation, var2sent):
    """(links, dropped): Link objects from a document-level annotation (the `annotation` of a
    dataset/data/v2/documents.jsonl, or the analysis the platform stores: same keys). A link that
    names a node the final graphs no longer have (the graph was edited after the annotation) is
    dropped and returned in `dropped`."""

    def link(kind, source, relation, target):
        return Link(
            kind, source, relation, target, var2sent.get(source, -1), var2sent.get(target, -1)
        )

    links = [
        link("temporal", x["event"], x["rel"], x["other"]) for x in annotation.get("temporal", [])
    ]
    links += [
        link("modal", x["source"], x["strength"], x["event"]) for x in annotation.get("modal", [])
    ]
    same_event = annotation.get(
        "same_event", annotation.get("sameEvent", [])
    )  # the API spells it sameEvent
    for chains, relation in (
        (annotation.get("coref", []), "same-entity"),
        (same_event, "same-event"),
    ):
        for chain in chains:
            ordered = sorted(chain, key=lambda var: (var2sent.get(var, -1), var))
            links += [
                link("coref", newer, relation, earlier)
                for earlier, newer in zip(ordered, ordered[1:])
            ]
    nodes = set(var2sent) | CONCEIVERS
    kept = [x for x in links if x.src in nodes and x.tgt in nodes]
    return kept, [x for x in links if x not in kept]


def load_document(doc_id, align=True):
    """One document: its sentences (with alignments unless align=False) and its links."""
    rows = _rows_by_document().get(doc_id)
    if rows is None:
        raise KeyError(f"unknown document {doc_id!r}; available: {', '.join(document_ids())}")
    sentences = []
    for i, row in enumerate(rows):
        sentence = Sentence.build(i, row["text"], row["graph"], row["sent_id"])
        sentence.source_id = row.get("source_id", "")
        sentences.append(sentence)
    if align:
        for sentence in sentences:
            sentence.align = alignment.align(sentence.graph, sentence.text)
    document = DocGraph(doc_id, sentences)
    if doc_id in _annotations():
        document.links, document.dropped_links = links_from_annotation(
            annotation(doc_id), document.var2sent()
        )
    return document


def load_documents(doc_ids=None, align=True):
    """{doc_id: DocGraph} for the given documents (default: all of them)."""
    return {doc_id: load_document(doc_id, align) for doc_id in doc_ids or document_ids()}
