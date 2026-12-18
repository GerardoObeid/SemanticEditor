"""Deterministic quantity matching for TGF (rules 3.0): no model, no parser, only regular expressions and a number-word grammar.

What it does
  1. `extract(text)`   finds every number mention in plain text and normalises its value
                       (1,000 / 1.5 million / three or four hundred billion / 50% / 8:40 / 9 p.m. / 1954-55 / twenty-one ...).
  2. `graph_values(g)` reads the numeric attribute values of a PENMAN graph and normalises them the same way.
  3. `match(...)`      compares both multisets. A text mention is *required* unless a NAMED rule excludes it
                       (`one_as_determiner`, `compound_modifier`, `section_or_list_marker`, `inside_name`,
                       `inside_citation`, `lexical_number`, `decade`, `ordinal_or_fraction`). An excluded mention is never
                       a miss, but if the graph holds its value it is matched, so that value is not counted against support.
  4. `audit(...)`      says, for every mention of a sentence, WHY it counts or not (`covered_by_value`, `excluded(rule)`,
                       `covered_by_alignment`, `missing`). Alignments are used here ONLY, never in the score, so a dataset
                       without alignments (a parser output, AMR, plain PENMAN) is scored on the same footing.

Counts follow the TGF convention: t = required mentions, r = required mentions matched, g = required graph values,
s = required graph values matched by a required or an optional mention.
"""
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

import penman
from penman.models.noop import model as NOOP

# ------------------------------------------------------------------ vocabulary
UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
    "eighteen nineteen".split())}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
SCALES = {"thousand": 10 ** 3, "million": 10 ** 6, "billion": 10 ** 9, "trillion": 10 ** 12}
BIG = {**SCALES, "hundred": 100}
ORD_UNITS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
             "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
             "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
             "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "seventieth": 70, "eightieth": 80, "ninetieth": 90,
             "hundredth": 100, "thousandth": 1000}
FRACTION_DEN = {"half": 2, "halves": 2, "third": 3, "thirds": 3, "quarter": 4, "quarters": 4, "fourth": 4, "fourths": 4,
                "fifth": 5, "fifths": 5, "sixth": 6, "sixths": 6, "seventh": 7, "sevenths": 7, "eighth": 8, "eighths": 8,
                "ninth": 9, "ninths": 9, "tenth": 10, "tenths": 10}
UNICODE_FRAC = {"½": "0.5", "¼": "0.25", "¾": "0.75", "⅓": "0.333333", "⅔": "0.666667"}
MONTHS = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november",
          "december", "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec"}
WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
UNIT_SUFFIX = {"km", "kg", "mg", "cm", "mm", "m", "g", "s", "ms", "hz", "khz", "mhz", "ghz", "gb", "mb", "kb", "tb", "k", "b",
               "bn", "x", "px", "ft", "lb", "lbs", "mph", "kmh", "c", "f", "y", "yr", "d", "h", "min", "v", "w", "kw", "ml",
               "l", "oz", "mi", "in", "pt", "pp", "st", "nd", "rd", "th"}
UNIT_SUFFIX_CI = {"hz", "khz", "mhz", "ghz", "gb", "mb", "kb", "tb", "mph", "km", "kg", "mg", "cm", "mm", "st", "nd", "rd", "th", "ms", "lbs"}
MARKER_WORDS = {"section", "sections", "sec", "fig", "figs", "figure", "figures", "eq", "eqs", "equation", "equations",
                "table", "tables", "chapter", "chapters", "ch", "appendix", "page", "pages", "pp", "p", "theorem", "lemma",
                "algorithm", "listing", "step", "steps", "stage", "stages", "phase", "line", "lines", "row", "rows",
                "column", "columns", "item", "items", "reference", "ref", "example", "exercise", "problem", "part", "unit",
                "volume", "vol", "issue", "article", "clause", "rule", "version", "level", "grade", "class", "group",
                "number", "channel", "route", "highway", "interstate", "flight", "room", "suite", "gate", "track", "bus", "platform"}
FUNCTION_CAPS = {"the", "a", "an", "in", "on", "at", "by", "for", "from", "to", "of", "with", "and", "but", "or", "if", "when",
                 "after", "before", "during", "since", "until", "about", "over", "under", "between", "around",
                 "approximately", "than", "as", "is", "was", "are", "were", "it", "its", "this", "that", "these", "those"}
DET = {"the", "that", "this", "these", "those", "which", "whichever", "no", "any", "each", "every", "another", "such", "a", "an",
       "what", "whose", "some", "other", "either", "neither"}
ONE_AFTER = {"another", "day", "night", "morning", "evening", "afternoon", "who", "whom", "whose", "else", "of", "more",
             "other", "can", "could", "should", "must", "may", "might", "would", "cannot", "ought", "needs", "need",
             "does", "did"}

# ------------------------------------------------------------------ number-word grammar
_ONES_TENS = set(UNITS) | set(TENS)
_ALL_WORDS = _ONES_TENS | set(BIG) | {"dozen"}
_W = "|".join(sorted(_ALL_WORDS, key=len, reverse=True))
_ORD_W = "|".join(sorted(ORD_UNITS, key=len, reverse=True))
_FR_W = "|".join(sorted(FRACTION_DEN, key=len, reverse=True))
_SC_W = "|".join(sorted(SCALES, key=len, reverse=True))

