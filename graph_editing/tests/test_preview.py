"""The read-only preview, on our own documents with their document-level links and alignments.

    venv/bin/python -m pytest graph_editing/tests/test_preview.py

The input is built the way the platform sends it (sentence graphs, alignments, the analysis with the
links), from dataset/data. Needs the embedding model in the local cache (HF_HUB_OFFLINE=1).
"""

import pytest

from graph_editing.graph import dataset
from graph_editing.preview import build_document, preview
from graph_editing.routing.index import GraphIndex

_cache = {}


def platform_input(doc_id):
    """(sentences, analysis) as the platform stores them for a document."""
    document = dataset.load_document(doc_id)
    sentences = [
        {
            "text": s.text,
            "penman": s.graph,
            "id": s.sid,
            "alignment": {v: list(a) for v, a in s.align.items()},
        }
        for s in document.sentences
    ]
    analysis = dataset.annotation(doc_id)
    return sentences, analysis


def run(doc_id, prompt, with_links=True, operations=None):
    key = (doc_id, with_links)
    if key not in _cache:
        sentences, analysis = platform_input(doc_id)
        document = build_document(sentences, analysis if with_links else None, doc_id)
        index = GraphIndex([document], cache=False)
        index.retrieval = "hybrid"
        index.dense_ready()
        _cache[key] = (document, index)
    document, index = _cache[key]
    return document, preview(document, prompt, index, operations)


def test_the_platform_input_gives_the_same_document_as_the_dataset():
    sentences, analysis = platform_input("d0185")
    built, loaded = build_document(sentences, analysis, "d0185"), dataset.load_document("d0185")

    def key(doc):
        return sorted((l.kind, l.src, l.rel, l.tgt) for l in doc.links)

    assert key(built) == key(loaded)
    assert [s.align for s in built.sentences] == [s.align for s in loaded.sentences]
    assert not built.dropped_links


def test_rename_previews_the_graph_and_the_text_and_applies_nothing():
    document, result = run("d0025", "Replace Mousepox with smallpox everywhere")
    edit = result["edits"][0]
    assert edit["tool"] == "change_name" and edit["preview_status"] == "ready"
    assert result["applied"] is False
    graphs_before = [s.graph for s in document.sentences]
    assert edit["previews"]
    for item in edit["previews"]:
        assert item["report"]["ok"]
        assert '"Smallpox"' in item["after"]["graph"] or '"smallpox"' in item["after"]["graph"]
        after = item["after"]["text"]
        if after is None:  # the words of the node repeat in the sentence: no text is proposed
            assert item["text_patch"] is None
            continue
        first, last = item["text_patch"]["span"]
        before_words, after_words = item["before"]["text"].split(), after.split()
        assert before_words[: first - 1] == after_words[: first - 1]
        assert before_words[last:] == after_words[len(after_words) - (len(before_words) - last) :]
    capitalised = [
        i
        for i in edit["previews"]
        if i["after"]["text"] and i["before"]["text"].startswith("Mousepox")
    ]
    assert capitalised and capitalised[0]["after"]["text"].startswith("Smallpox")
    assert [s.graph for s in document.sentences] == graphs_before  # the document is untouched


def test_the_links_bring_in_the_sentences_that_only_say_he():
    _, linked = run("d0185", "Change the caterpillar into a butterfly")
    _, plain = run("d0185", "Change the caterpillar into a butterfly", with_links=False)
    roles = {t["role"] for t in linked["edits"][0]["targets"]}
    assert "linked" in roles and linked["has_links"]
    assert {t["role"] for t in plain["edits"][0]["targets"]} == {"direct"} and not plain[
        "has_links"
    ]


def test_number_change():
    _, result = run("d0036", "change 16 to 18")
    edit = result["edits"][0]
    assert edit["tool"] == "set_quantity" and edit["preview_status"] == "ready"
    item = edit["previews"][0]
    assert "up to 18 weeks" in item["after"]["text"] and "up to 16 weeks" in item["before"]["text"]
    assert ":quant 18" in item["after"]["graph"]


def test_a_tool_without_readable_arguments_says_so():
    _, result = run("d0036", "make it all about farming")
    edit = result["edits"][0]
    assert edit["preview_status"] == "needs_arguments" and edit["previews"] == []


def writer_saying(reply):
    """A stand-in for the small language model: it always answers `reply`."""
    return lambda system, user, max_new_tokens=None, shots=(): reply


def test_explicit_operations_preview_the_graph_and_the_text_of_a_removal():
    document, result = run(
        "d0185",
        "remove the detail",
        operations=[
            {"tool": "remove_subgraph", "index": 0, "node": "s1b"},
            {"tool": "remove_subgraph", "index": 0, "node": "no_such_node"},
            {"tool": "remove_subgraph", "index": 99, "node": "s1b"},
        ],
    )
    good, unknown_node, bad_index = result["operation_previews"]
    assert (
        good["report"]["ok"]
        and "s1b" in good["before"]["graph"]
        and "s1b" not in good["after"]["graph"]
    )
    assert good["after"]["text"] == "Once upon a time there was a green caterpillar."
    assert not unknown_node["report"]["ok"] and unknown_node["after"]["graph"] is None
    assert not bad_index["report"]["ok"]


