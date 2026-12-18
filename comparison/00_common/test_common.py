"""Tests of 00_common: venv/bin/python -m pytest comparison/00_common -q"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bootstrap  # noqa: E402
import leakage  # noqa: E402
import mapping  # noqa: E402
import sets  # noqa: E402


def test_mapping_drops_wiki_and_maps_possessor():
    g = '(a / person\n    :name (n / name :op1 "Ann")\n    :wiki "Ann_Smith"\n    :possessor (b / book))'
    out = mapping.to_ours(g)
    assert ":wiki" not in out and ":poss " in out and ":possessor" not in out
    assert mapping.to_ours('(a / b :wiki -)') == "(a / b)"


def test_mapping_is_idempotent():
    g = "(a / b :possessor (c / d))"
    assert mapping.to_ours(mapping.to_ours(g)) == mapping.to_ours(g)


def test_test_set_sizes_and_documents():
    assert len(sets.t_ours()) == 311 and len(sets.documents(sets.t_ours())) == 18
    assert len(sets.t_release()) == 61


def test_leakage_normalisation():
    assert leakage.normalise("It's  Fine, OK.") == leakage.normalise("it s fine ok")


def test_paired_ci_excludes_zero_for_a_constant_gain():
    a = [1.0] * 40
    b = [0.5] * 40
    docs = [i // 4 for i in range(40)]
    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    point, lo, hi = bootstrap.paired_ci(a, b, docs, mean, draws=200)
    assert point == 0.5 and lo == 0.5 and hi == 0.5