PHRASE = r"(?:%s)(?:(?:[\s-]+(?:and[\s]+)?)(?:%s))*" % (_W, _W)
PATTERN = re.compile(r"""
    (?P<tz>\b(?:UTC|GMT)\s?[+\u2212-]\s?\d{1,2}(?::\d{2})?)
  | (?P<phone>(?<![\w.])(?:\+?\d{1,2}[-. ])?\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}(?![\w]))
  | (?P<verse>(?<![\w.:])\d{1,3}:(?:\d(?!\d)|\d{3,})(?:[-\u2013,]\d+)*)
  | (?P<clock>(?<![\w.:])\d{1,2}:\d{2}(?::\d{2})?(?:\s?[ap]\.?m\b\.?)?)
  | (?P<milt>(?<![\w.:])(?:[01]\d|2[0-3])[.:]?[0-5]\d(?=\s?(?:UTC|GMT|local\s+time|hours|hrs)\b))
  | (?P<ampm>(?<![\w.:])\d{1,2}(?:[.]\d{2})?\s?(?:[ap]\.m\.|[ap]m\b))
  | (?P<datenum>(?<![\w./])\d{1,4}/\d{1,2}/\d{2,4}(?![\w/]))
  | (?P<mixed>(?<![\w./])\d+\s\d/\d+(?![\w/]))
  | (?P<frac>(?<![\w./])\d+/\d+(?![\w/]))
  | (?P<yrange>(?<![\w.-])(?:1[5-9]|20)\d{2}(?:[-\u2013](?:\d{4}|\d{2})|\s[-\u2013]\s\d{4})(?![\w-]))
  | (?P<dims>(?<![\w.])\d+(?:\.\d+)?\s?[x\u00d7]\s?\d+(?:\.\d+)?(?![\w]))
  | (?P<drange>(?<![\w.:-])\d+(?:\.\d+)?[-\u2013]\d+(?:\.\d+)?(?![\w:-]))
  | (?P<decade>(?<![\w.'])(?:(?:1[0-9]|20)\d0|\d0)'?s\b)
  | (?P<ordd>(?<![\w.])\d+(?:st|nd|rd|th)\b)
  | (?P<alnum>\b[A-Za-z]{1,10}-?\d+(?:[-/]\d+)*[A-Za-z0-9]*\b|\b\d+[A-Za-z]+\d+[A-Za-z0-9]*\b)
  | (?P<dsuf>(?<![\w.])\d+(?:[.,]\d+)*[A-Za-z]+\b)
  | (?P<digits>(?<![\w.])\d+,\d{1,2}(?=\s?%%)|(?<![\w.])[-\u2212]?\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d])|(?<![\w.])[-\u2212]?\d+(?:\.\d+)?)
  | (?P<ufrac>[\u00bd\u00bc\u00be\u2153\u2154])
  | (?P<lex>\b(?:dozens|hundreds|thousands|millions|billions|trillions)\b)
  | (?P<couple>\b[Aa]\s+couple(?:\s+of)?\b)
  | (?P<halfa>\b[Hh]alf\s+an?\s+(?:hundred|%s)\b)
  | (?P<ordw>\b(?:(?:%s)[-\s])?(?:%s)\b)
  | (?P<phrase>\b%s\b)
  | (?P<fracw>\b(?:half|halves)\b)
  | (?P<roman>\b(?:section|chapter|part|volume|appendix|table|figure|fig|step|phase|stage|act|book|level|type|class|world\s+war)\s+(?-i:[IVXL]{1,6})\b)
  | (?P<ldot>(?<![\w.])\.\d+(?![\d.]))
  | (?P<implhalf>\b(?:a|an)\s+(?:year|month|week|day|hour|decade|century|mile|inch|foot)\s+and\s+a\s+half\b)
  | (?P<impl>\b(?:both|either|once|twice|thrice|single|daily|weekly|monthly|yearly|hourly|annually|(?:a|an|every|each|per)\s+(?:single\s+)?(?:year|month|week|day|night|hour|minute|decade|century|time|mile|inch|foot|pound|gallon|bowl|cup|spoonful|glass|set))\b)
""" % (_SC_W, "|".join(TENS), _ORD_W, PHRASE), re.X | re.I)

RULES = ("one_as_determiner", "one_ambiguous", "zero_ambiguous", "compound_modifier", "section_or_list_marker", "inside_name",
         "inside_citation", "lexical_number", "decade", "ordinal_or_fraction", "range_or_score", "dimensions", "phone_or_id",
         "scripture_or_ratio", "timezone_offset", "parenthetical_conversion", "anaphoric_number", "vague_quantity", "plus_minus",
         "bracketed_fragment", "repeated_value", "math_notation", "implicit_number", "leading_dot_decimal")


class Mention(str):
    """A normalised value (str) that also knows where it came from. `alts` are other acceptable values (the unscaled
    mantissa, for a graph that keeps `:quant 1.5 :scale million`)."""

    def __new__(cls, value, start=0, end=0, token="", kind="cardinal", alts=(), rule=None):
        o = str.__new__(cls, "" if value is None else value)
        o.value, o.start, o.end, o.token, o.kind, o.alts, o.rule = value, start, end, token, kind, tuple(alts), rule
        o.lead = None          # the number before its scale word ("four" in "four hundred billion"), used to scale a range partner
        return o

    def to_dict(self):
        return {"token": self.token, "value": self.value, "char_start": self.start, "char_end": self.end,
                "kind": self.kind, "rule": self.rule, "alts": list(self.alts)}


def canon(x):
    """Canonical text of a number: '1,000' -> '1000', '2.50' -> '2.5', '-0' -> '0'. None if not a number."""
    try:
        d = Decimal(str(x).replace(",", "").replace("−", "-").strip())
    except InvalidOperation:
        return None
    if not d.is_finite():
        return None
    if d == d.to_integral_value():
        return str(int(d))
    return format(d.quantize(Decimal("0.000001")).normalize(), "f")


def frac_alts(x):
    """Other spellings of a fraction value: rounded and truncated to 2 and 3 decimals (0.666667 -> 0.67, 0.666, 0.66)."""
    d = Decimal(x)
    out = [canon(d.quantize(Decimal("0.01"))), canon(d.quantize(Decimal("0.001"))), canon(d.quantize(Decimal("0.0001"))), canon(d.quantize(Decimal("0.01"), rounding="ROUND_DOWN")),
           canon(d.quantize(Decimal("0.001"), rounding="ROUND_DOWN"))]
    return tuple(dict.fromkeys(o for o in out if o and o != canon(d)))


ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50}
IMPLICIT = {"both": "2", "either": "2", "once": "1", "twice": "2", "thrice": "3", "single": "1"}


def roman_value(t):
    tot = 0
    for a, b in zip(t, t[1:] + " "):
        tot += -ROMAN[a] if b != " " and ROMAN[a] < ROMAN[b] else ROMAN[a]
    return tot


def clock(h, m, ap=None):
    h, m = int(h), int(m or 0)
    if ap:
        h = (h % 12) + (12 if ap.lower().startswith("p") else 0)
    return "T%02d:%02d" % (h, m) if h < 24 and m < 60 else None


def parse_words(words):
    """Value of a list of number words (already lowercased), or None. 'one hundred and five' -> 105."""
    total = cur = 0
    prev = None
    for w in words:
        if w == "and":
            if prev not in BIG:
                return None
            continue
        if w in UNITS or w in TENS:
            v = UNITS.get(w, TENS.get(w))
            if prev in UNITS and v < 10 or (prev in TENS and v >= 10) or (prev in UNITS and v >= 10):
                return None
            cur += v
        elif w == "hundred":
            cur = (cur or 1) * 100
        elif w in SCALES:
            total += (cur or 1) * SCALES[w]
            cur = 0
        elif w == "dozen":
            cur = (cur or 1) * 12
        else:
            return None
        prev = w
    return total + cur


