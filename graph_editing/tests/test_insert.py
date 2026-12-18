"""Adding a sentence: parse a simple sentence, give its graph new variables, place it, link it.

    venv/bin/python -m pytest graph_editing/tests/test_insert.py

The parser is replaced by a function that returns a fixed graph, so no model is needed; the document
is a real one of our dataset.
"""

from graph_editing.graph import dataset
from graph_editing.insert import insert_sentence, next_unit, rename_variables

NAME = '(a / visit-01 :ARG0 (p / person :name (n / name :op1 "{name}")) :ARG1 (c / city) :aspect performance :modal-strength full-affirmative)'


def fake_parser(name):
    return lambda text: NAME.format(name=name)


def test_the_new_sentence_gets_variables_that_are_new_and_an_alignment():
    document = dataset.load_document("d0185")
    unit = next_unit(document)
    inserted, report = insert_sentence(document, 2, "Anna visited the city.", fake_parser("Anna"))
    assert report["ok"] and report["index"] == 3
    new = inserted.sentences[3]
    assert set(new.nodes) and all(v.startswith(f"s{unit}") for v in new.nodes)
    assert not set(new.nodes) & set(document.var2sent()), "no variable of the document is reused"
    assert set(new.align) == set(new.nodes), "every node has an alignment"
    assert [s.idx for s in inserted.sentences] == list(range(len(document.sentences) + 1))


def test_the_original_document_is_not_changed():
    document = dataset.load_document("d0185")
    graphs, links, count = (
        [s.graph for s in document.sentences],
        list(document.links),
        len(document.sentences),
    )
    insert_sentence(document, 2, "Anna visited the city.", fake_parser("Anna"))
    assert len(document.sentences) == count and [s.graph for s in document.sentences] == graphs
    assert document.links == links


def test_the_links_follow_the_sentences_that_moved():
    document = dataset.load_document("d0185")
    inserted, _ = insert_sentence(document, 2, "Anna visited the city.", fake_parser("Anna"))
    where = inserted.var2sent()
    for link in inserted.links:
        assert link.src_sent == where.get(link.src, -1) and link.tgt_sent == where.get(link.tgt, -1)
    old = {(l.kind, l.src, l.rel, l.tgt) for l in document.links}
    assert old <= {
        (l.kind, l.src, l.rel, l.tgt) for l in inserted.links
    }, "no link of the document was lost"


def test_the_modal_strength_and_a_repeated_name_are_linked():
    document = dataset.load_document("d0036")  # JWHO is a name of this document
    inserted, report = insert_sentence(document, 4, "JWHO visited the city.", fake_parser("JWHO"))
    new = inserted.sentences[report["index"]]
    event = next(v for v, c in new.nodes.items() if c == "visit-01")
    person = next(iter(new.names))
    brought = [l for l in inserted.links if event in (l.src, l.tgt) or person in (l.src, l.tgt)]
    assert any(
        l.kind == "modal" and l.src == "author" and l.tgt == event and l.rel == "full-affirmative"
        for l in brought
    )
    coref = [l for l in brought if l.kind == "coref" and l.rel == "same-entity"]
    assert (
        coref and coref[0].src == person and coref[0].tgt_sent < report["index"]
    ), "linked to an earlier mention"


def test_a_sentence_the_parser_cannot_read_leaves_the_document_alone():
    document = dataset.load_document("d0185")
    same, report = insert_sentence(document, 0, "???", lambda text: None)
    assert same is document and not report["ok"]


def test_variables_are_renamed_consistently():
    renamed = rename_variables("(a / go-02 :ARG0 (b / person) :ARG1 b :aspect state)", 7)
    assert "s7a / go-02" in renamed and "s7b / person" in renamed and ":ARG1 s7b" in renamed
