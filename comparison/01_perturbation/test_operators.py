"""venv/bin/python -m pytest comparison/01_perturbation -q  (no models needed)"""

import random
import sys
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "comparison/00_common"))
sys.path.insert(0, str(HERE))
import operators as O  # noqa: E402
import stats  # noqa: E402

G = ('(s1s / say-01\n    :ARG0 (s1p / person\n        :name (s1n / name :op1 "Ann"))\n'
     '    :ARG1 (s1b / buy-01\n        :ARG0 s1p\n        :ARG1 (s1a / apple :quant 3)\n'
     '        :polarity -\n        :aspect performance\n        :modal-strength full-negative))')
POOL = ["go-02", "eat-01", "buy-01"]


def run(op, graph=G, seed=0):
    return O.apply(graph, op, random.Random(seed), POOL)


def triples(graph):
    return set(penman.decode(graph, model=NOOP).triples)


def test_every_operator_returns_a_decodable_graph():
    for op in O.OPERATORS:
        out = run(op)
        assert out is not None, op
        penman.decode(out, model=NOOP)


def test_visible_operators_change_the_intended_anchor():
    assert '"Ann"' not in run("NAME-del") and "name" not in run("NAME-del")
    assert '"Zzzqx"' in run("NAME-chg") and '"Ann"' not in run("NAME-chg")
    assert ":quant 10" in run("NUM-chg") and ":quant" not in run("NUM-del")
    assert ":polarity" not in run("NEG-drop")
    assert run("NEG-add") is not None and run("NEG-add").count(":polarity -") == 2
    assert "say-01" not in run("SAY-del") and run("SAY-add").count("say-01") == 2
    assert "zorble-01" in run("INS-EVT") and ":quant 977" in run("INS-NUM") and '"Zzzqx"' in run("INS-NAME")


def test_operators_without_a_target_say_so():
    plain = "(s1d / dog)"
    for op in ("NAME-del", "NUM-chg", "NEG-drop", "EVT-rep", "SAY-del", "ROLE-swap", "ASPECT-chg"):
        assert run(op, plain) is None, op


def test_blind_operators_do_not_touch_tgf_anchors():
    from evaluation.tgf import metric as T
    base = T.graph_anchors(G)
    for op in ("ROLE-swap", "ASPECT-chg", "MODAL-chg", "REWIRE", "RENAME-vars", "REORDER"):
        out = run(op)
        assert out is not None and T.graph_anchors(out) == base, op


def test_invariance_controls_keep_the_graph_isomorphic_for_smatch():
    sys.path.insert(0, str(HERE.parents[1] / "training"))
    from umr_training import metrics
    for op in ("RENAME-vars", "REORDER"):
        out = run(op)
        assert metrics.smatch_corpus([out], [G])["f1"] == 1.0, op


def test_same_seed_same_damage():
    assert run("EVT-rep", seed=3) == run("EVT-rep", seed=3)


def test_spearman():
    assert stats.spearman([1, 2, 3, 4], [0.1, 0.2, 0.3, 0.9]) == 1.0
    assert stats.spearman([1, 2, 3, 4], [0, 0, 0, 0]) is None


def test_tgf_is_defined_when_a_category_has_no_anchors():
    from evaluation.tgf import metric as T
    cnt = {c: [10, 8, 10, 8] for c in T.CATS}
    cnt["SAY"] = [0, 0, 0, 0]
    w, _ = T.weights_from([cnt])                       # used to raise ValueError (log 0)
    assert abs(sum(w.values()) - 1.0) < 1e-9
    assert 0.0 <= T.tgf_only({c: [5, 0, 5, 0] for c in T.CATS}, w) <= 1.0
    assert T.tgf_only({c: [0, 0, 0, 0] for c in T.CATS}, w) == 1.0   # nothing to find, nothing invented


def test_wordlist_graphs_decode_and_carry_the_anchors():
    import wordlist
    from evaluation.tgf import metric as T
    a = {"NAME": ["Ann Lee"], "NUM": ["3"], "NEG": ["not"], "EVT": ["buy", "say"], "SAY": ["say"]}
    g = wordlist.oracle(a)
    got = T.graph_anchors(g)
    assert got["NAME"] == ["Ann Lee"] and got["NUM"] == ["3"] and got["NEG"] == ["-"]
    assert got["EVT"] == ["buy-01", "say-01"] and got["SAY"] == ["say-01"]
    assert wordlist.oracle({c: [] for c in T.CATS}) == "(a / and\n    :op1 (t / thing))"


def test_number_rules_1_1_graph_side():
    from evaluation.tgf import metric as T
    g = "(a / date-entity :month 9 :year 2001 :value 4)\n"
    T.set_rules("1.0")
    old = T.graph_anchors("(d / date-entity :month 9 :year 2001)")["NUM"]
    T.set_rules("1.1")
    new = T.graph_anchors("(d / date-entity :month 9 :year 2001)")["NUM"]
    ordv = T.graph_anchors("(o / ordinal-entity :value 1)")["NUM"]
    T.set_rules("1.0")
    assert old == ["9", "2001"] and new == ["2001"] and ordv == []


def test_self_adapting_weights():
    """01f: absent categories drop out and the rest are renormalised; per-sentence TGF is defined only when something can be judged."""
    from evaluation.tgf import metric as T
    w = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
    zero = {c: [0, 0, 0, 0] for c in T.CATS}
    # only an event: TGF equals the event F (here 2*1*0.5/1.5)
    one = dict(zero, EVT=[2, 1, 2, 1])
    assert abs(T.sentence_tgf(one, w) - 0.5) < 1e-6
    # nothing to judge on either side: undefined at sentence level
    assert T.sentence_tgf(zero, w) is None
    # invented negation on a sentence with a verb: defined and low, not undefined
    inv = dict(zero, EVT=[1, 1, 1, 1], NEG=[0, 0, 1, 0])
    v = T.sentence_tgf(inv, w)
    assert v is not None and v < 0.01
    # everything present: weights untouched (same object)
    full = {c: [1, 1, 1, 1] for c in T.CATS}
    assert T.adapted_weights(full, w)[0] is w
    # a zero-weight category (SAY) being absent changes nothing
    no_say = dict(full, SAY=[0, 0, 0, 0])
    assert T.adapted_weights(no_say, w)[0] is w
