"""The impact of an edit through the document-level links (indirect effects), on our own documents.

    venv/bin/python -m pytest graph_editing/tests/test_impact.py

No embedding model is needed. The cases are found in the data, not written by hand, so they follow the
dataset when it changes.
"""

from graph_editing.graph import dataset
from graph_editing.graph.doc_graph import DocGraph
from graph_editing.impact import impact

_documents = {}


def documents():
    if not _documents:
        _documents.update(dataset.load_documents(align=False))
    return _documents


def node_of(document, concept, sentence=0):
    return next(v for v, c in document.sentences[sentence].nodes.items() if c == concept)


def find_event_between():
    """(document, sentence, var, earlier, later): an event with events ordered before and after it."""
    for document in documents().values():
        for sentence in document.sentences:
            for var in sentence.nodes:
                before, after = [], []
                for link in document.links:
                    if link.kind != "temporal" or var not in (link.src, link.tgt):
                        continue
                    other = link.tgt if link.src == var else link.src
                    var_is_later = (link.rel == "after") == (link.src == var)
                    if link.rel in ("before", "after"):
                        (before if var_is_later else after).append(other)
                if before and after:
                    return document, sentence.idx, var, before, after
    raise AssertionError("no event with a before and an after neighbour in the data")


def test_a_changed_entity_reaches_every_mention_of_its_chain():
    document = documents()["d0185"]
    caterpillar = node_of(document, "caterpillar")
    result = impact(document, "change_concept", [(0, caterpillar)])
    chain = document.coref_closure(caterpillar, {"same-entity"}) - {caterpillar}
    assert {i["var"] for i in result["items"]} == {v for v in chain if v in document.var2sent()}
    severities = {i["severity"] for i in result["items"]}
    assert severities <= {"check", "context"} and "context" in severities
    pronoun = next(i for i in result["items"] if i["severity"] == "context")
    assert "takes part" in pronoun["why"] or "keeps taking part" in pronoun["why"]


def test_removing_an_entity_leaves_pronouns_without_an_antecedent():
    document = documents()["d0185"]
    result = impact(document, "remove_subgraph", [(0, node_of(document, "caterpillar"))])
    dangling = [i for i in result["items"] if i["severity"] == "dangling"]
    assert dangling and all(i["index"] > 0 for i in dangling)


def test_negating_an_event_updates_its_modal_link():
    document = documents()["d0185"]
    event = node_of(document, "exist-91")
    result = impact(document, "set_polarity", [(0, event)])
    assert {"link": f"author full-affirmative {event}", "suggestion": "full-negative"} in result[
        "link_updates"
    ]


def test_removing_an_event_breaks_the_order_that_held_only_through_it():
    document, index, var, before, after = find_event_between()
    result = impact(document, "remove_subgraph", [(index, var)])
    bridged = [i for i in result["items"] if i["indirect"] and i["relation"] == "temporal"]
    assert bridged and all(len(i["via"]) == 2 for i in bridged)
    assert {i["var"] for i in bridged} <= set(after)
    assert any(i["severity"] == "broken" and not i["indirect"] for i in result["items"])


def test_the_events_whose_modality_a_node_holds_are_reached():
    for document in documents().values():
        conceivers = [
            l for l in document.links if l.kind == "modal" and l.src not in dataset.CONCEIVERS
        ]
        if conceivers:
            link = conceivers[0]
            result = impact(
                document, "remove_subgraph", [(document.var2sent()[link.src], link.src)]
            )
            held = [i for i in result["items"] if i["relation"] == "modal"]
            assert any(
                i["var"] == link.tgt and i["indirect"] and i["severity"] == "broken" for i in held
            )
            return
    raise AssertionError("no modal link with an event or entity as its source in the data")


def test_the_other_mentions_of_the_same_event_are_reached():
    for document in documents().values():
        links = [l for l in document.links if l.rel == "same-event"]
        if links:
            link = links[0]
            result = impact(document, "set_polarity", [(document.var2sent()[link.src], link.src)])
            assert any(
                i["var"] == link.tgt and i["relation"] == "same_event" for i in result["items"]
            )
            return
    raise AssertionError("no same-event link in the data")


def test_impact_only_reads_and_a_document_without_links_has_none():
    document = documents()["d0185"]
    graphs = [s.graph for s in document.sentences]
    links = list(document.links)
    impact(document, "remove_subgraph", [(0, node_of(document, "caterpillar"))])
    assert [s.graph for s in document.sentences] == graphs and document.links == links
    plain = DocGraph(document.doc_id, document.sentences)  # the same sentences, no links
    result = impact(plain, "remove_subgraph", [(0, node_of(document, "caterpillar"))])
    assert result["items"] == [] and result["link_updates"] == []


def test_an_insertion_flags_the_pronoun_of_the_sentence_after_it():
    from graph_editing.impact import insertion_impact
    from graph_editing.preview import build_document

    document = build_document(
        [
            {
                "text": "Ana left.",
                "penman": '(s1l / leave-01 :ARG0 (s1a / person :name (s1n / name :op1 "Ana")))',
            },
            {
                "text": "She was tired.",
                "penman": "(s2t / tired-01 :ARG1 (s2p / person :refer-person 3rd :refer-number singular))",
            },
        ]
    )
    found = insertion_impact(document, 0)
    assert [(i["index"], i["relation"], i["severity"]) for i in found["items"]] == [
        (1, "coref", "check")
    ]
    assert insertion_impact(document, 1)["items"] == []  # at the end nothing follows
