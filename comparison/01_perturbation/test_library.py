"""Tests of the TGF library layer (formats, relation markers, api). Run: venv/bin/python -m pytest -q comparison"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from evaluation.tgf.formats import PROFILES, detect_format  # noqa: E402
from evaluation.tgf.relmarkers import graph_relations, relation_table, wilson  # noqa: E402

UMR = "(s1c / consider-01\n    :ARG0 (s1p / person :refer-person 1st :refer-number singular)\n    :aspect state\n    :modal-strength full-affirmative)"
AMR = '(c / cause-01 :ARG0 (r / rain-01) :ARG1 (w / wet-01 :ARG1 (g / ground)) :wiki "-")'


def test_detect_umr_amr_unknown():
    assert detect_format([UMR] * 10)[0] == "umr"
    assert detect_format([AMR] * 10)[0] == "amr"
    assert detect_format(["not a graph at all((("] * 10)[0] == "unknown"
    assert detect_format([])[0] == "unknown"


def test_relation_forms_follow_the_profile():
    edge = "(a / go-01 :ARG0 (p / person) :cause (r / rain-01))"
    concept = "(a / go-01 :ARG0 (p / person) :ARG1-of (c / cause-01 :ARG0 (r / rain-01)))"
    assert graph_relations(edge, PROFILES["umr"])["cause"] == 1
    assert graph_relations(concept, PROFILES["umr"])["cause"] == 0       # UMR profile reads edges only
    assert graph_relations(concept, PROFILES["amr"])["cause"] == 1       # AMR profile also reads the concept
    assert graph_relations(concept, PROFILES["penman"])["cause"] == 1


def test_relation_table_and_wilson():
    rows = [{"text": "He left because it rained.", "graph": "(l / leave-01 :ARG0 (h / he) :cause (r / rain-01))"},
            {"text": "He left because it rained.", "graph": "(l / leave-01 :ARG0 (h / he) :purpose (r / rain-01))"}]
    t = relation_table(rows, "umr")
    assert t["cause"]["cues_in_text"] == 2 and t["cause"]["matched"] == 1 and t["cause"]["recall"] == 0.5
    lo, hi = wilson(1, 2)
    assert 0 < lo < 0.5 < hi < 1
    assert wilson(0, 0) is None