def split_phrase(words):
    """Greedy split of a run of number words into separate numbers ('two three' -> [two],[three])."""
    out, cur = [], []
    for w in words:
        if cur and parse_words(cur + [w]) is None and not (w == "and"):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def _mantissa_words(words):
    k = next((i for i, w in enumerate(words) if w in SCALES or w == "dozen"), len(words))
    return [w for w in words[:k] if w != "and"] or None


# ------------------------------------------------------------------ text side
def _prev_token(text, start):
    m = re.search(r"(\S+)\s+$", text[:start])
    return m.group(1) if m else None


def _next_word(text, end):
    m = re.match(r"\s+([A-Za-z][A-Za-z'\-]*)", text[end:])
    return m.group(1) if m else None


MEASURE_AFTER = {"year", "years", "month", "months", "week", "weeks", "hour", "hours", "minute", "minutes", "second", "seconds",
                 "mile", "miles", "kilometer", "kilometers", "kilometre", "kilometres", "meter", "meters", "metre", "metres",
                 "foot", "feet", "inch", "inches", "pound", "pounds", "dollar", "dollars", "euro", "euros", "cent", "cents",
                 "percent", "point", "points", "degree", "degrees", "gram", "grams", "kilogram", "kilograms", "liter", "liters",
                 "gallon", "gallons", "acre", "acres", "hundred", "thousand", "million", "billion", "percentage"}
QMOD_BEFORE = {"only", "just", "exactly", "precisely", "merely", "nearly", "almost", "about", "around", "approximately", "least",
               "most", "than", "over", "under", "roughly", "single"}
ANAPH_NEXT = {"with", "of", "and", "to", "in", "on", "for", "from", "are", "were", "have", "had", "has", "is", "was", "will",
              "can", "could", "would", "who", "that", "which", "as", "by", "but", "or", "together", "apart", "became", "become", "also",
              "then", "still", "now", "do", "did", "may", "might", "must", "should", "shall", "got", "get", "made", "make", "took", "take"}
ANAPH_PREV = {"you", "we", "us", "them", "they", "these", "those", "both"}


def _enclosing(text, pos, o, c):
    """Content of the innermost o...c group around `pos` (or None) and the index of its opener."""
    i = text.rfind(o, 0, pos)
    if i < 0 or c in text[i:pos]:
        return None, -1
    j = text.find(c, pos)
    return (text[i + 1:j] if j > 0 else None), i


def _rule(text, m):
    """Name of the rule that excludes mention `m`, or None. Rules are checked in this order; the first one that fires wins."""
    s, e, low = m.start, m.end, text[m.start:m.end].lower()
    before, after = text[:s], text[e:]
    prev = _prev_token(text, s)
    pw = re.sub(r"[^A-Za-z]", "", prev or "")
    p1 = pw.lower()
    nxt = (_next_word(text, e) or "").lower()
    # citations: [3], et al. 2019, (Smith, 2019), 547 U.S. 573
    inner, _ = _enclosing(text, s, "[", "]")
    if inner is not None and re.fullmatch(r"[\d,\s\u2013-]+", inner):
        return "inside_citation"
    if re.fullmatch(r"(?:1[5-9]|20)\d{2}", low) and re.search(r"[A-Z][A-Za-z\-]+\s*\(\s*$", before) and re.match(r"^[a-z]?\s*\)", after):
        return "inside_citation"
    if re.search(r"et\s+al\.?,?\s*\(?$", before) or re.search(r"\([^()]*[A-Z][A-Za-z.\-]+[^()]*,\s*$", before) \
            or re.match(r"^\s+(?:U\.S\.|F\.\d?d|S\.\s?Ct\.)", after) or re.search(r"(?:U\.S\.|F\.\d?d)\s+$", before):
        return "inside_citation"
    if m.kind == "couple":
        return None if low.endswith("of") else "lexical_number"
    if m.kind == "cardinal" and re.match(r"^\.\s+[A-Z]", after) and re.search(r"(?:^|[.:;\u00b7\u2022)])\s*$", before):
        return "section_or_list_marker"                # "1. There would be", "\u00b7 2. It would"
    if re.match(r"^\s?(?:AM|FM)\b", after) and m.kind == "cardinal":
        return "inside_name"                           # a radio frequency (104.7 FM, 1340 AM)
    if low == "911" and (p1 in ("call", "dial", "dialed", "dialing") or nxt in ("lines", "call", "calls", "emergency", "operator", "dispatcher")):
        return "phone_or_id"
    if m.kind == "cardinal" and (re.search(r"\b[a-z]\s?[+*/=\u2212-]\s?$", before) or re.match(r"^\s?[+*/=^][\sa-z(]", after) or re.match(r"^[\u00b2\u00b3]", after)):
        return "math_notation"
    if low == "dozen" and p1 in ("few", "several", "many", "some"):
        return "vague_quantity"
    if re.search(r"\u00b1\s*$", before):
        return "plus_minus"
    if re.search(r"[A-Za-z]\[$", before) or after.startswith("]") and re.search(r"\[$", before):
        return "bracketed_fragment"
    if re.search(r"[A-Za-z]/\s?$", before):
        return "parenthetical_conversion"               # "91 metres/100 yards"
    if re.search(r"[\u00a7\u00b6]\s*$", before) or re.match(r"^\([a-z]\)", after) \
            or re.search(r"\b(?:%s)s?\s+(?:[\d.]+\s*(?:,|and|&|to|-|\u2013)\s*)+$" % "|".join(sorted(MARKER_WORDS)), before, re.I):
        return "section_or_list_marker"
    # numbers in parentheses: a list of references, an equation number, a unit conversion
    inner, op = _enclosing(text, s, "(", ")")
    if inner is not None:
        if re.match(r"\s*(?:see|cf\.?|\u00a7)\b|\s*\u00a7", inner, re.I) and m.kind == "cardinal":
            return "section_or_list_marker"
        if re.fullmatch(r"[\d,.\s\u2013&;-]+", inner) and not re.fullmatch(r"\s*(?:1[5-9]|20)\d{2}\s*", inner) and len(inner.strip()) > 0 \
                and (m.kind != "cardinal" or not re.fullmatch(r"(?:1[5-9]|20)\d{2}", low)):
            return "section_or_list_marker"
        if re.match(r"\s*[~\u2248]?\s*\d[\d.,\s\u2013-]*(?:(?:to|or)\s+\d[\d.,]*\s*)?[A-Za-z\u00b0/%]+", inner) \
                and re.search(r"\d|%s" % "|".join(UNITS), text[max(0, op - 45):op], re.I):
            return "parenthetical_conversion"
    # section and list markers
    if s == len(text) - len(text.lstrip()) and (re.match(r"^\s*\(?\d+(?:\.\d+)*[.)]?\s+[A-Z]", text) or re.match(r"^\s*\d{4}\s*[\"\u201c]", text)):
        return "section_or_list_marker"
    if m.kind in ("cardinal", "ordinal") and (re.search(r"\bNo\.\s*$", before) or p1 in MARKER_WORDS):
        return "section_or_list_marker"
    if m.kind == "decade":
        return "decade"
    if m.kind in ("ordinal", "fraction"):
        return "ordinal_or_fraction"
    if m.kind == "lex":
        return "lexical_number"
    if m.kind == "alnum":
        return "inside_name"
    # compound modifier: six-sided, 150-year-old, 1-trees (hyphen straight after the number, a letter next)
    if re.match(r"^-[A-Za-z]", after) and m.kind in ("cardinal", "percent"):
        return "compound_modifier"
    # "one" and "zero" are ambiguous (determiner, pronoun, idiom): a quantity only next to a measure word or a quantity modifier
    if low in ("one", "zero") and m.kind == "cardinal":
        p2 = re.sub(r"[^A-Za-z]", "", (_prev_token(text, s - len(prev) - 1) or "")).lower() if prev else ""
        if low == "zero":
            return None if nxt in MEASURE_AFTER else "zero_ambiguous"
        if nxt in ("example", "point", "roof", "thing", "time", "way", "hand", "side", "reason", "word") or (p1 == "only" and p2 == "the"):
            return "one_as_determiner"
        if p1 in DET or (p2 in DET and p1 not in ("of", "in", "on", "at", "for", "to", "by", "than", "only", "just", "least", "most", "about")) \
                or nxt in ONE_AFTER or re.match(r"^'s\b", after) or re.match(r"^\s+(?:ano|oth)", after):
            return "one_as_determiner"
        if nxt in MEASURE_AFTER or p1 in QMOD_BEFORE:
            return None
        return "one_ambiguous"
    # "the two (of them)", "you two": a pronoun-like use, no noun follows
    if m.kind == "cardinal" and low.isalpha() and (p1 in ANAPH_PREV or (p1 == "the" and (nxt in ANAPH_NEXT or re.match(r"^\s*[,.;:)]", after)))):
        return "anaphoric_number"
    if m.kind == "cardinal" and low in ("two", "three", "few") and re.search(r"\b(?:a|an)\s+\w+\s+or\s*$", before, re.I):
        return "vague_quantity"                       # "a moment or two"
    # a number sitting in a proper name: Group 5, Op. 11, BFM TV 2007, Seven Samurai, the 2007 Nobel Peace Prize
    if m.kind == "cardinal":
        first = not before.strip()
        if prev and not first and len(before.split()) > 1 and (prev[-1].isalpha() or (prev.endswith(".") and prev[0].isupper())):
            if pw and pw[0].isupper() and p1 not in FUNCTION_CAPS and p1 not in MONTHS and p1 not in WEEKDAYS and (len(pw) > 1 or pw.isupper()):
                return "inside_name"
        if text[s:e][:1].isupper() and not first and (pw[:1].isupper() or (_next_word(text, e) or "")[:1].isupper()):
            return "inside_name"
        if re.fullmatch(r"(?:1[5-9]|20)\d{2}", low) and (_next_word(text, e) or "")[:1].isupper() \
                and (first or p1 in ("the", "a", "an") or (pw[:1].isupper() and p1 not in MONTHS)):
            return "inside_name"
    return None


