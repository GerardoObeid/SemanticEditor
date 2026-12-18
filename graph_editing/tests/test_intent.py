"""A prompt read from its own graph: what it asks for, where it is in the document, what changes.

    venv/bin/python -m pytest graph_editing/tests/test_intent.py

`fixtures/eurecom_demo.json` holds a short document written by a user and three prompts, with the graphs
that the project's sentence parser gave for them (parsing is not run in the tests). The code under test has
no list of verbs or phrasings: it reads the graph.
"""

import json
from pathlib import Path

import pytest

from graph_editing import intent
from graph_editing.graph import alignment
from graph_editing.graph.graph_ops import apply_op
from graph_editing.preview import build_document, preview
from graph_editing.routing.index import GraphIndex

FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "eurecom_demo.json").read_text())
CLAIM, REMOVE, REPLACE = FIXTURE["prompt_graphs"]
GRAPHS = FIXTURE["prompt_graphs"]


def document():
    doc = build_document(FIXTURE["sentences"], None, "demo")
    for sentence in doc.sentences:
        sentence.align = alignment.align(sentence.graph, sentence.text)
    return doc


def test_the_graph_says_whether_it_is_a_command_and_what_its_contents_are():
    claim, remove, replace = (intent.read(text, GRAPHS[text]) for text in (CLAIM, REMOVE, REPLACE))
    assert not claim.imperative and remove.imperative and replace.imperative
    assert len(remove.arguments) == 1 and len(replace.arguments) == 2


def test_the_old_content_is_found_by_meaning_whatever_the_roles_and_the_wrapper_words():
    doc = document()
    replace = intent.find(
        doc,
        intent.read(REPLACE, GRAPHS[REPLACE]),
        intent.read(REPLACE, GRAPHS[REPLACE]).arguments[0][1],
    )
    remove_intent = intent.read(REMOVE, GRAPHS[REMOVE])
    remove = intent.find(doc, remove_intent, remove_intent.arguments[0][1])
    for match in (replace, remove):  # "I don't have GPU's": have-91 with a negation and a gpu
        assert match.index == 1 and match.root == "s2h2" and match.score == 1.0
    assert (
        remove.prompt_root != remove_intent.arguments[0][1]
    ), "the wrapper ('the part that says') did not match"


def test_a_replacement_swaps_the_graph_content_and_the_words():
    doc = document()
    read = intent.read(REPLACE, GRAPHS[REPLACE])
    (item,) = intent.plan(doc, read, "replace_subgraph")
    sentence = doc.sentences[item["index"]]
    graph, report = apply_op(
        sentence.graph, item["op"]["tool"], item["op"]["node"], **item["op"]["args"]
    )
    assert report["ok"] and "use-01" in graph
    assert (
        "s2h2" not in graph and ":polarity -" not in graph
    ), "the negated 'have' is gone; the other 'have' stays"
    assert (
        ":ARG0 s2p" in graph
    ), "the speaker of the new content is the speaker the document already has"
    assert "s2g" not in graph, "the old gpu node is gone and the new nodes have new variables"
    text = intent.swap_words(sentence.text, tuple(item["old_span"]), item["new"])
    assert text.endswith("at my computer and I am using EURECOM GPUs.")
    assert text.startswith(
        sentence.text.split(" because")[0]
    ), "the rest of the sentence is untouched"


def test_a_removal_takes_the_phrase_with_its_and_and_keeps_the_final_stop():
    doc = document()
    read = intent.read(REMOVE, GRAPHS[REMOVE])
    (item,) = intent.plan(doc, read, "remove_subgraph")
    assert item["old"].endswith("I don't have GPU's.") and item["old"].startswith("and I"), item[
        "old"
    ]
    assert item["op"] == {"tool": "remove_subgraph", "node": "s2h2"}


def test_a_statement_is_compared_with_the_document_and_the_disagreement_is_reported():
    doc = document()
    (conflict,) = intent.conflicts(doc, intent.read(CLAIM, GRAPHS[CLAIM]))
    assert conflict["index"] == 1 and conflict["node"] == "s2h2" and conflict["entity"] == "gpu"
    assert conflict["document_says"] == "not have gpu" and conflict["claim_says"] == "use gpu"
    agrees = "(a / have-91 :ARG1 (p / person :refer-person 1st) :ARG2 (w / window :refer-number plural) :aspect state)"
    assert (
        intent.conflicts(doc, intent.read("I have windows.", agrees)) == []
    ), "a statement that agrees leaves no conflict"


def test_content_that_is_not_in_the_document_gives_no_edit():
    doc = document()
    other = '(a / remove-01 :ARG1 (c / cat :name (n / name :op1 "Tom")) :mode imperative :aspect performance)'
    assert intent.plan(doc, intent.read("Remove Tom the cat.", other), "remove_subgraph") == []


@pytest.fixture(scope="module")
def indexed():
    doc = build_document(FIXTURE["sentences"], None, "demo")
    index = GraphIndex([doc], cache=False)
    index.retrieval = "hybrid"
    index.dense_ready()
    return doc, index


def test_the_preview_uses_the_prompt_graph_and_does_not_depend_on_the_wording(indexed):
    doc, index = indexed
    replaced = preview(doc, REPLACE, index, prompt_graph=GRAPHS[REPLACE])["edits"][0]
    assert replaced["tool"] == "replace_subgraph" and replaced["preview_status"] == "ready"
    after = replaced["previews"][0]["after"]["text"]
    assert after.endswith("and I am using EURECOM GPUs.")
    # the same request worded differently: only the parse of the prompt changes, not the code
    reworded = "Instead of 'I don't have GPU's' write 'I am using EURECOM GPUs'."
    again = preview(doc, reworded, index, prompt_graph=GRAPHS[REPLACE])["edits"][0]
    assert again["previews"][0]["after"]["text"] == after


def test_a_statement_becomes_a_claim_with_the_conflicts_to_choose_from(indexed):
    doc, index = indexed
    edit = preview(doc, CLAIM, index, prompt_graph=GRAPHS[CLAIM])["edits"][0]
    assert (
        edit["tool"] == "assert_claim"
        and edit["preview_status"] == "needs_choice"
        and edit["previews"] == []
    )
    assert [c["node"] for c in edit["conflicts"]] == ["s2h2"]


def test_without_a_prompt_graph_nothing_changes(indexed):
    doc, index = indexed
    edit = preview(doc, REPLACE, index)["edits"][0]
    assert edit["conflicts"] == [] and edit["preview_status"] in (
        "needs_arguments",
        "no_match",
        "ready",
    )
