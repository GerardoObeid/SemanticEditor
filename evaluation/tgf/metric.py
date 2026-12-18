"""Text-Graph Fidelity (TGF): a reference-free score of how closely a UMR sentence graph follows its text.

    venv/bin/python -m evaluation.tgf.metric     # pilot: 5 release documents, 5 project documents (v1 and v2),
                                                 # plus the injected-error test; writes evaluation/tgf/results/pilot.json

Idea. A sentence states a few things a graph must not lose or invent: who is named, which numbers,
whether something is negated, which events happen, who says what. Each is an ANCHOR CATEGORY c that
can be read from the text by a tagger and from the graph by a rule:

  c      text side (spaCy, GLiNER)                       graph side
  NAME   proper names (GLiNER, threshold 0.7)            `name` nodes (op strings)
  NUM    numbers and number words, normalised            numeric attribute values (:quant, :value, :year...)
  NEG    negators (dep neg, no, never, nothing, without;  `:polarity -`
         not "No." before a number, not inside a name or title)
  EVT    verbs (POS VERB)                                event concepts with a sense, by lemma or frame alias
  SAY    verbs of saying (say, tell, ask, report...)     speech-event concepts

For each c, over a set of sentences: recall R_c = text anchors found in the graph / text anchors, precision
P_c = graph anchors found in the text / graph anchors (called S, "support", in the output files), F_c = 2 P_c R_c / (P_c + R_c).

  TGF = exp( sum_c w_c log F_c ),   w_c = -log p_c / sum_k (-log p_k)

a weighted geometric mean. p_c is the share of category c among all text anchors of ALL compared
sets pooled, so the weights are the same for every dataset and come from the data, not from a choice:
a rarer category carries more information per occurrence (self-information -log p) and weighs more
(negation is rare and flips truth; verbs are frequent). The geometric mean does not let a dataset
hide a failure in one category behind good scores in the others (one F_c near 0 pulls TGF near 0).

Reported beside TGF, never mixed in: VALIDITY (senses that exist in PropBank, :ARGn roles that exist in
their frame) and COMPLETENESS (events with :aspect, events with :modal-strength), because a dataset may
leave attributes out on purpose (the release annotates aspect on 2.6% of events).

Uncertainty: a 95% bootstrap interval of TGF, resampling sentences (2,000 draws).

Validation: inject known errors into graphs (drop names, flip polarity, change numbers, replace event
concepts, delete speech events) and check that the score drops, in the right category.
"""

import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

from evaluation.tgf import names as NE
from evaluation.tgf import numbers as NUMBERS

ROOT = Path(__file__).resolve().parents[2]

BASE_CATS = ["NAME", "NUM", "NEG", "EVT", "SAY"]
CATS = list(BASE_CATS)   # rules 2.0 appends "TIME" (set_rules mutates this list in place)
EPS = 1e-9  # keeps divisions and logs defined when a category has no anchors; far below any real count
NEG_WORDS = {"not", "n't", "no", "never", "nobody", "nothing", "neither", "nor", "without", "none", "nowhere"}
SAY = {"say", "tell", "ask", "report", "announce", "add", "reply", "claim", "state", "explain", "write",
       "warn", "insist", "argue", "declare", "comment", "respond", "answer", "speak", "talk", "mention"}
NUMWORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve "
                                         "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUMWORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
                 "hundred": 100, "thousand": 1000, "million": 1000000, "billion": 1000000000, "dozen": 12})
ABSTRACT = re.compile(r"-9[12]$")
NEG_RULES = "1.1"
PREC_RULES = "ratio"   # "rate" (rules 4.0): S = max(0, 1 - (g - s) / t)
COPULA = False        # rules 4.2: a text verb "be" / "have" is found when the graph has an abstract -91/-92 predicate (copular, existential, possessive clause)
FLOOR = 1e-6           # lower bound of a category F inside the geometric mean (rules 4.1: 0.05)
NO_APOSTROPHE = {"dont", "cant", "wont", "isnt", "arent", "wasnt", "werent", "doesnt", "didnt", "hasnt", "hadnt",
                 "wouldnt", "couldnt", "shouldnt", "mustnt", "havnt"}