TOKENISED = re.compile(r"\s[.,;:!?](?:\s|$)|\s'(?:s|m|re|ve|ll|d)\b|\sn't\b|\(\s|\s\)")


def detokenize(text):
    """Undo whitespace tokenisation ("30 - day", "months .", "( 3 )", "I 'm"), which the UMR release text uses and our own does not,
    so that the same rules fire on both. Text that does not look tokenised is returned unchanged."""
    if not TOKENISED.search(text):
        return text
    t = re.sub(r"(?<=\d) ([-\u2013]) (?=\w)", r"\1", text)
    t = re.sub(r"\s+([.,;:!?)\]])", r"\1", t)
    t = re.sub(r"([(\[])\s+", r"\1", t)
    return re.sub(r"\s+('s|'m|'re|'ve|'ll|'d|n't)\b", r"\1", t)


def extract(text):
    """All number mentions of `text` as Mention objects (value None when the mention carries no usable value)."""
    text = detokenize(text)
    out = []
    done = 0
    for g in PATTERN.finditer(text):
        kind, tok, s, e = g.lastgroup, g.group(), g.start(), g.end()
        done = max([done] + [m.end for m in out[-3:]])
        if s < done:                      # swallowed by the previous mention ("million" of "1.5 million")
            continue
        alts, k = (), "cardinal"
        if kind in ("tz", "phone"):
            out.append(Mention(None, s, e, tok, kind, rule={"tz": "timezone_offset", "phone": "phone_or_id"}[kind]))
            continue
        if kind == "verse":
            for nm in re.finditer(r"\d+", tok):        # the graph may spell a reference out: its parts are optional values
                out.append(Mention(canon(nm.group()), s + nm.start(), s + nm.end(), tok, "cardinal", rule="scripture_or_ratio"))
            continue
        if kind == "milt":                                # 1800 UTC, 1854 local time
            d4 = re.sub(r"\D", "", tok)
            out.append(Mention(clock(d4[:2], d4[2:]), s, e, tok, "clock"))
            continue
        if kind == "roman":
            r_ = re.search(r"[IVXL]+$", tok).group()
            out.append(Mention(str(roman_value(r_)), e - len(r_), e, r_, "ordinal", rule="ordinal_or_fraction"))
            continue
        if kind == "ldot":
            out.append(Mention(canon("0" + tok), s, e, tok, "decimal", rule="leading_dot_decimal"))
            continue
        if kind == "implhalf":
            out.append(Mention("1.5", s, e, tok, "implicit", alts=("1", "0.5"), rule="implicit_number"))
            continue
        if kind == "impl":
            w_ = tok.lower().split()[-1]
            v_ = IMPLICIT.get(w_, "1")
            out.append(Mention(v_, s, e, tok, "implicit", rule="implicit_number"))
            continue
        if kind == "clock" and not re.search(r"[ap]", tok, re.I) and (re.match(r"[-\u2013,]\d", text[e:]) or re.match(r"\s+(?:left|remaining|to go)\b", text[e:])
                                                                        or re.search(r"\b(?:chapters?|verses?|psalms?|book of)\b", text, re.I)):
            if re.match(r"\s+(?:left|remaining|to go)\b", text[e:]):      # a game clock "6:42 left": minutes and seconds are two quantities
                a_, b_ = tok.split(":")[:2]
                out.append(Mention(canon(a_), s, s + len(a_), tok, "cardinal"))
                out.append(Mention(canon(b_), s + len(a_) + 1, e, tok, "cardinal"))
                continue
            e2 = e + (re.match(r"(?:[-\u2013,]\d+(?::\d+)?)*", text[e:]).end())
            for nm in re.finditer(r"\d+", text[s:e2]):
                out.append(Mention(canon(nm.group()), s + nm.start(), s + nm.end(), text[s:e2], "cardinal", rule="scripture_or_ratio"))
            continue
        if kind == "dims":
            for nm in re.finditer(r"\d+(?:\.\d+)?", tok):
                out.append(Mention(canon(nm.group()), s + nm.start(), s + nm.end(), nm.group(), "cardinal", rule="dimensions"))
            continue
        if kind == "drange":
            for nm in re.finditer(r"\d+(?:\.\d+)?", tok):
                out.append(Mention(canon(nm.group()), s + nm.start(), s + nm.end(), tok, "cardinal", rule="range_or_score"))
            continue
        if kind == "clock":
            mm = re.match(r"(\d{1,2}):(\d{2})(?::\d{2})?\s?([ap])?", tok, re.I)
            v = clock(mm.group(1), mm.group(2), mm.group(3))
            k = "clock"
        elif kind == "ampm":
            mm = re.match(r"(\d{1,2})(?:\.(\d{2}))?\s?([ap])", tok, re.I)
            v, k = clock(mm.group(1), mm.group(2), mm.group(3)), "clock"
        elif kind == "datenum":
            for nm in re.finditer(r"\d+", tok):             # 2/4/1867: the graph spells it as day, month, year
                out.append(Mention(canon(nm.group()), s + nm.start(), s + nm.end(), tok, "date", rule="ordinal_or_fraction"))
            continue
        elif kind == "mixed":
            n_, ab = tok.split()
            a_, b_ = ab.split("/")
            if not int(b_):
                continue
            v, k = canon(Decimal(n_) + Decimal(a_) / Decimal(b_)), "fraction"
            alts = tuple(dict.fromkeys(frac_alts(v) + (canon(n_),)))
        elif kind == "frac":
            a, b = tok.split("/")
            v = canon(Decimal(a) / Decimal(b)) if int(b) else None
            k = "fraction"
            alts = frac_alts(v) if v else ()
            if int(b) and len(a) <= 3 and len(b) <= 3:                   # odds and ratios (7/10, 50/50): graphs write both parts
                for nm in re.finditer(r"\d+", tok):
                    out.append(Mention(canon(nm.group()), s + nm.start(), s + nm.end(), tok, "fraction", rule="ordinal_or_fraction"))
        elif kind == "yrange":
            mm = re.match(r"(\d{4})\s?[-–]\s?(\d{4}|\d{2})", tok)
            y1 = int(mm.group(1))
            y2 = int(mm.group(2)) if len(mm.group(2)) == 4 else (y1 // 100) * 100 + int(mm.group(2))
            if len(mm.group(2)) == 2 and y2 < y1:
                y2 += 100
            if y2 < y1 or y2 - y1 > 150:        # not a period ("1119-1121"): an ordinary range, optional
                for nm in re.finditer(r"\d+", tok):
                    out.append(Mention(nm.group(), s + nm.start(), s + nm.end(), tok, "cardinal", rule="range_or_score"))
                continue
            out.append(Mention(str(y1), s, s + 4, tok, "cardinal"))
            out.append(Mention(str(y2), e - len(mm.group(2)), e, tok, "cardinal"))
            continue
        elif kind == "decade":
            d_ = re.match(r"\d+", tok).group()
            base = [d_] if len(d_) == 4 else [str(1900 + int(d_))] + ([str(2000 + int(d_))] if int(d_) < 30 else [])
            for b_ in base:                                # 1960s -> 1960 and 1969, as graphs write a decade (or :decade 196)
                for y_ in (b_, str(int(b_) + 9)):
                    out.append(Mention(y_, s, e, tok, "decade", alts=(b_[:3],), rule="decade"))
            continue
        elif kind == "ordd":
            v, k = canon(re.match(r"\d+", tok).group()), "ordinal"
        elif kind == "alnum":
            v, k = canon(re.search(r"\d+", tok).group()), "alnum"
        elif kind == "dsuf":
            mm = re.match(r"(\d+(?:[.,]\d+)*)([A-Za-z]+)$", tok)
            if mm and mm.group(1) in ("2", "3") and mm.group(2) in ("d", "D"):
                v, k = mm.group(1), "alnum"                  # 2d, 3D: dimensionality
            elif mm and re.fullmatch(r"(?:1[5-9]|20)\d{2}", mm.group(1)) and len(mm.group(2)) == 1:
                v, k = mm.group(1), "alnum"                  # 2001b: a citation year with a letter
            elif mm and mm.group(2) in ("K", "M", "B", "bn"):          # 63M, 5K: a scaled number, the mantissa also accepted
                v = canon(Decimal(mm.group(1).replace(",", "")) * {"K": 10 ** 3, "M": 10 ** 6, "B": 10 ** 9, "bn": 10 ** 9}[mm.group(2)])
                alts, k = (canon(mm.group(1)),), "cardinal"
            elif mm and (mm.group(2) in UNIT_SUFFIX or mm.group(2).lower() in UNIT_SUFFIX_CI):
                v, k = canon(mm.group(1)), "cardinal"
            else:
                v, k = canon(re.match(r"\d+(?:\.\d+)?", tok.replace(",", "")).group()), "alnum"
        elif kind == "digits":
            v = canon(tok.replace(",", ".")) if re.fullmatch(r"\d+,\d{1,2}", tok) else canon(tok)
            lead = None
            mm = re.match(r"\s+(%s)\b" % _SC_W + r"|\s+hundred\b", text[e:], re.I)
            if mm and v is not None:
                scale = BIG[mm.group(0).strip().lower()]
                alts = (v,)
                lead = v
                v = canon(Decimal(v) * scale)
                e += mm.end()
                tok = text[s:e]
            mm = re.match(r"\s?%|\s+per\s?cent\b|\s+percent\b", text[e:], re.I)
            if mm:
                e += mm.end()
                tok = text[s:e]
                k = "percent"
        elif kind == "ufrac":
            v, k = UNICODE_FRAC[tok], "fraction"
        elif kind == "lex":
            out.append(Mention(None, s, e, tok, "lex"))
            continue
        elif kind == "couple":
            v, k = "2", "couple"
        elif kind == "halfa":
            sc = re.search(r"(hundred|%s)" % _SC_W, tok, re.I).group().lower()
            v = canon(Decimal(BIG[sc]) / 2)
            alts = ("0.5",)
        elif kind == "ordw":
            low = tok.lower().replace("-", " ").split()
            v = canon(sum(TENS.get(w, 0) for w in low[:-1]) + ORD_UNITS[low[-1]])
            k = "ordinal"
            alts = ("0.33", "0.333", "0.333333") if low[-1] == "third" and len(low) == 1 else ()
        elif kind == "fracw":
            v, k = "0.5", "fraction"
        else:  # phrase of number words
            words = re.split(r"[\s-]+", tok.lower())
            pieces = split_phrase(words)
            cursor = s
            for pw_ in pieces:
                val = parse_words(pw_)
                ln = len(" ".join(pw_))
                a = text.lower().find(pw_[0], cursor)
                b = a
                for w in pw_:
                    b = text.lower().find(w, b) + len(w)
                cursor = b
                mnt = _mantissa_words(pw_)
                al, lead = (), None
                if val is not None and any(w in BIG or w == "dozen" for w in pw_):
                    lw = [w for w in pw_[:next(i for i, w in enumerate(pw_) if w in BIG or w == "dozen")] if w != "and"]
                    lead = canon(parse_words(lw) if lw else 1)
                    mv = parse_words(mnt) if mnt else None
                    al = tuple(dict.fromkeys(x for x in (canon(mv) if mv is not None else None, lead) if x and x != canon(val)))
                tail = text[b:]
                kk = "cardinal"
                mm = re.match(r"[-\s]+(%s)\b" % _FR_W, tail, re.I)
                v2 = canon(val)
                if mm and pw_ is pieces[-1] and val is not None:
                    v2 = canon(Decimal(val) / FRACTION_DEN[mm.group(1).lower()])
                    kk, b = "fraction", b + mm.end()
                    out.append(Mention(v2, a, b, text[a:b], kk, frac_alts(v2)))
                    continue
                mm = re.match(r"\s+and\s+a\s+half\b", tail, re.I) if pw_ is pieces[-1] and val is not None else None
                if mm:
                    v2, b = canon(Decimal(val) + Decimal("0.5")), b + mm.end()
                    tail = text[b:]
                    al = (canon(val),)
                mm = re.match(r"\s?%|\s+per\s?cent\b|\s+percent\b", tail, re.I) if pw_ is pieces[-1] else None
                if mm:
                    b += mm.end()
                    kk = "percent"
                mo = Mention(v2, a, b, text[a:b], kk, al)
                mo.lead = lead
                out.append(mo)
            continue
        mo = Mention(v, s, e, tok if kind != "digits" else text[s:e], k, alts)
        mo.lead = lead if kind == "digits" else None
        out.append(mo)
        done = e
    # ranges: "three or four hundred billion", "10 to 15 million": the first number takes the scale of the second
    for i in range(len(out) - 1):
        a, b = out[i], out[i + 1]
        if a.value and b.value and b.lead and not a.alts and a.kind == "cardinal" \
                and re.fullmatch(r"\s*(?:or|to|-|–)\s*", text[a.end:b.start]):
            try:
                mult = Decimal(b.value) / Decimal(b.lead)
                if Decimal(a.value) < Decimal(b.lead):
                    out[i] = Mention(canon(Decimal(a.value) * mult), a.start, a.end, a.token, a.kind, (a.value,))
            except (InvalidOperation, ZeroDivisionError):
                pass
    seen = set()
    for i, m in enumerate(out):
        if m.rule is None:
            m.rule = _rule(text, m)
        if m.rule is None and m.kind == "cardinal" and m.value and len(re.sub(r"\D", "", m.value)) >= 3:
            if m.value in seen:
                m.rule = "repeated_value"          # a year or large number said twice: the graph may state it once
            seen.add(m.value)
        if m.value is None and m.rule is None:
            m.rule = "lexical_number"
    return out


# ------------------------------------------------------------------ TIME vs QUANT (rules 3.1)
TIME_UNITS = {"year", "years", "month", "months", "week", "weeks", "day", "days", "hour", "hours", "minute", "minutes", "second",
              "seconds", "decade", "decades", "century", "centuries", "yr", "yrs", "night", "nights", "weekend", "weekends"}
TIME_UNIT_CONCEPTS = {"year", "month", "week", "day", "hour", "minute", "second", "decade", "century", "night", "millisecond",
                      "microsecond", "nanosecond", "millennium", "season", "semester", "quarter"}
TIME_ROLES = {":year", ":year2", ":day", ":time", ":decade", ":century"}
MONTH_NUM = {"january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8, "september": 9,
             "october": 10, "november": 11, "december": 12, "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
             "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12}
MONTH_RE = re.compile(r"\b(January|February|March|April|May|June|July|August|September|October|November|December|"
                      r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|Dec)\b\.?")
WEEKDAY_RE = re.compile(r"\b(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)s?\b", re.I)
MONTH_PREV = {"in", "of", "since", "until", "till", "during", "from", "by", "early", "late", "mid", "last", "next", "this",
              "every", "each", "through", "between", "and", "to", "before", "after", "throughout", "than"}
_UNITS_RE = "|".join(sorted(TIME_UNITS, key=len, reverse=True))
_MONTH_WORDS = "|".join(sorted((w for w in MONTH_NUM if len(w) > 3 or w in ("may", "mar", "jan", "feb", "apr", "jun", "jul", "aug", "oct", "nov", "dec")), key=len, reverse=True))


def month_mentions(text):
    """Month and weekday names as typed mentions (`M:3`, `W:monday`). "May"/"March" and every month need a neighbouring number or a
    preposition before them (they are also verbs and first names); abbreviations need a number next to them."""
    out = []
    for g in MONTH_RE.finditer(text):
        w, s, e = g.group(1), g.start(), g.end()
        num_adj = bool(re.match(r"^\s*(?:\d|the\s+\d)", text[e:]) or re.search(r"\d(?:st|nd|rd|th)?(?:\s+of)?\s*$", text[:s], re.I))
        prev = re.search(r"([A-Za-z]+)\s*$", text[:s])
        pw = prev.group(1).lower() if prev else ""
        if len(w) <= 4 and w.lower() not in ("june", "july", "may") and not num_adj:
            continue
        near_month = bool(re.match(r"^\s*(?:,|and|or|-|\u2013|to)\s*(?:and\s+)?(?:%s)\b" % _MONTH_WORDS, text[e:], re.I)
                          or re.search(r"\b(?:%s)\b\.?\s*(?:,|and|or|-|\u2013|to)\s*(?:and\s+)?$" % _MONTH_WORDS, text[:s], re.I))
        if not (num_adj or pw in MONTH_PREV or near_month):
            continue
        if w[0].islower():
            continue
        out.append(Mention("M:%d" % MONTH_NUM[w.lower()], s, e, text[s:e], "month"))
    for g in WEEKDAY_RE.finditer(text):
        out.append(Mention("W:" + g.group(1).lower(), g.start(), g.end(), g.group(), "weekday"))
    return out


def _is_year(m):
    return bool(m.value) and re.fullmatch(r"\d{4}", m.value) is not None and 1500 <= int(m.value) <= 2100 and "," not in m.token


def categorise(text, ms, months):
    """Set `m.cat` ("TIME" or "NUM") on every mention. TIME: clock, decade, date, year-like 4-digit numbers, a number in front of a time
    unit ("three weeks", "6-month"), a number next to a month name, and the implicit "a day", "every week", "daily"."""
    for m in ms:
        m.cat = "NUM"
        end = m.end
        if m.rule == "range_or_score" and m.token:        # "6-12 months": look past the whole range, not past its first number
            i = text.find(m.token, max(0, m.start - len(m.token)))
            end = i + len(m.token) if i >= 0 else end
        after, before = text[end:], text[:m.start]
        if m.kind in ("clock", "decade", "date", "month", "weekday"):
            m.cat = "TIME"
        elif m.kind == "implicit":
            if re.search(r"\b(?:%s)\b|daily|weekly|monthly|yearly|hourly|annually" % _UNITS_RE, m.token, re.I):
                m.cat = "TIME"
        elif m.value is None:
            continue
        elif _is_year(m):
            m.cat = "TIME"
        elif m.kind in ("cardinal", "ordinal", "fraction") and (re.match(r"^[-\s]+(?:%s)\b" % _UNITS_RE, after, re.I)
                                                              or re.match(r"^\s+times\s+(?:a|an|per|every|each)\s+(?:%s)\b" % _UNITS_RE, after, re.I)):
            m.cat = "TIME"                                   # three weeks, 6-month, 30 years old, fifth century
        elif m.kind in ("cardinal", "ordinal") and re.search(r"\b(?:aged?|age\s+of|ages)\s+(?:\d+\s*(?:to|and|-|\u2013)\s*)?$", before, re.I):
            m.cat = "TIME"                                   # an age is a temporal quantity: "aged 16 to 24", "at the age of 79"
        elif m.kind in ("cardinal", "ordinal") and (re.match(r"^\s+(?:of\s+)?(?:%s)\b" % _MONTH_WORDS, after, re.I)
                                                      or re.search(r"\b(?:%s)\.?\s+(?:the\s+)?$" % _MONTH_WORDS, before, re.I)):
            m.cat = "TIME"                                   # 5 March, March 5, 5th of March
    return ms


def extract_all(text):
    """`extract` plus month and weekday names, every mention with its category `.cat` ("NUM" = quantities, "TIME" = everything temporal)."""
    text = detokenize(text)
    ms = extract(text)
    mo = month_mentions(text)
    ms = ms + mo
    ms.sort(key=lambda m: m.start)
    categorise(text, ms, mo)
    return ms


# ------------------------------------------------------------------ graph side
SKIP_ROLES = {":polarity", ":aspect", ":modal-strength", ":mode", ":refer-person", ":refer-number", ":wiki", ":degree",
              ":month", ":weekday", ":decade", ":li", ":era", ":calendar", ":dayperiod", ":season", ":timezone"}


def graph_value(raw, role=""):
    """Normalise a PENMAN attribute value (str) to the same space as Mention.value; None if it is not numeric."""
    v = str(raw).strip().strip('"').strip()
    if not v:
        return None
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap])?\.?m?\.?", v, re.I)
    if m:
        return clock(m.group(1), m.group(2), m.group(3))
    m = re.fullmatch(r"(\d{1,2})\s?([ap])\.?m\.?", v, re.I)
    if m:
        return clock(m.group(1), 0, m.group(2))
    if re.fullmatch(r"-?[\d,]*\.?\d+\s?%", v):
        return canon(v.rstrip("% ").strip())
    m = re.fullmatch(r"(\d+)\s*/\s*(\d+)", v)
    if m and int(m.group(2)):
        return canon(Decimal(m.group(1)) / Decimal(m.group(2)))
    c = canon(v)
    if c is not None and re.fullmatch(r"[-+−]?[\d,]*\.?\d+", v):
        return c
    low = v.lower().replace("-", " ").split()
    if low and all(w in _ALL_WORDS or w == "and" for w in low):
        val = parse_words(low)
        return canon(val) if val is not None else None
    return None


