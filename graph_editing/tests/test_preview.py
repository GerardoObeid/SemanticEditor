"""The read-only preview, on our own documents with their document-level links and alignments.

    venv/bin/python -m pytest graph_editing/tests/test_preview.py

The input is built the way the platform sends it (sentence graphs, alignments, the analysis with the
links), from dataset/data. Needs the embedding model in the local cache (HF_HUB_OFFLINE=1).
"""

import json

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
    analysis = json.loads((dataset.DOCLEVEL / f"{doc_id}.json").read_text())["annotation"]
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


def test_explicit_operations_preview_the_graph_only():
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
    assert good["after"]["text"] is None
    assert not unknown_node["report"]["ok"] and unknown_node["after"]["graph"] is None
    assert not bad_index["report"]["ok"]