NEG_PHRASES = {("rather", "than"), ("instead", "of"), ("far", "from")}
NAME_ENT_TYPES = {"PERSON", "ORG", "GPE", "LOC", "FAC", "PRODUCT", "EVENT", "WORK_OF_ART", "NORP", "LAW", "LANGUAGE"}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
NUM_RULES = "1.0"   # "1.3" = 1.1 plus: "one" only as nummod, no numbers inside named entities, "twenty - one" joined; "1.1": do not count month/ordinal/decade values; join "9.8 million"; skip the pronoun "one"
SCALES = {"hundred": 100, "thousand": 1000, "million": 1000000, "billion": 1000000000}
NOT_COUNTED_RELATIONS_11 = (":month", ":weekday", ":decade")
# rules 2.0 (TIME category; rule in comparison/01_perturbation/README.md, section 01j)
SCALES_20 = {**SCALES, "trillion": 10 ** 12}
MONTHS = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3, "april": 4, "apr": 4, "may": 5, "june": 6,
          "jun": 6, "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9, "october": 10, "oct": 10,
          "november": 11, "nov": 11, "december": 12, "dec": 12}
WEEKDAYS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
DURATION_UNITS = {"year", "years", "day", "days", "month", "months", "week", "weeks", "hour", "hours", "minute", "minutes",
                  "second", "seconds", "decade", "decades", "century", "centuries", "yr", "yrs"}
TIMEZONES = {"utc", "gmt", "est", "edt", "cst", "cdt", "pst", "pdt", "mst", "mdt", "cet", "bst"}
AMPM = {"am": 0, "a.m.": 0, "a.m": 0, "pm": 12, "p.m.": 12, "p.m": 12}


def set_rules(version):
    global NUM_RULES, NEG_RULES
    global PREC_RULES, FLOOR, COPULA
    assert version in ("1.0", "1.1", "1.2", "1.3", "2.0", "3.0", "3.1", "3.2", "4.0", "4.1", "4.2")
    COPULA = version == "4.2"
    PREC_RULES = "rate" if version in ("4.0", "4.1", "4.2") else "ratio"
    FLOOR = 0.05 if version in ("4.1", "4.2") else 1e-6   # 4.1 = 4.0 with a softer floor       # 4.0: hallucinations counted against the text anchors (01t)
    NUM_RULES = "1.0" if version == "1.0" else ("3.0" if version in ("3.2", "4.0", "4.1", "4.2") else (version if version in ("1.3", "2.0", "3.0", "3.1") else "1.1"))
    NEG_RULES = "1.2" if version == "1.2" else ("placed" if version == "3.2" else "1.1")
    CATS[:] = BASE_CATS + (["TIME"] if version in ("2.0", "3.1") else [])


def load_frames():
    alias = defaultdict(set)
    known = set()
    roles = {}
    for line in open(ROOT / "propbank/data/frames.jsonl"):
        r = json.loads(line)
        known.add(r["frame_id"])
        roles[r["frame_id"]] = set(r["roles_list"])
        lem = r["lemma"].replace("_", " ").split()[0]
        alias[r["frame_id"]].add(lem)
        for _, w in r.get("aliases") or []:
            alias[r["frame_id"]].add(w.replace("_", " ").split()[0].lower())
    return alias, known, roles


ALIAS, KNOWN, ROLES = load_frames()


def num_norm(x):
    x = str(x).strip('"').replace(",", "")
    try:
        f = float(x)
        return str(int(f)) if f == int(f) else str(f)
    except ValueError:
        return NUMWORDS.get(x.lower()) and str(NUMWORDS[x.lower()])


# ---------------------------------------------------------------- text side
def conjuncts_in_scope(t):
    """Rules 1.2: conjuncts of the item a negation cue scopes over (one cue, several negated coordinated items)."""
    if t.pos_ == "ADP":
        bases = [c for c in t.children if c.dep_ == "pobj"]
    else:
        head = t.head
        if head.i == t.i:
            return []
        bases = [head] + [c for c in head.children if c.dep_ in ("acomp", "attr", "xcomp", "dobj", "pobj")]
    return [c for b in bases for c in b.children if c.dep_ == "conj"]