class GraphValue(str):
    def __new__(cls, value, var="", role="", raw="", optional=False, cat="NUM"):
        o = str.__new__(cls, value)
        o.var, o.role, o.raw, o.optional, o.cat = var, role, raw, optional, cat
        return o


def graph_values(graph, temporal=False):
    """Numeric attribute values of a PENMAN string: list of GraphValue (`optional` for name operands). None if unreadable.
    With temporal=True (rules 3.1) month and weekday values are added as typed values (`M:3`, `W:monday`) and every value gets
    `.cat` = "TIME" (date fields, clock times, the quantity of a temporal-quantity or of a node whose :unit is a time unit) or "NUM"."""
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return None
    inst = {v: c for v, _, c in g.instances() if isinstance(c, str)}
    skip = SKIP_ROLES - ({":month", ":weekday", ":decade"} if temporal else set())
    tnodes = set()
    if temporal:
        unit_of = {s: inst.get(t) for s, r, t in g.edges() if r == ":unit"}
        tnodes = {v for v, c in inst.items() if c == "temporal-quantity" or c in TIME_UNIT_CONCEPTS} \
            | {s for s, u in unit_of.items() if u in TIME_UNIT_CONCEPTS}
        grew = True
        while grew:                                     # "about six months": the approximator node under a temporal quantity is temporal too
            grew = False
            for s_, r_, t_ in g.edges():
                if r_ in (":quant", ":value", ":ord") and s_ in tnodes and t_ not in tnodes and t_ in inst:
                    tnodes.add(t_)
                    grew = True
    out = []
    for s, r, t in g.attributes():
        if t is None:
            continue
        if temporal and r == ":month":
            raw = str(t).strip('"').lower()
            n = MONTH_NUM.get(raw) or (int(raw) if raw.isdigit() and 1 <= int(raw) <= 12 else None)
            if n:
                out.append(GraphValue("M:%d" % n, s, r, str(t), cat="TIME"))
            continue
        if temporal and r == ":weekday":
            raw = str(t).strip('"').lower()
            if raw in {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}:
                out.append(GraphValue("W:" + raw, s, r, str(t), cat="TIME"))
            continue
        if r in skip:
            continue
        v = graph_value(t, r)
        if v is not None:
            cat = "TIME" if temporal and (r in TIME_ROLES or s in tnodes) else "NUM"
            out.append(GraphValue(v, s, r, str(t), optional=(inst.get(s) == "name" and r.startswith(":op")), cat=cat))
    if temporal:                                        # :month (m / march) and :weekday (w / monday) written as nodes
        for s, r, t in g.edges():
            if r == ":month" and inst.get(t, "").lower() in MONTH_NUM:
                out.append(GraphValue("M:%d" % MONTH_NUM[inst[t].lower()], s, r, inst[t], cat="TIME"))
            elif r == ":weekday" and inst.get(t, "").lower() in {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}:
                out.append(GraphValue("W:" + inst[t].lower(), s, r, inst[t], cat="TIME"))
    return out


