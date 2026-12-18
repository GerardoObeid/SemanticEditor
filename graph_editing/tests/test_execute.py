"""Executing an edit on the text: only the words the edit is about change.

    venv/bin/python -m pytest graph_editing/tests/test_execute.py

The language model is replaced by a function that returns a fixed reply, so no model is needed; the
sentences and their alignments are real ones of our dataset.
"""

from graph_editing.execute import _tidy, delete_nodes, event_window, removed_nodes, rewrite_span
from graph_editing.graph import dataset

DOCUMENT = dataset.load_document("d0185")


def writer_saying(reply):
    return lambda system, user, max_new_tokens=None, shots=(): reply


def event(sentence_index, concept):
    sentence = DOCUMENT.sentences[sentence_index]
    return sentence, next(v for v, c in sentence.nodes.items() if c == concept)


def test_only_the_event_words_are_rewritten_and_the_rest_is_copied():
    sentence, var = event(5, "decide-01")
    first, last = event_window(sentence, var)
    words = sentence.text.split()
    text, report = rewrite_span(
        sentence, var, "negate", writer_saying("the caterpillar did not decide")
    )
    assert report["ok"] and report["window"] == (first, last)
    new = text.split()
    assert (
        new[: first - 1] == words[: first - 1]
        and new[len(new) - (len(words) - last) :] == words[last:]
    )
    assert "did not decide" in text


def test_a_repeated_word_before_the_window_is_dropped_and_the_capital_kept():
    sentence, var = event(1, "comfortable-02")  # "He was very comfortable living ..."
    text, report = rewrite_span(
        sentence, var, "negate", writer_saying("he was not very comfortable")
    )
    assert report["ok"] and text.startswith("He was not very comfortable living")
    sentence, var = event(
        3, "like-01"
    )  # "He liked to eat ..." : the window starts at the first word
    text, _ = rewrite_span(sentence, var, "negate", writer_saying("he did not like"))
    assert text.startswith("He did not like to eat")


def test_a_reply_that_is_not_a_few_words_changes_nothing():
    sentence, var = event(5, "decide-01")
    for reply in (
        "",
        "One day, the caterpillar decided that he did not want to explore outside his house at all.",
    ):
        text, report = rewrite_span(sentence, var, "negate", writer_saying(reply))
        assert text == sentence.text and not report["ok"]


def test_a_node_without_aligned_words_is_not_rewritten():
    sentence, var = event(5, "decide-01")
    sentence.align = {**sentence.align, var: (0, 0)}
    assert event_window(sentence, var) is None
    text, report = rewrite_span(sentence, var, "negate", writer_saying("did not decide"))
    assert text == sentence.text and not report["ok"]


def test_deleting_a_detail_deletes_exactly_its_aligned_words():
    sentence, var = event(0, "big")  # "Once upon a time there was a big green caterpillar."
    assert removed_nodes(sentence, var) == {var}
    text, report = delete_nodes(sentence, {var})
    assert report["ok"] and text == "Once upon a time there was a green caterpillar."


def test_deleting_a_node_with_a_subtree_removes_everything_below_it():
    sentence, var = event(1, "house")  # "... living in his big green house."
    removed = removed_nodes(sentence, var)
    assert removed == {var} | {v for v, c in sentence.nodes.items() if c in ("big", "green")}
    text, report = delete_nodes(sentence, removed)
    # the words of the three nodes are gone, and so are the function words that only belonged to the phrase
    # ("in", "his"): the syntax of the text says what depended on the deleted words
    assert report["ok"] and text == "He was very comfortable living."


def test_punctuation_left_behind_is_tidied():
    assert _tidy("He ran , , and stopped .") == "He ran, and stopped."
    assert _tidy(", then he left .") == "Then he left."
    assert _tidy("He left , .") == "He left."
