"""The graph diff and the text patches that describe an edit.

venv/bin/python -m pytest graph_editing/tests/test_diff.py
"""

from graph_editing.graph import dataset, graph_ops
from graph_editing.graph.diff import graph_diff
from graph_editing.graph.text_patch import apply_text_patches, text_patches

SENTENCE = '(a / go-02 :ARG0 (p / person :name (n / name :op1 "Anna")) :ARG1 (c / city :mod (b / big)) :aspect state :modal-strength full-affirmative)'


def test_a_rename_is_a_change_of_the_entity_and_the_name_node_is_not_listed():
    after, _ = graph_ops.change_name(SENTENCE, "p", "Maria Lopez")
    diff = graph_diff(SENTENCE, after)
    assert diff["changed"] == [{"var": "p", "what": "name", "from": "Anna", "to": "Maria Lopez"}]
    assert diff["removed_nodes"] == [] and diff["added_nodes"] == []


def test_a_negation_changes_two_attributes():
    after, _ = graph_ops.set_attribute(SENTENCE, "a", ":polarity", "-")
    after, _ = graph_ops.set_attribute(after, "a", ":modal-strength", "full-negative")
    changes = {c["what"]: (c["from"], c["to"]) for c in graph_diff(SENTENCE, after)["changed"]}
    assert changes == {
        ":polarity": (None, "-"),
        ":modal-strength": ("full-affirmative", "full-negative"),
    }


def test_a_removal_lists_the_nodes_and_the_edges_that_went():
    after, _ = graph_ops.remove_subgraph(SENTENCE, "c")
    diff = graph_diff(SENTENCE, after)
    assert set(diff["removed_nodes"]) == {"c", "b"} and diff["added_nodes"] == []
    assert {"src": "a", "role": ":ARG1", "tgt": "c"} in diff["removed_edges"]


def test_a_new_role_is_a_change_and_is_also_in_the_edge_lists():
    after, _ = graph_ops.change_role(SENTENCE, "c", ":ARG2")
    diff = graph_diff(SENTENCE, after)
    assert {"var": "c", "what": "role", "from": ":ARG1", "to": ":ARG2", "parent": "a"} in diff[
        "changed"
    ]
    assert {"src": "a", "role": ":ARG2", "tgt": "c"} in diff["added_edges"]
    assert {"src": "a", "role": ":ARG1", "tgt": "c"} in diff["removed_edges"]


def test_an_unchanged_graph_has_an_empty_diff():
    sentence = dataset.load_document("d0185", align=False).sentences[0]
    diff = graph_diff(sentence.graph, sentence.graph)
    assert not any(diff.values())


def test_text_patches_rebuild_the_new_text_and_can_be_applied_in_any_order():
    old, new = (
        "One day, the caterpillar decided he wanted to explore.",
        "One day, the caterpillar did not decide he wanted to go and explore.",
    )
    patches = text_patches(old, new)
    assert len(patches) == 2
    assert apply_text_patches(old, patches)[0] == new
    assert apply_text_patches(old, list(reversed(patches)))[0] == new


def test_a_patch_in_the_wrong_place_is_refused():
    text, conflicts = apply_text_patches(
        "a b c",
        [{"span": [2, 2], "old": "x", "new": "y"}, {"span": [9, 9], "old": "c", "new": "d"}],
    )
    assert text == "a b c" and len(conflicts) == 2