# ------------------------------------------------------------------ matching
class NumList(list):
    """List of the required anchors of a sentence (so len() is t or g) that also carries the optional ones."""
    optional = ()


def anchors_text(text, cat=None):
    """Required anchors (list) and optional ones (`.optional`) of a text. cat=None: rules 3.0, every number in one group.
    cat="NUM" or "TIME": rules 3.1, only the mentions of that category (month and weekday names included in TIME)."""
    ms = extract(text) if cat is None else [m for m in extract_all(text) if m.cat == cat]
    out = NumList([m for m in ms if m.rule is None and m.value is not None])
    out.optional = [m for m in ms if m.rule is not None and m.value is not None]
    out.all = ms
    return out


def anchors_graph(graph, cat=None):
    gv = graph_values(graph, temporal=cat is not None)
    if gv is None:
        return None
    if cat is not None:
        gv = [x for x in gv if x.cat == cat]
    out = NumList([x for x in gv if not x.optional])
    out.optional = [x for x in gv if x.optional]
    return out


def match(tm, gv):
    """(recalled required mentions, supported required graph values) for NumLists `tm` (text) and `gv` (graph)."""
    detail = _assign(tm, tm.optional, gv, gv.optional)
    return detail["r"], detail["s"]


def _take(pool, m):
    for v in (str(m.value),) + tuple(m.alts):
        if pool[v] > 0:
            pool[v] -= 1
            return v
    return None


