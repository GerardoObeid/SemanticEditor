"""Adding content: the request becomes a new sentence placed by meaning (writer and embedder are stubs)."""

import numpy as np

from graph_editing import addition
from graph_editing.preview import build_document


def doc():
    return build_document(
        [
            {
                "text": "I like cats.",
                "penman": "(s1l / like-01 :ARG0 (s1p / person) :ARG1 (s1c / cat))",
            },
            {"text": "Stocks fell today.", "penman": "(s2f / fall-01 :ARG1 (s2s / stock))"},
        ]
    )


class Embedder:
    def encode(self, texts, **kwargs):
        vectors = [[1.0, 0.0] if "cat" in t.lower() else [0.0, 1.0] for t in texts]
        return np.array(vectors)


def writer(system, user, max_new_tokens=None, shots=()):
    return "The cat is black."


def test_new_sentence_goes_after_the_closest_in_meaning():
    previews, status, _ = addition.plan(doc(), "Add that the cat is black", writer, Embedder())
    assert status == "ready"
    item = previews[0]
    assert item["kind"] == "insert" and item["after"]["text"] == "The cat is black."
    assert item["op"]["after"] == 0 and item["index"] == 1
    assert item["candidates"][0]["after"] == 0 and not item["ambiguous"] is None


def test_without_a_writer_nothing_is_invented():
    previews, status, _ = addition.plan(doc(), "Add that the cat is black", None, Embedder())
    assert previews == [] and status == "needs_arguments"


def test_unusable_reply_is_refused():
    bad = lambda *a, **k: "ok"
    assert addition.plan(doc(), "Add x", bad, Embedder())[1] == "needs_arguments"


def test_coordinated_requests_are_split_by_syntax():
    from graph_editing.routing.tool_select import split_clauses

    assert (
        len(split_clauses("Replace Mousepox with smallpox and remove the part about vaccines")) == 2
    )
    assert split_clauses("He opened and closed the door") == ["He opened and closed the door"]
    three = split_clauses(
        "The class was good, and the professor was present, and add that I am happy"
    )
    assert len(three) == 3


def test_statements_and_that_clauses_are_content_not_commands():
    assert addition.states_content("the professor was present")
    assert addition.states_content("can you add that I am excited")
    assert not addition.states_content("Replace Mousepox with smallpox")


def test_several_insertions_apply_from_the_last_position_back():
    from graph_editing.preview import _insert_order

    def edit(after):
        return {"previews": [{"kind": "insert", "op": {"after": after}}]}

    assert _insert_order([edit(1), edit(4), edit(1)]) == [[1, 0], [2, 0], [0, 0]]


def test_extension_keeps_the_sentence_and_does_not_repeat_it():
    old = "We are going to travel to Italy."
    assert addition.keeps_every_word(old, "We are going to travel to Italy and visit Rome.")
    assert not addition.keeps_every_word(old, "We travel to Italy.")
    assert not addition.repeats_the_sentence(old, "We are going to travel to Italy and visit Rome.")
    assert addition.repeats_the_sentence(old, "We are going to travel to Italy and go to Italy.")


def test_a_statement_is_not_a_command():
    assert addition.states_content("And in Italy im going to dolomites", declarative_only=True)
    assert not addition.states_content("Replace Italy with Spain", declarative_only=True)


def test_a_fact_the_document_already_says_is_flagged():
    d = build_document(
        [
            {
                "text": "I hope the professor is present.",
                "penman": "(s1h / hope-01 :ARG0 (s1p / person))",
            },
            {"text": "Stocks fell today.", "penman": "(s2f / fall-01 :ARG1 (s2s / stock))"},
        ]
    )
    assert addition.already_said(d, "The professor was present.") == 0
    assert addition.already_said(d, "The weather was cold.") is None


def test_position_and_grounded_sentence_win_over_meaning():
    from types import SimpleNamespace as T

    end = [T(role="anchor", sent_idx=1, score=10.0, reasons=["position:at the end"])]
    assert addition._named_position(end) == 1
    near = [
        T(role="direct", sent_idx=4, score=2.0, reasons=["concept:weekend"]),
        T(role="direct", sent_idx=2, score=1.0, reasons=["concept:next"]),
    ]
    assert addition._grounded_sentence(near) == 4
    tie = [
        T(role="direct", sent_idx=4, score=2.0, reasons=["concept:a"]),
        T(role="direct", sent_idx=2, score=2.0, reasons=["concept:b"]),
    ]
    assert addition._grounded_sentence(tie) is None


def test_calibration_rescales_without_changing_the_order():
    import numpy as np

    from graph_editing.routing.tool_select import calibrate

    raw = np.array([0.4, 0.3, 0.2, 0.1])
    sharp, flat = calibrate(raw, 0.35), calibrate(raw, 2.0)
    assert abs(sharp.sum() - 1) < 1e-9 and abs(flat.sum() - 1) < 1e-9
    assert list(np.argsort(-sharp)) == list(np.argsort(-raw)) == list(np.argsort(-flat))
    assert sharp.max() > raw.max() > flat.max()


def test_the_router_reports_a_calibrated_probability_and_the_grounding_apart():
    d = doc()
    from graph_editing.routing.index import GraphIndex
    from graph_editing.routing.router import route

    edit = route(d, "Replace cat with dog", index=GraphIndex([d])).edits[0]
    assert 0.0 <= edit.confidence <= 1.0 and edit.grounding in ("strong", "weak", "none")


def people_doc():
    return build_document(
        [
            {
                "text": "Diane Derzis owned the clinic.",
                "penman": '(s1o / own-01 :ARG0 (s1p / person :name (s1n / name :op1 "Diane" :op2 "Derzis")) :ARG1 (s1c / clinic))',
            },
            {
                "text": "Judge Reeves blocked the law.",
                "penman": '(s2b / block-01 :ARG0 (s2p / person :name (s2n / name :op1 "Reeves")) :ARG1 (s2l / law))',
            },
            {
                "text": "Derzis closed it.",
                "penman": '(s3c / close-01 :ARG0 (s3p / person :name (s3n / name :op1 "Derzis")) :ARG1 (s3i / thing))',
            },
        ]
    )


def test_a_pronoun_is_replaced_by_the_nearest_person_and_a_short_name_is_the_long_one():
    document = people_doc()
    people = addition.nearby_people(document, 2)
    assert [name for name, _ in people] == ["Diane Derzis", "Reeves"]
    assert (
        addition.with_name("Add that she resigned", "Diane Derzis")
        == "Add that Diane Derzis resigned"
    )
    assert addition.with_name("Add that it failed", "x") is None


def test_a_pronoun_with_no_person_in_the_text_asks_instead_of_guessing():
    previews, status, note = addition.plan(doc(), "Add that she resigned", writer, Embedder())
    assert previews == [] and status == "needs_arguments" and "say who" in note


def test_the_model_judges_a_repeat_and_a_contradiction_among_the_closest_sentences():
    def judging(verdict):
        def write(system, user, max_new_tokens=None, shots=()):
            return verdict if "First:" in user else "The cat is black."

        return write

    document = doc()
    texts = {}
    for verdict, word in (("SAME", "already says"), ("OPPOSITE", "the opposite")):
        previews, status, note = addition.plan(
            document, "Add that the cat is black", judging(verdict), Embedder()
        )
        assert status == "needs_choice" and word in note, (verdict, note)
    _, status, _ = addition.plan(document, "Add that the cat is black", judging("NEW"), Embedder())
    assert status == "ready"
