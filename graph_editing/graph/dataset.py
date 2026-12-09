"""Our own documents as DocGraphs: the final sentence graphs, the document-level links and the word
alignments of each sentence.

  sentences  dataset/data/v1/clean_docs.jsonl   (doc_id, sent_id, text, graph)
  links      dataset/data/doclevel/<doc>.json   (temporal, modal, coreference, same event)
  alignments computed by the rule-based aligner (pipeline/aligner.py) on the final graph

The links are silver: model annotations that no person has reviewed. A coreference chain becomes one
link from every mention to the previous one, the same convention as the document-level files.
"""

import json
from functools import lru_cache

from graph_editing.graph import alignment
from graph_editing.graph.doc_graph import ROOT, DocGraph, Link, Sentence

DATA = ROOT / "dataset" / "data"
SENTENCES = DATA / "v1" / "clean_docs.jsonl"
DOCLEVEL = DATA / "doclevel"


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


def document_ids():
    return sorted(_rows_by_document())


def links_from_annotation(annotation, var2sent):
    """(links, dropped): Link objects from a document-level annotation (the `annotation` of a
    dataset/data/doclevel file, or the analysis the platform stores: same keys). A link that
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
    nodes = set(var2sent) | {"root", "author"}
    kept = [x for x in links if x.src in nodes and x.tgt in nodes]
    return kept, [x for x in links if x not in kept]


def load_document(doc_id, align=True):
    """One document: its sentences (with alignments unless align=False) and its links."""
    rows = _rows_by_document().get(doc_id)
    if rows is None:
        raise KeyError(f"unknown document {doc_id!r}; available: {', '.join(document_ids())}")
    sentences = [
        Sentence.build(i, row["text"], row["graph"], row["sent_id"]) for i, row in enumerate(rows)
    ]
    if align:
        for sentence in sentences:
            sentence.align = alignment.align(sentence.graph, sentence.text)
    document = DocGraph(doc_id, sentences)
    path = DOCLEVEL / f"{doc_id}.json"
    if path.exists():
        annotation = json.loads(path.read_text())["annotation"]
        document.links, document.dropped_links = links_from_annotation(
            annotation, document.var2sent()
        )
    return document


def load_documents(doc_ids=None, align=True):
    """{doc_id: DocGraph} for the given documents (default: all of them)."""
    return {doc_id: load_document(doc_id, align) for doc_id in doc_ids or document_ids()}
