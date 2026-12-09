"""End-to-end test on ONE complete document: sentence graphs + word alignments + document-level
links (`fixtures/d0185.txt`, 14 sentences).

    venv/bin/python -m pytest graph_editing/tests/test_example_doc.py

The fixture is the output of `dataset/code/doclevel/export_umr.py d0185`. It is SILVER: the sentence
graphs pass the structure gate but
were not reviewed by a person, and the document-level links are model annotations (Gemini, partly
repaired). The test checks the editing code,
not the quality of those annotations. It needs no embedding model: tools are chosen by hand and
retrieval is lexical.

The edit under test: "turn the caterpillar into a butterfly" on sentence 1. It must (a) change only
that sentence, (b) keep every document link
valid, (c) reach, through the coreference link, the sentence that mentions the same caterpillar as
"he", and (d) change the text only at the
aligned word.
"""

from pathlib import Path

from graph_editing.graph import dataset, graph_ops
from graph_editing.graph.doc_graph import DocGraph, Sentence
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.router import route_targets
from graph_editing.graph.span_edit import edit_sentence, replace_span, span_holds

FIXTURE = Path(__file__).parent / "fixtures" / "d0185.txt"
SPECIAL = {"root", "author"}  # document-level nodes that belong to no sentence


def load():
    return DocGraph.from_umr_txt(FIXTURE)


def test_loads_graphs_alignments_and_links():
    doc = load()
    assert doc.doc_id == "d0185" and len(doc.sentences) == 14
    assert all(s.pg is not None for s in doc.sentences), "every sentence graph must parse"
    for s in doc.sentences:
        assert set(s.align) == set(s.nodes), f"{s.sid}: every node has an alignment line"
        n = len(s.text.split())
        assert all(
            a == b == 0 or 1 <= a <= b <= n for a, b in s.align.values()
        ), f"{s.sid}: spans stay inside the sentence"
    assert {l.kind for l in doc.links} == {"temporal", "modal", "coref"}
    assert doc.has_links and doc.cross_links()


def test_every_link_ends_in_a_node_of_the_document():
    doc = load()
    nodes = doc.var2sent()
    dangling = [l for l in doc.links for v in (l.src, l.tgt) if v not in nodes and v not in SPECIAL]
    assert not dangling, dangling[:3]


def test_coreference_connects_the_caterpillar_across_sentences():
    doc = load()
    caterpillar = next(v for v, c in doc.sentences[0].nodes.items() if c == "caterpillar")
    same = doc.coref_closure(caterpillar, {"same-entity"})
    assert len(same) > 1
    assert 1 in {
        doc.var2sent()[v] for v in same
    }, "the 'he' of sentence 2 is the caterpillar of sentence 1"
    assert 1 in doc.linked_sentences(0, kinds=("coref",))


def test_graph_edit_keeps_the_document_consistent():
    doc = load()
    s0 = doc.sentences[0]
    var = next(v for v, c in s0.nodes.items() if c == "caterpillar")
    new_graph, report = graph_ops.change_concept(s0.graph, var, "butterfly")
    assert report["ok"], report
    edited = DocGraph(doc.doc_id, list(doc.sentences), list(doc.links))
    edited.sentences[0] = Sentence.build(0, s0.text, new_graph, s0.sid)
    assert (
        "butterfly" in edited.sentences[0].nodes.values()
        and "caterpillar" not in edited.sentences[0].nodes.values()
    )
    assert (
        edited.sentences[0].nodes.keys() == s0.nodes.keys()
    ), "same variables: the links still point at them"
    assert all(
        a.graph == b.graph for a, b in zip(edited.sentences[1:], doc.sentences[1:])
    ), "the other sentences are untouched"
    assert edited.var2sent() == doc.var2sent()


def test_router_follows_the_coreference_link():
    doc = load()
    index = GraphIndex([doc], dense=False, cache=False)
    index.retrieval = "lexical"
    notes = []
    targets, preserve = route_targets(
        doc, "Change the caterpillar into a butterfly", "change_concept", index, notes
    )
    by_sentence = {t.sent_idx: t.role for t in targets}
    assert by_sentence[0] == "direct", "the sentence that names the caterpillar"
    assert by_sentence.get(1) == "linked", "reached through the same-entity link, not through words"
    assert 0 not in preserve and 1 not in preserve
    # the same document without links: only the sentences that say "caterpillar"
    unlinked = DocGraph(doc.doc_id, doc.sentences, [])
    without, _ = route_targets(
        unlinked, "Change the caterpillar into a butterfly", "change_concept", index, []
    )
    assert 1 not in {t.sent_idx for t in without} and len(targets) > len(without)


def test_text_is_edited_only_at_the_aligned_word():
    doc = load()
    s0 = doc.sentences[0]
    var = next(v for v, c in s0.nodes.items() if c == "caterpillar")
    span = s0.align[var]
    assert span != (0, 0)
    new_text = replace_span(s0.text, span, "butterfly")
    assert new_text == "Once upon a time there was a big green butterfly."
    assert len(new_text.split()) == len(s0.text.split())


def test_the_dataset_loader_gives_the_same_document_as_the_export():
    """The default source of the commands (dataset/data) must carry the same graphs, alignments and
    links as the exported example, so the commands use exactly the information of the fixture."""
    exported, loaded = load(), dataset.load_document("d0185")
    assert [s.graph for s in loaded.sentences] == [s.graph for s in exported.sentences]
    assert [s.align for s in loaded.sentences] == [s.align for s in exported.sentences]

    def key(doc):
        return sorted((l.kind, l.src, l.rel, l.tgt) for l in doc.links)

    assert key(loaded) == key(exported)


def test_renaming_an_entity_patches_only_the_aligned_words():
    """On a sentence of our dataset with a named entity: the new text differs from the old one only at
    the words the sentence's own alignment gives to that node."""
    document = dataset.load_document("d0036")
    sentence, var = next(
        (s, v)
        for s in document.sentences
        for v in s.names
        if span_holds(s.graph, s.text, v, s.align)  # the alignment gives exactly the name's words
    )
    new_text, report = edit_sentence(sentence, var, "Foo Bar")
    assert report["ok"], report
    first, last = report["span"]
    words = sentence.text.split()
    assert new_text.split()[: first - 1] == words[: first - 1]
    assert new_text.split()[len(new_text.split()) - (len(words) - last) :] == words[last:]
    assert (
        "Foo" in new_text
        and sentence.names[var].split()[0] not in new_text.split()[first - 1 : first]
    )
