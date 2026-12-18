"""Tests of evaluation/tgf/numbers.py (rules 3.0): normaliser, named exclusions, graph side, matching, audit. No model needed.

    venv/bin/python -m pytest -q comparison/01_perturbation/test_numbers.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from evaluation.tgf import numbers as N  # noqa: E402


def vals(text, required_only=False):
    return [(m.value) for m in N.extract(text) if not required_only or m.rule is None]


def rules(text):
    return {m.token: m.rule for m in N.extract(text)}


def test_normaliser_value_forms():
    assert vals("He paid 1,000 for 1.5 million shares.") == ["1000", "1500000"]
    assert vals("fifty percent, 50% and 50 per cent") == ["50", "50", "50"]
    assert vals("at 8:40 and 9 p.m. and 7.30pm") == ["T08:40", "T21:00", "T19:30"]
    assert vals("in 1954-55") == ["1954", "1955"]
    assert vals("twenty-one cats and one hundred and five dogs") == ["21", "105"]
    assert vals("it was -5 degrees") == ["-5"]
    assert vals("a couple of dogs") == ["2"]


def test_scale_distributes_over_a_range():
    m = N.extract("three or four hundred billion people")
    assert [x.value for x in m] == ["300000000000", "400000000000"]
    assert "400" in m[1].alts and "3" in m[0].alts          # a graph may keep :quant 400 :scale billion
    assert [x.value for x in N.extract("10 to 15 million")] == ["10000000", "15000000"]
    assert [x.value for x in N.extract("twenty hundred one")] == ["2001"]


def test_named_exclusions_fire():
    assert rules("that one person")["one"] == "one_as_determiner"
    assert rules("no one cares")["one"] == "one_as_determiner"
    assert rules("They saw one another")["one"] == "one_as_determiner"
    assert rules("a six-sided die")["six"] == "compound_modifier"
    assert rules("a 150-year-old tree")["150"] == "compound_modifier"
    assert rules("See Section 4.1")["4.1"] == "section_or_list_marker"
    assert rules("1.1 Circle: a shape")["1.1"] == "section_or_list_marker"
    assert rules("as in Group 5")["5"] in ("inside_name", "section_or_list_marker")
    assert rules("Smith et al. 2019 showed")["2019"] == "inside_citation"
    assert rules("see [3, 4]")["3"] == "inside_citation"
    assert rules("T2K and COVID-19")["T2K"] == "inside_name"
    assert rules("dozens of people")["dozens"] == "lexical_number"
    assert rules("in the 1990s")["1990s"] == "decade"


def test_real_quantities_stay_required():
    assert rules("She took one step, then another.")["one"] == "one_ambiguous"      # bare "one" is optional by policy
    assert rules("It lasted one year.")["one"] is None                                # next to a measure word it is required
    assert rules("Only one survived.")["one"] is None                                 # after a quantity modifier too
    assert rules("He bought 3 apples in 2019.")["3"] is None
    assert rules("He bought 3 apples in 2019.")["2019"] is None
    assert rules("Over 40 percent of voters")["40 percent"] is None


def test_graph_side_normalises_like_the_text():
    g = '(s / sell-01 :ARG1 (m / monetary-quantity :quant 1500000 :unit (d / dollar)) :time (d2 / date-entity :year 2019 :time "21:00") :ARG2 (p / percentage-entity :value 50) :aspect state)'
    assert sorted(map(str, N.graph_values(g))) == ["1500000", "2019", "50", "T21:00"]


def test_name_operands_are_optional_on_the_graph_side():
    g = '(g / group :name (n / name :op1 "Group" :op2 "5") :quant 3)'
    gv = N.anchors_graph(g)
    assert [str(x) for x in gv] == ["3"] and [str(x) for x in gv.optional] == ["5"]


def test_match_counts_follow_the_convention():
    tm = N.anchors_text("In 2019, 3 of the 150-year-old trees fell.")
    gv = N.anchors_graph('(f / fall-01 :ARG1 (t / tree :quant 3) :time (d / date-entity :year 2019))')
    t, g = len(tm), len(gv)
    r, s = N.match(tm, gv)
    assert (t, r, g, s) == (2, 2, 2, 2)                      # 150-year-old is optional and absent: no penalty
    gv2 = N.anchors_graph('(f / fall-01 :ARG1 (t / tree :quant 3 :age (t2 / temporal-quantity :quant 150 :unit (y / year))) :time (d / date-entity :year 2019))')
    r2, s2 = N.match(tm, gv2)
    assert (len(tm), r2, len(gv2), s2) == (2, 2, 3, 3)       # optional mention matched: its graph value is supported


def test_audit_reports_a_reason_per_mention():
    rows = N.audit("He has 5 cats and one day he left.", '(h / have-03 :ARG0 (h2 / he) :ARG1 (c / cat :quant 4))')
    by = {r["token"]: r["verdict"] for r in rows}
    assert by["5"] == "missing" and by["one"] == "excluded(one_as_determiner)"


def test_audit_alignment_is_evidence_not_score():
    text = "He has 5 cats."
    g = '(h / have-03 :ARG0 (h2 / he) :ARG1 (c / cat :quant 4))'
    plain = N.audit(text, g)
    aligned = N.audit(text, g, words=["He", "has", "5", "cats", "."], alignment={"c": [3, 4]})
    assert plain[0]["verdict"] == "missing"
    assert aligned[0]["verdict"] == "covered_by_alignment" and aligned[0]["aligned"][0]["value"] == "4"


def test_round2_rules_from_the_first_hand_labelled_sample():
    assert rules("call 919-856-7044 now")["919-856-7044"] == "phone_or_id"
    assert rules("at 2:00 a.m. PST (UTC+5)")["UTC+5"] == "timezone_offset"
    assert rules("lost 4-1 at home")["4-1"] == "range_or_score"
    assert rules("a defeat (3-0) and a win")["3-0"] == "range_or_score"
    assert rules("the dorsal spot (2:8-20) says")["2:8-20"] == "scripture_or_ratio"
    assert rules("about 24 to 30 inches (60 to 75 cm) of snow")["60"] == "parenthetical_conversion"
    assert rules("a record at number one")["one"] == "section_or_list_marker"
    assert rules("on channel 4 today")["4"] == "section_or_list_marker"
    assert rules("Experiments ( 3 ) presents")["3"] == "section_or_list_marker"
    assert rules("Hill v. McDonough, 547 U.S. 573 (2006)")["547"] == "inside_citation"
    assert rules("the two with all the instruments")["two"] == "anaphoric_number"
    assert rules("between you two")["two"] == "anaphoric_number"
    assert rules("in a moment or two")["two"] == "vague_quantity"
    assert rules("shrunk to zero")["zero"] == "zero_ambiguous"
    assert rules("the 70's were fun")["70's"] == "decade"
    assert rules("lots (e.g., 20x30) here")["20"] == "dimensions"


def test_period_years_and_other_ranges():
    assert vals("(1739-1798)") == ["1739", "1798"] and rules("(1739-1798)")["1739-1798"] is None
    assert vals("1995-2024") == ["1995", "2024"]
    assert rules("1119-1121 Elmwood")["1119-1121"] == "range_or_score"          # not a period: an address range


def test_three_and_a_half():
    assert vals("is three and a half years older") == ["3.5"]


def test_round3_rules_from_the_second_hand_labelled_sample():
    assert rules("they become a couple but")["a couple"] == "lexical_number"
    assert rules("at a couple of conventions")["a couple of"] is None
    assert rules("chapters 3 to 9:19 here")["9:19"] == "scripture_or_ratio"
    assert rules("( Sections 2 and 5 )")["5"] == "section_or_list_marker"
    assert rules("(§ 2.1, Table 1 )")["2.1"] == "section_or_list_marker"
    assert rules("see MacDonald, 2001b, we")["2001b"] == "inside_name"
    assert vals("won 53,7% of votes") == ["53.7"]
    m = N.extract("two dozen people")[0]
    assert m.value == "24" and "2" in m.alts
    assert rules("Proano and Lojak (2020) examined")["2020"] == "inside_citation"
    assert rules("91 metres/100 yards")["100"] == "parenthetical_conversion"
    assert rules("got[ten] worse")["ten"] == "bracketed_fragment"
    assert rules("0.903 (±0.033) for")["0.033"] == "plus_minus"
    assert [m.rule for m in N.extract("From 1804 on, between 1804 and 1853")] == [None, "repeated_value", None]
    assert vals("on 33 1/3 rpm") == ["33.333333"]


def test_round4_support_side_and_remaining_rules():
    assert vals("begins at 1800 UTC") == ["T18:00"]
    assert vals("With 2:47 left") == ["2", "47"]                                  # a game clock: minutes and seconds
    assert [(m.value, m.rule) for m in N.extract("Section IV")] == [("4", "ordinal_or_fraction")]
    assert [m.value for m in N.extract("the 1960s")] == ["1960", "1969"]
    assert vals("63M parameters") == ["63000000"] and "63" in N.extract("63M parameters")[0].alts
    assert "0.67" in N.extract("two thirds")[0].alts
    assert rules("He did both, once")["both"] == "implicit_number" and rules("He did both, once")["once"] == "implicit_number"
    assert rules("every week")["every week"] == "implicit_number"
    assert rules("KTXC (104.7 FM)")["104.7"] == "inside_name"
    assert rules("call 911 now")["911"] == "phone_or_id"
    assert rules("replacing x+6")["6"] == "math_notation"
    assert rules("a few dozen samples")["dozen"] == "vague_quantity"
    assert rules("just one example")["one"] == "one_as_determiner"
    assert vals("(21 August 1933 - 27 December 2004)") == ["21", "1933", "27", "2004"]   # a spaced hyphen is not a range
    # an optional implicit number supports a graph value but never counts as a miss
    tm = N.anchors_text("He did it twice.")
    gv = N.anchors_graph("(d / do-02 :ARG0 (h / he) :quant 2)")
    assert N.match(tm, gv) == (0, 1) and len(tm) == 0


def test_round4b_support_side_fixes():
    assert rules("a second yellow card")["second"] == "ordinal_or_fraction"            # not "a second" the time unit
    assert [m.value for m in N.extract("batted .241/.347")] == ["0.241", "0.347"]
    assert sorted(m.value for m in N.extract("started 7/10 favourite")) == ["0.7", "10", "7"]
    assert [m.value for m in N.extract("(2/4/1867)")] == ["2", "4", "1867"]
    assert N.extract("for a year and a half")[0].value == "1.5"
    assert "0.6667" in N.extract("two-thirds")[0].alts


def test_tokenised_text_gets_the_same_rules_as_natural_text():
    assert rules("The 30 - day simple yield fell to 8.19 % from 8.22 % .")["30"] == "compound_modifier"
    assert N.detokenize("Hello world") == "Hello world"                              # natural text is untouched
    assert rules("would be no recognition : · 1 . There would be no transfer")["1"] == "section_or_list_marker"
    assert rules("this is a 2d build again")["2d"] == "inside_name"


def test_rules_31_split_quantities_from_everything_temporal():
    cats = {m.token: m.cat for m in N.extract_all("On Monday, 5 March 2019 at 8:40 a.m. he waited three weeks for 5,000 dollars.")}
    assert cats["Monday"] == cats["5"] == cats["March"] == cats["2019"] == cats["8:40 a.m."] == cats["three"] == "TIME"
    assert cats["5,000"] == "NUM"
    assert [m.value for m in N.extract_all("In May 2020 she left.") if m.kind == "month"] == ["M:5"]
    assert not [m for m in N.extract_all("May I go? We march on.") if m.kind == "month"]            # verbs are not months
    assert N.extract_all("1,500 people came")[0].cat == "NUM"                                    # a count that looks like a year
    g = '(m / meet-03 :time (d / date-entity :weekday (w / monday) :day 5 :month 3 :year 2019) :duration (t / temporal-quantity :quant 3 :unit (u / week)) :quant 7)'
    gv = {str(x): x.cat for x in N.graph_values(g, temporal=True)}
    assert gv == {"5": "TIME", "M:3": "TIME", "2019": "TIME", "3": "TIME", "7": "NUM", "W:monday": "TIME"}


def test_rules_31_match_by_category():
    text = "On Monday 5 March he waited three weeks for 7 apples."
    g = '(m / meet-03 :time (d / date-entity :weekday (w / monday) :day 5 :month 3) :duration (t / temporal-quantity :quant 3 :unit (u / week)) :quant 7)'
    for cat, want in (("TIME", (4, 4, 4, 4)), ("NUM", (1, 1, 1, 1))):
        tm, gv = N.anchors_text(text, cat), N.anchors_graph(g, cat)
        r, s = N.match(tm, gv)
        assert (len(tm), r, len(gv), s) == want