def _assign(req, opt, greq, gopt):
    G, O = Counter(map(str, greq)), Counter(map(str, gopt))
    r = s = 0
    verdict = {}
    for m in req:
        if _take(G, m) is not None:
            r += 1
            s += 1
            verdict[id(m)] = "covered_by_value"
        elif _take(O, m) is not None:
            r += 1
            verdict[id(m)] = "covered_by_value"
        else:
            verdict[id(m)] = "missing"
    for m in opt:
        if _take(G, m) is not None:
            s += 1
            verdict[id(m)] = "covered_by_value"
        elif _take(O, m) is not None:
            verdict[id(m)] = "covered_by_value"
        else:
            verdict[id(m)] = "excluded(%s)" % m.rule
    return {"r": r, "s": s, "verdict": verdict, "left": G}


def unsupported(text, graph, cat=None):
    """Required graph values that no text mention (required or optional) accounts for: the S side of NUM. None if unreadable."""
    tm, gv = anchors_text(text, cat), anchors_graph(graph, cat)
    if gv is None:
        return None
    res = _assign(tm, tm.optional, gv, gv.optional)
    left, out = Counter(res["left"]), []
    for x in gv:
        if left[str(x)] > 0:
            left[str(x)] -= 1
            out.append(x)
    return out


# ------------------------------------------------------------------ audit
def _word_spans(text, words):
    """char span of every word of `words` (the dataset's tokens) inside `text`, scanning left to right."""
    spans, pos = [], 0
    for w in words:
        i = text.find(w, pos)
        if i < 0:
            spans.append(None)
            continue
        spans.append((i, i + len(w)))
        pos = i + len(w)
    return spans