def test_a_negation_is_previewed_in_the_graph_and_in_the_words_of_the_event_only():
    document, _ = run("d0185", "x")
    index = _cache[("d0185", True)][1]
    prompt = "Say that the caterpillar did not decide to explore"
    result = preview(
        document, prompt, index, writer=writer_saying("the caterpillar did not decide")
    )
    edit = result["edits"][0]
    assert edit["tool"] == "set_polarity" and edit["preview_status"] == "ready"
    item = next(p for p in edit["previews"] if p["concept"] == "decide-01")
    assert (
        item["after"]["text"]
        == "One day, the caterpillar did not decide he wanted to explore outside his house."
    )
    assert ":polarity -" in item["after"]["graph"] and "full-negative" in item["after"]["graph"]
    assert item["verified"] is True, "the fast spaCy check sees the negation of the event"
    assert (
        any(i["relation"] == "temporal" for i in edit["impact"]["items"])
        or edit["impact"]["link_updates"]
    )


def test_a_wrong_text_from_the_model_is_flagged_not_hidden():
    document, _ = run("d0185", "x")
    index = _cache[("d0185", True)][1]
    result = preview(
        document,
        "Say that the caterpillar did not decide to explore",
        index,
        writer=writer_saying("the caterpillar decided"),
    )
    assert all(
        p["after"]["text"] is None for p in result["edits"][0]["previews"]
    ), "a reply without a negation is refused"


def test_without_a_writer_the_graph_is_previewed_and_the_text_is_not():
    document, _ = run("d0185", "x")
    index = _cache[("d0185", True)][1]
    result = preview(document, "Say that the caterpillar did not decide to explore", index)
    item = result["edits"][0]["previews"][0]
    assert item["after"]["graph"] and item["after"]["text"] is None
    assert any("no writer" in note for note in item["report"]["notes"])


def test_gliner_reads_a_rename_the_syntax_cannot():
    """A capitalised instruction verb in front of proper names leaves spaCy with several unknown words
    ("Rename", "Marcus", "Lee"); the entity spans of GLiNER give one old and one new name."""
    from graph_editing.routing.entities import prompt_entities

    if not prompt_entities("Replace Orioles with Nova"):
        pytest.skip("GLiNER or its cached model is not available")
    document = dataset.load_document("d0011")
    index = GraphIndex([document], cache=False)
    index.retrieval = "hybrid"
    index.dense_ready()
    prompt = "Rename Camden Yards to Marcus Lee"
    plain = preview(document, prompt, index)["edits"][0]
    with_entities = preview(document, prompt, index, entities=prompt_entities)["edits"][0]
    assert plain["preview_status"] == "needs_arguments"
    assert with_entities["preview_status"] == "ready"
    assert all(
        '"Marcus"' in p["after"]["graph"] and '"Lee"' in p["after"]["graph"]
        for p in with_entities["previews"]
    )


def test_every_proposed_change_has_a_plain_summary():
    from graph_editing.preview import describe

    insert = {
        "kind": "insert",
        "index": 3,
        "after": {"text": "It rained."},
        "placed_by": "by meaning",
    }
    assert describe(insert)["title"] == "Add a new sentence after sentence 3"
    extend = {
        "kind": "extend",
        "index": 2,
        "before": {"text": "A."},
        "after": {"text": "A and B."},
        "fact": "B",
    }
    assert (
        describe(extend)["title"] == "Extend sentence 3"
        and "A and B." in describe(extend)["change"]
    )
    edit = {"index": 0, "concept": "person", "text_patches": [{"old": "9.8", "new": "12"}]}
    assert describe(edit)["change"] == "'9.8' -> '12'"


def test_a_year_is_changed_like_a_number():
    _, result = run("d0036", "Change 1995 to 1996")
    edit = result["edits"][0]
    assert edit["preview_status"] == "ready"
    item = edit["previews"][0]
    assert item["after"]["text"] == "The clinic was established in 1996."
    assert ":year 1996" in item["after"]["graph"]


def test_a_part_of_a_full_name_renames_that_part_everywhere_it_is_written():
    _, result = run("d0036", "Replace Derzis with Smith")
    edit = result["edits"][0]
    assert edit["preview_status"] == "ready"
    texts = [p["after"]["text"] for p in edit["previews"]]
    assert "the clinic's owner was Diane Smith." in texts  # the full name keeps its first name
    assert any(t.startswith("Smith announced") for t in texts)  # the short name is replaced whole


def test_a_removal_takes_the_event_that_only_carried_the_removed_thing():
    _, result = run("d0036", "Remove the detail about the security cameras")
    edit = result["edits"][0]
    assert edit["tool"] == "remove_subgraph" and edit["preview_status"] == "ready"
    item = edit["previews"][0]
    assert "destroy-01" in item["report"]["notes"][0]  # the event goes with its only argument
    assert "cameras" not in item["after"]["text"] and "destroyed" not in item["after"]["text"]
    assert "generator severely damaged" in item["after"]["text"]
