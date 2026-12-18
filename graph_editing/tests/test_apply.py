"""Making a previewed change: the new state of the document, nothing stored.

    venv/bin/python -m pytest graph_editing/tests/test_apply.py

The previews come from the real router on our documents; the small language model is replaced by a
function that always answers the same words, so no model is needed for it.
"""

import pytest
from test_preview import platform_input, run, writer_saying

from graph_editing.apply import ApplyError, apply_changes
from graph_editing.graph import dataset
from graph_editing.preview import build_document, content_hash, preview


def accepted_from(edit):
    return [
        {"index": p["index"], "op": p["op"], "text_patches": p["text_patches"]}
        for p in edit["previews"]
    ]


def test_the_accepted_previews_become_exactly_what_was_previewed():
    document, result = run("d0025", "Replace Mousepox with smallpox everywhere")
    edit = result["edits"][0]
    sentences, analysis = platform_input("d0025")
    new = apply_changes(document, analysis, accepted_from(edit))
    assert new["applied"] and not new["warnings"]
    by_index = {s["index"]: s for s in new["sentences"]}
    for item in edit["previews"]:
        if (
            item["after"]["text"] is not None
            and sum(p["index"] == item["index"] for p in edit["previews"]) == 1
        ):
            assert by_index[item["index"]]["text"] == item["after"]["text"]
            assert by_index[item["index"]]["penman"] == item["after"]["graph"]
    changed = {s["index"] for s in new["sentences"] if s["changed"]}
    assert changed == {
        p["index"] for p in edit["previews"]
    }, "only the sentences of the previews changed"
    assert [s["text"] for s in new["sentences"] if not s["changed"]] == [
        document.sentences[s["index"]].text for s in new["sentences"] if not s["changed"]
    ]


def test_two_changes_in_one_sentence_are_both_made():
    document, result = run("d0025", "Replace Mousepox with smallpox everywhere")
    edit = result["edits"][0]
    same = [p for p in edit["previews"] if p["index"] == 0]
    assert len(same) >= 2, "sentence 1 has two nodes named Mousepox"
    new = apply_changes(document, platform_input("d0025")[1], accepted_from({"previews": same}))
    graph = new["sentences"][0]["penman"]
    assert graph.count('"Smallpox"') + graph.count('"smallpox"') >= 2 and "Mousepox" not in graph


def test_nothing_is_changed_in_the_document_it_was_given():
    document, result = run("d0025", "Replace Mousepox with smallpox everywhere")
    graphs, links = [s.graph for s in document.sentences], list(document.links)
    apply_changes(document, platform_input("d0025")[1], accepted_from(result["edits"][0]))
    assert [s.graph for s in document.sentences] == graphs and document.links == links


def test_the_alignment_of_a_changed_sentence_is_recomputed():
    document, result = run("d0185", "Say that the caterpillar did not decide to explore")
    document = build_document(*platform_input("d0185")[:1], platform_input("d0185")[1], "d0185")
    index = _cached_index(document)
    edit = preview(
        document,
        "Say that the caterpillar did not decide to explore",
        index,
        writer=writer_saying("the caterpillar did not decide"),
    )["edits"][0]
    item = next(p for p in edit["previews"] if p["concept"] == "decide-01")
    new = apply_changes(document, platform_input("d0185")[1], accepted_from({"previews": [item]}))
    sentence = new["sentences"][item["index"]]
    assert sentence["text"].startswith("One day, the caterpillar did not decide")
    assert set(sentence["alignment"]) == set(document.sentences[item["index"]].nodes)
    assert new["reparse"] == [item["index"]]


def _cached_index(document):
    from graph_editing.routing.index import GraphIndex

    index = GraphIndex([document], cache=False)
    index.retrieval = "hybrid"
    index.dense_ready()
    return index


def test_a_negation_flips_the_modal_strength_in_the_analysis():
    document, _ = run("d0185", "x")
    analysis = platform_input("d0185")[1]
    event = next(v for v, c in document.sentences[0].nodes.items() if c == "exist-91")
    new = apply_changes(
        document,
        analysis,
        [{"index": 0, "op": {"tool": "set_polarity", "node": event, "args": {"value": "-"}}}],
    )
    strengths = [l["strength"] for l in new["analysis"]["modal"] if l["event"] == event]
    assert strengths and set(strengths) == {"full-negative"}
    assert (
        ":polarity -" in new["sentences"][0]["penman"]
        and "full-negative" in new["sentences"][0]["penman"]
    )
    assert any(
        l["strength"] == "full-affirmative" for l in analysis["modal"] if l["event"] == event
    ), "the input was not edited"


def test_removing_a_node_drops_the_links_that_name_it_and_keeps_the_other_keys():
    document, _ = run("d0185", "x")
    analysis = platform_input("d0185")[1]
    analysis = {**analysis, "notes": ["kept"], "relations": analysis.get("relations", [])}
    linked = {v for l in analysis["temporal"] for v in (l["event"], l["other"])}
    index, event = (
        next(  # an event that is not the root of its sentence (a root cannot be removed) and has links
            (s.idx, v)
            for s in document.sentences
            for v in s.attrs
            if ":aspect" in s.attrs[v] and v not in s.roots and v in linked
        )
    )
    new = apply_changes(
        document, analysis, [{"index": index, "op": {"tool": "remove_subgraph", "node": event}}]
    )
    assert not new["warnings"]
    names = {v for l in new["analysis"]["temporal"] for v in (l["event"], l["other"])}
    assert event not in names and all(
        l["event"] != event and l["source"] != event for l in new["analysis"]["modal"]
    )
    assert new["analysis"]["notes"] == ["kept"]
    assert (
        event not in new["sentences"][index]["alignment"]
        and f"{event} /" not in new["sentences"][index]["penman"]
    )


def test_a_patch_that_does_not_fit_is_reported_and_the_text_is_kept():
    document, _ = run("d0025", "x")
    wrong = {"span": [1, 1], "old": "NotTheWord", "new": "Smallpox"}
    new = apply_changes(
        document,
        platform_input("d0025")[1],
        [
            {
                "index": 0,
                "op": {"tool": "change_name", "node": "s1d", "args": {"name": "Smallpox"}},
                "text_patches": [wrong],
            }
        ],
    )
    assert new["sentences"][0]["text"] == document.sentences[0].text
    assert any("not the ones the patch expected" in w for w in new["warnings"])


def test_a_request_that_cannot_be_applied_is_refused():
    document, _ = run("d0025", "x")
    with pytest.raises(ApplyError):
        apply_changes(
            document,
            {},
            [{"index": 999, "op": {"tool": "change_name", "node": "x", "args": {"name": "A"}}}],
        )
    new = apply_changes(
        document,
        {},
        [
            {
                "index": 0,
                "op": {"tool": "change_name", "node": "no_such_node", "args": {"name": "A"}},
            }
        ],
    )
    assert new["warnings"] and not new["changes"]


def test_the_content_hash_changes_with_the_content_only():
    document, _ = run("d0025", "x")
    again = build_document(*platform_input("d0025")[:1], platform_input("d0025")[1], "d0025")
    assert content_hash(document) == content_hash(again)
    edited = build_document(
        [
            {**s, "text": s["text"] + " Extra."} if i == 0 else s
            for i, s in enumerate(platform_input("d0025")[0])
        ],
        platform_input("d0025")[1],
        "d0025",
    )
    assert content_hash(edited) != content_hash(document)