def audit(text, graph, words=None, alignment=None, cat=None):
    """One dict per number mention of the sentence: token, value, char span, verdict and (for a miss) the evidence.
    verdict is covered_by_value | excluded(rule) | covered_by_alignment | missing. Alignment is optional and is NOT in the score."""
    tm = anchors_text(text, cat)
    gv = anchors_graph(graph, cat)
    if gv is None:
        return None
    res = _assign(tm, tm.optional, gv, gv.optional)
    nodes = {}
    if words and alignment:
        spans = _word_spans(text, words)
        try:
            g = penman.decode(graph, model=NOOP)
            attrs = {}
            for s_, r_, t_ in g.attributes():
                if r_ not in SKIP_ROLES and graph_value(t_) is not None:
                    attrs.setdefault(s_, []).append((r_, graph_value(t_)))
            for var, (a, b) in alignment.items():
                if var in attrs:
                    nodes[var] = ((a, b), attrs[var])
        except Exception:
            nodes = {}
    out = []
    for m in tm.all:
        if m.value is None:
            v = "excluded(%s)" % m.rule
        elif id(m) in res["verdict"]:
            v = res["verdict"][id(m)]
        else:
            v = "excluded(%s)" % m.rule
        row = m.to_dict()
        if v == "missing" and nodes:
            hit = [(var, role, val) for var, ((a, b), at) in nodes.items() for role, val in at
                   if any(sp and sp[0] < m.end and m.start < sp[1] and a <= i + 1 <= b for i, sp in enumerate(spans))]
            if hit:
                v = "covered_by_alignment"
                row["aligned"] = [{"node": x[0], "role": x[1], "value": x[2]} for x in hit]
        row["verdict"] = v
        out.append(row)
    return out