def temporal_text(doc):
    """Rules 2.0: typed TIME anchors of a spaCy doc (Y year, M month, D day of month, W weekday, T clock time) and the indexes of the
    number tokens they use (those do not count in NUM). Conservative: durations ("2.6 days") stay quantities."""
    out, used = [], set()
    n = len(doc)

    def is_month(i):
        w = doc[i].lower_.rstrip(".")
        if w not in MONTHS:
            return False
        near = any(0 <= j < n and doc[j].like_num for j in (i - 1, i + 1, i + 2)) or (i > 1 and doc[i - 1].lower_ in ("of", "the") and doc[i - 2].like_num)
        return near if w in ("may", "march", "mar") else (near or doc[i].ent_type_ == "DATE")

    def month_near(i):
        for step in (-1, 1):
            j = i + step
            if 0 <= j < n and doc[j].lower_ in ("of", "the", ","):
                j += step
            if 0 <= j < n and is_month(j):
                return True
        return False

    for t in doc:
        i, low = t.i, t.lower_
        if is_month(i):
            out.append("M:%d" % MONTHS[low.rstrip(".")])
        elif low in WEEKDAYS:
            out.append("W:" + low)
        m = re.fullmatch(r"(\d{1,2})(?:[.:](\d{2}))?(am|pm)", low)          # 9pm, 7.30pm
        if m:
            h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
            out.append("T:%02d:%02d" % ((h % 12) + AMPM[ap], mi))
            used.add(i)
            continue
        m = re.fullmatch(r"(\d{4})[-\u2013](\d{2}|\d{4})", low)               # 1956-58 as one token
        if m and 1000 <= int(m.group(1)) <= 2100:
            y1 = int(m.group(1))
            y2 = int(m.group(2)) if len(m.group(2)) == 4 else (y1 // 100) * 100 + int(m.group(2))
            out += ["Y:%d" % y1, "Y:%d" % (y2 if y2 >= y1 else y2 + 100)]
            used.add(i)
            continue
        nxt = doc[i + 1] if i + 1 < n else None
        if re.fullmatch(r"\d{1,2}([.:]\d{2})?", t.text) and nxt is not None and nxt.lower_ in AMPM:
            hh, _, mm = t.text.replace(":", ".").partition(".")
            out.append("T:%02d:%02d" % ((int(hh) % 12) + AMPM[nxt.lower_], int(mm or 0)))
            used.add(i)
        elif re.fullmatch(r"\d{4}", t.text) and nxt is not None and nxt.lower_ in TIMEZONES and int(t.text[:2]) < 24 and int(t.text[2:]) < 60:
            out.append("T:%s:%s" % (t.text[:2], t.text[2:]))
            used.add(i)
        elif re.fullmatch(r"\d{4}", t.text) and 1000 <= int(t.text) <= 2100 and t.ent_type_ == "DATE" \
                and not (nxt is not None and nxt.lower_ in DURATION_UNITS):
            out.append("Y:" + t.text)
            used.add(i)
        elif re.fullmatch(r"\d{2}", t.text) and i >= 2 and doc[i - 1].text in ("-", "\u2013") and re.fullmatch(r"\d{4}", doc[i - 2].text) \
                and 1000 <= int(doc[i - 2].text) <= 2100:
            y1 = int(doc[i - 2].text)
            y2 = (y1 // 100) * 100 + int(t.text)
            out.append("Y:%d" % (y2 if y2 >= y1 else y2 + 100))
            used.add(i)
        else:
            m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?", low)
            if m and 1 <= int(m.group(1)) <= 31 and month_near(i):
                out.append("D:%d" % int(m.group(1)))
                used.add(i)
    return out, used


def neg_heads(doc):
    """Rules 3.2, text side: for every cue counted as NEG, in the same order, the lemma it negates (None if it is not placed);
    the lemmas that carry a negation and the lemmas of all verbs."""
    heads, negated = [], set()
    for t in doc:
        low = t.lower_
        nxt = doc[t.i + 1] if t.i + 1 < len(doc) else None
        abbrev_no = low == "no" and nxt is not None and (nxt.text == "." or nxt.like_num)
        in_title = t.ent_type_ != "" or (t.text[:1].isupper() and t.i > 0)
        cue = t.dep_ == "neg" or low in NEG_WORDS
        if not (cue and not abbrev_no and not in_title):
            continue
        h = None
        if t.dep_ != "neg":              # without, no, nor...: not placed, but the words around the cue may be the negated ones
            negated.add(t.head.lemma_.lower())
            negated.update(c.lemma_.lower() for c in t.children)
        if t.dep_ == "neg":
            head = t.head
            if head.lemma_.lower() == "be":
                comp = [c for c in head.children if c.dep_ in ("acomp", "attr", "xcomp", "oprd") and c.pos_ in ("ADJ", "NOUN", "VERB", "PROPN")]
                head = comp[0] if comp else head
            h = head.lemma_.lower()
            negated.add(h)
        heads.append(h)
    return heads, negated, {t.lemma_.lower() for t in doc if t.pos_ == "VERB"}


def neg_placed(ta, ga):
    """Rules 3.2: (text negations found, graph negations supported) for one sentence. See comparison/01_perturbation/README.md, 01s."""
    heads, negated, verbs = ta["_NEGHEADS"], ta["_NEGATED"], ta["_VERBS"]
    nodes = ga["_NEGNODES"]            # word set of the concept of every node with :polarity -
    events = ga["_EVWORDS"]            # (word set, negated) of every event node
    used = [False] * len(nodes)
    placed_ok, rest = 0, 0
    for h in heads:
        if h is None:
            rest += 1
            continue
        evs = [neg for w, neg in events if h in w]
        if not evs:
            rest += 1                  # cannot be checked: counted by count
        elif any(evs):
            j = next((j for j, w in enumerate(nodes) if h in w and not used[j]), None)
            if j is not None:
                used[j] = True
            placed_ok += 1
        # else: the event exists and is not negated: misplaced or lost
    free = [j for j in range(len(nodes)) if not used[j]]
    compatible = [j for j in free if not (nodes[j] & verbs and not (nodes[j] & negated))]
    return min(placed_ok + min(rest, len(free)), len(heads)), min(placed_ok + min(rest, len(compatible)), len(nodes))


class TextSide:
    def __init__(self):
        import spacy
        from gliner import GLiNER

        self.nlp = spacy.load("en_core_web_sm")
        self.gl = GLiNER.from_pretrained("urchade/gliner_medium-v2.1")

    def anchors(self, text):
        doc = self.nlp(text)
        a = {c: [] for c in CATS}
        a["NAME"] = [e["text"] for e in self.gl.predict_entities(text, NE.LABELS, threshold=NE.THRESH)
                     if NE.proper(e["text"])]
        consumed = set()
        if NUM_RULES == "2.0":
            a["TIME"], consumed = temporal_text(doc)
        for t in doc:
            low = t.lower_
            nxt = doc[t.i + 1] if t.i + 1 < len(doc) else None
            abbrev_no = low == "no" and nxt is not None and (nxt.text == "." or nxt.like_num)  # "No. 24"
            in_title = t.ent_type_ != "" or (t.text[:1].isupper() and t.i > 0)  # "Never Go Back"
            cue = t.dep_ == "neg" or low in NEG_WORDS
            if NEG_RULES == "1.2":
                cue = cue or low.endswith("n't") or low in NO_APOSTROPHE or (low, nxt.lower_ if nxt is not None else "") in NEG_PHRASES
            if cue and not abbrev_no and not in_title:
                a["NEG"].append(low)
                if NEG_RULES == "1.2":
                    a["NEG"].extend([low] * len(conjuncts_in_scope(t)))
            if (t.like_num or low in NUMWORDS) and t.i not in consumed:
                n = num_norm(t.text)
                if NUM_RULES in ("1.1", "1.3", "2.0"):
                    prev = doc[t.i - 1] if t.i > 0 else None
                    if low == "one" and t.pos_ == "PRON":
                        n = None
                    elif low in (SCALES_20 if NUM_RULES == "2.0" else SCALES) and prev is not None and prev.like_num and a["NUM"] and num_norm(prev.text) == a["NUM"][-1]:
                        value = float(a["NUM"][-1]) * (SCALES_20 if NUM_RULES == "2.0" else SCALES)[low]
                        if NUM_RULES == "2.0":
                            value = round(value, 6)
                        a["NUM"][-1] = str(int(value)) if value == int(value) else str(value)
                        n = None
                if NUM_RULES in ("1.3", "2.0") and n is not None:
                    prev2 = doc[t.i - 2] if t.i > 1 else None
                    if low == "one" and t.dep_ != "nummod" and not (prev2 is not None and prev2.lower_ in TENS):
                        n = None
                    elif t.ent_type_ in NAME_ENT_TYPES:
                        n = None
                    elif (low in NUMWORDS and 1 <= NUMWORDS[low] <= 9 and t.i > 1 and doc[t.i - 1].text == "-"
                          and prev2.lower_ in TENS and a["NUM"] and a["NUM"][-1] == str(TENS[prev2.lower_])):
                        a["NUM"][-1] = str(TENS[prev2.lower_] + NUMWORDS[low])
                        n = None
                if n is not None and not (t.ent_type_ == "DATE" and not t.text[0].isdigit()):
                    a["NUM"].append(n)
            if t.pos_ == "VERB":
                a["EVT"].append(t.lemma_.lower())
                if t.lemma_.lower() in SAY:
                    a["SAY"].append(t.lemma_.lower())
        if NEG_RULES == "placed":        # rules 3.2: where is each negation (head lemma of the cue), see neg_placed
            a["_NEGHEADS"], a["_NEGATED"], a["_VERBS"] = neg_heads(doc)
        if NUM_RULES == "3.0":          # rules 3.0: quantities come from the regex module, not from spaCy tokens (see numbers.py)
            a["NUM"] = NUMBERS.anchors_text(text)
        elif NUM_RULES == "3.1":        # rules 3.1: the same module, split into quantities (NUM) and everything temporal (TIME)
            a["NUM"], a["TIME"] = NUMBERS.anchors_text(text, "NUM"), NUMBERS.anchors_text(text, "TIME")
        lemmas = {t.lemma_.lower() for t in doc} | {t.lower_ for t in doc}
        return a, lemmas, text


# ---------------------------------------------------------------- graph side
def graph_time(g, inst, dates):
    """Rules 2.0: typed TIME anchors of the date-entity nodes of a penman graph (see temporal_text)."""
    out = []
    for s, r, t in g.attributes():
        if s not in dates:
            continue
        v = str(t).strip('"')
        n = num_norm(v)
        if r == ":year" and n and n.isdigit():
            out.append("Y:" + n)
        elif r == ":month":
            k = MONTHS.get(v.lower())
            out.append("M:%d" % (k or int(n))) if (k or (n and n.isdigit())) else None
        elif r == ":day" and n and n.isdigit():
            out.append("D:" + n)
        elif r == ":weekday" and v.lower() in WEEKDAYS:
            out.append("W:" + v.lower())
        elif r == ":time":
            m = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?(?::\d{2})?\s*(am|pm|a\.m\.|p\.m\.)?", v.lower())
            if m:
                h, mi = int(m.group(1)), int(m.group(2) or 0)
                if m.group(3):
                    h = (h % 12) + AMPM[m.group(3)]
                out.append("T:%02d:%02d" % (h, mi))
    for s, r, t in g.edges():
        if s in dates and r == ":weekday" and inst.get(t) in WEEKDAYS:
            out.append("W:" + inst[t])
        elif s in dates and r == ":month" and inst.get(t, "").lower() in MONTHS:
            out.append("M:%d" % MONTHS[inst[t].lower()])
    return out


class EvList(list):
    """Event concepts of a graph; `abstract` counts its abstract -91/-92 predicates (not anchors)."""
    abstract = 0

    def __init__(self, *a):
        super().__init__(*a)
        self.abstract = 0


def graph_anchors(graph):
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return None
    inst = {v: c for v, _, c in g.instances() if isinstance(c, str)}
    a = {c: [] for c in CATS}
    a["NAME"] = NE.names(graph) or []
    dates = {v for v, c in inst.items() if c == "date-entity"} if NUM_RULES == "2.0" else set()
    if dates:
        a["TIME"] = graph_time(g, inst, dates)
    for s, r, t in g.attributes():
        if s in dates:
            continue
        if r == ":polarity" and t == "-":
            a["NEG"].append("-")
        elif r not in (":polarity", ":aspect", ":modal-strength", ":mode", ":refer-person", ":refer-number",
                       ":wiki", ":degree") and not (inst.get(s) == "name" and r.startswith(":op")) \
                and not (NUM_RULES in ("1.1", "1.3", "2.0") and (r in NOT_COUNTED_RELATIONS_11
                                                 or (r == ":value" and inst.get(s) == "ordinal-entity"))):
            n = num_norm(t)
            if n is not None:
                a["NUM"].append(n)
    if NUM_RULES == "3.0":
        a["NUM"] = NUMBERS.anchors_graph(graph) or []
    elif NUM_RULES == "3.1":
        a["NUM"], a["TIME"] = NUMBERS.anchors_graph(graph, "NUM") or [], NUMBERS.anchors_graph(graph, "TIME") or []
    if NEG_RULES == "placed":
        neg_vars = {s for s, r, t in g.attributes() if r == ":polarity" and t == "-"}
        a["_NEGNODES"] = [evt_words(inst[v]) if re.search(r"-\d\d$", inst.get(v, "")) else {inst.get(v, "").split("-")[0]} for v in neg_vars if v in inst]
        a["_EVWORDS"] = [(evt_words(c), v in neg_vars) for v, c in inst.items() if re.search(r"-\d\d$", c) and not ABSTRACT.search(c)]
    a["EVT"] = EvList()
    for v, c in inst.items():
        m = re.match(r"(.+)-(\d\d)$", c)
        if m and ABSTRACT.search(c):
            a["EVT"].abstract += 1
        if m and not ABSTRACT.search(c):
            a["EVT"].append(c)
            if m.group(1).split("-")[0] in SAY:
                a["SAY"].append(c)
    return a


def evt_words(concept):
    lem = re.sub(r"-\d\d$", "", concept)
    return ALIAS.get(concept, set()) | {lem.split("-")[0].split("_")[0]}


def match(cat, ta, ga, lemmas, text):
    """(text anchors found in graph, graph anchors found in text) for one sentence and category."""
    if cat == "NAME":
        gn = [NE.norm(n) for n in ga]
        joined = " ".join(NE.norm(text))
        rec = sum(1 for e in ta if any(NE.norm(e) == n or (set(NE.norm(e)) & set(n) and
                  len(set(NE.norm(e)) & set(n)) / len(set(NE.norm(e)) | set(n)) >= 0.5) for n in gn))
        sup = sum(1 for n in gn if " ".join(n) in joined)
        return rec, sup
    if cat in ("NUM", "NEG", "SAY", "TIME"):
        if cat in ("NUM", "TIME") and NUM_RULES in ("3.0", "3.1"):
            return NUMBERS.match(ta, ga if hasattr(ga, "optional") else NUMBERS.NumList(ga))
        if cat in ("NUM", "TIME"):
            common = sum((Counter(ta) & Counter(ga)).values())
            return common, common
        k = min(len(ta), len(ga))
        return k, k
    # EVT: a verb is found if some event concept has it as lemma or alias; an event is supported if
    # one of its word forms occurs in the sentence (as any word, so nominal events count)
    gw = [evt_words(c) for c in ga]
    rec = sum(1 for v in ta if any(v in w for w in gw))
    if COPULA:
        free = sum(1 for v in ta if v in ("be", "have") and not any(v in w for w in gw))
        rec += min(free, getattr(ga, "abstract", 0))
    sup = sum(1 for w in gw if w & lemmas)
    return rec, sup


def validity(graph):
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return 0, 0, 0, 0, 0, 0, 0
    inst = {v: c for v, _, c in g.instances() if isinstance(c, str)}
    senses = [c for c in inst.values() if re.search(r"-\d\d$", c) and not ABSTRACT.search(c) and not c.endswith("-00")]
    ok_s = sum(1 for c in senses if c in KNOWN)
    args = [(inst.get(s), r) for s, r, t in g.edges() if re.fullmatch(r":ARG\d", r)]
    args = [(c, r) for c, r in args if c in ROLES]
    ok_r = sum(1 for c, r in args if r[1:] in ROLES[c])
    events = [v for v, c in inst.items() if re.search(r"-\d\d$", c)]
    att = defaultdict(set)
    for s, r, t in g.attributes():
        att[s].add(r)
    asp = sum(1 for v in events if ":aspect" in att[v])
    mod = sum(1 for v in events if ":modal-strength" in att[v])
    return ok_s, len(senses), ok_r, len(args), asp, mod, len(events)


# ---------------------------------------------------------------- scoring
def collect(pairs, ts, cache, per_sentence=None):
    """pairs: [(text, graph)] -> per-category counts and validity sums (and, if a list is given,
    the counts of every sentence appended to it, for the bootstrap)."""
    cnt = {c: [0, 0, 0, 0] for c in CATS}  # text anchors, recalled, graph anchors, supported
    val = [0] * 7
    for text, graph in pairs:
        one = {c: [0, 0, 0, 0] for c in CATS}
        if text not in cache:
            cache[text] = ts.anchors(text)
        ta, lemmas, _ = cache[text]
        ga = graph_anchors(graph) or {c: [] for c in CATS}
        for c in CATS:
            if c == "NEG" and NEG_RULES == "placed":
                rec, sup = neg_placed(ta, ga) if "_NEGNODES" in ga else (0, 0)
            else:
                rec, sup = match(c, ta[c], ga[c], lemmas, text)
            one[c] = [len(ta[c]), min(rec, len(ta[c])), len(ga[c]), min(sup, len(ga[c]))]
            for i in range(4):
                cnt[c][i] += one[c][i]
        if per_sentence is not None:
            per_sentence.append(one)
        val = [x + y for x, y in zip(val, validity(graph))]
    return cnt, val


def adapted_weights(cnt, weights):
    """Renormalise the weights over the PRESENT categories (an anchor in the text or in the graph). Only a category with
    positive weight that is absent triggers a change, so sets where everything is present keep their weights untouched.
    Returns (weights, defined); defined is False when no weighted category is present."""
    present = [c for c in CATS if cnt[c][0] or cnt[c][2]]
    if all(c in present for c in CATS if weights.get(c, 0.0) > 0):
        return weights, True
    z = sum(weights.get(c, 0.0) for c in present)
    if z <= 0:
        return weights, False
    return {c: (weights.get(c, 0.0) / z if c in present else 0.0) for c in CATS}, True


def scores(cnt, val, weights):
    out = {}
    logsum = 0.0
    weights, defined = adapted_weights(cnt, weights)
    out["TGF_defined"] = defined
    for c in CATS:
        t, r, g, s = cnt[c]
        R = r / t if t else 1.0
        S = s / g if g else 1.0
        if PREC_RULES == "rate":
            S = max(0.0, 1.0 - (g - s) / max(t, 1))
        F = 2 * R * S / (R + S + EPS)
        out[c] = {"text": t, "graph": g, "R": round(R, 3), "S": round(S, 3), "F": round(F, 3)}
        logsum += weights.get(c, 0.0) * math.log(max(F, FLOOR))
    out["TGF"] = round(math.exp(logsum), 3)
    ok_s, n_s, ok_r, n_r, asp, mod, ev = val
    out["validity"] = {"senses": round(ok_s / max(n_s, 1), 3), "roles": round(ok_r / max(n_r, 1), 3)}
    out["completeness"] = {"aspect": round(asp / max(ev, 1), 3), "modal": round(mod / max(ev, 1), 3)}
    return out


def tgf_only(cnt, weights):
    return scores(cnt, [0] * 7, weights)["TGF"]


def sentence_tgf(one, weights):
    """TGF of ONE sentence from its counts {cat: [text, recalled, graph, supported]}; None when nothing can be judged."""
    r = scores(one, [0] * 7, weights)
    return r["TGF"] if r["TGF_defined"] else None


def bootstrap(per_sentence, weights, n=2000, seed=0):
    """95% interval of TGF by resampling sentences with replacement."""
    rng = random.Random(seed)
    vals = []
    for _ in range(n):
        cnt = {c: [0, 0, 0, 0] for c in CATS}
        for _ in range(len(per_sentence)):
            one = per_sentence[rng.randrange(len(per_sentence))]
            for c in CATS:
                for i in range(4):
                    cnt[c][i] += one[c][i]
        vals.append(tgf_only(cnt, weights))
    vals.sort()
    return round(vals[int(0.025 * n)], 3), round(vals[int(0.975 * n)], 3)


def weights_from(cnts):
    tot = Counter()
    for cnt in cnts:
        for c in CATS:
            tot[c] += cnt[c][0]
    n = sum(tot.values()) + EPS * len(CATS)
    p = {c: (tot[c] + EPS) / n for c in CATS}   # a category absent from the pool gets a tiny share, not log(0)
    info = {c: -math.log(p[c]) for c in CATS}
    z = sum(info.values())
    return {c: info[c] / z for c in CATS}, {c: round(p[c], 3) for c in CATS}


# ---------------------------------------------------------------- injected errors
def perturb(graph, kind, rng, rate=0.3):
    """Corrupt one kind of anchor in a graph (each occurrence with probability rate)."""
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return graph
    tr = list(g.triples)
    inst = {s: t for s, r, t in tr if r == ":instance"}
    out = []
    for s, r, t in tr:
        hit = rng.random() < rate
        if kind == "NAME" and hit and inst.get(s) == "name" and r.startswith(":op"):
            t = '"Zzzqx"'
        elif kind == "NEG" and r == ":polarity" and hit:
            continue
        elif kind == "NEG+" and r == ":instance" and re.search(r"-\d\d$", str(t)) and rng.random() < 0.1:
            out.append((s, r, t)); out.append((s, ":polarity", "-")); continue
        elif kind == "NUM" and hit and num_norm(t) is not None and r not in (":polarity",) and inst.get(s) != "name":
            t = str(int(float(num_norm(t))) + 7) if num_norm(t).replace(".", "").isdigit() else t
        elif kind == "EVT" and hit and r == ":instance" and re.search(r"-\d\d$", str(t)) and not ABSTRACT.search(str(t)):
            t = "zorble-01"
        out.append((s, r, t))
    try:
        return penman.encode(penman.Graph(out, top=g.top), model=NOOP)
    except Exception:
        return graph


# ---------------------------------------------------------------- pilot
def main():
    REL = ["english_umr-0001.umr", "english_umr-0003.umr", "english_umr-0005.umr",
           "english_umr-0010.umr", "english_umr-0014.umr"]
    OURS = ["d0036", "d0045", "d0053", "d0180", "d0276"]
    rel = []
    for f in REL:
        rel += [(t, g) for t, g in NE.read(ROOT / "umr_data/data/english" / f)]
    v1 = [(r["text"], r["graph"]) for r in map(json.loads, open(ROOT / "dataset/data/v1/clean_docs.jsonl"))
          if r["doc_id"] in OURS]
    v2 = [(r["text"], r["graph"]) for r in map(json.loads, open(ROOT / "dataset/data/v2/sentences.jsonl"))
          if r["doc_id"] in OURS]
    ts, cache = TextSide(), {}
    sets = {"release gold (5 docs)": rel, "project v1 (5 docs)": v1, "project v2 (5 docs)": v2}
    per = {k: [] for k in sets}
    collected = {k: collect(p, ts, cache, per[k]) for k, p in sets.items()}
    W, P = weights_from([c for c, _ in collected.values()])
    res = {"weights": {c: round(W[c], 3) for c in CATS}, "text_anchor_shares": P,
           "sentences": {k: len(p) for k, p in sets.items()}}
    for k, (c, v) in collected.items():
        res[k] = scores(c, v, W)
        res[k]["TGF_95"] = bootstrap(per[k], W)
    # paired difference v2 - v1 is not computed: the two versions do not have the same sentences
    rng = random.Random(0)
    inj = {}
    for kind in ["NAME", "NUM", "NEG", "NEG+", "EVT"]:
        bad = [(t, perturb(g, kind, rng)) for t, g in v2]
        c, v = collect(bad, ts, cache)
        inj[kind] = scores(c, v, W)
    res["injected errors on v2"] = inj
    (ROOT / "evaluation/tgf/results/pilot.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
