"""Edit the TEXT of a sentence through the word spans the rule aligner gives to graph nodes (the
REGENERATE step for simple edits).

For a node-level edit whose result is a few words (a new name, a new number) the new text is the old
text with ONE aligned span replaced; every other word stays
verbatim. If the node has no usable span (unaligned, or the span does not contain what the graph
says), the function says so and the caller falls back to rewriting
the sentence with the other nodes frozen.

    venv/bin/python -m graph_editing.graph.span_edit            # how often the span of a name / number node really holds the name / number (the 4,362 final graphs)

Spans come from pipeline/aligner.py: 1-indexed word positions over text.split(), (0, 0) =
unaligned. Punctuation glued to the first / last word of the span is kept.
"""

import json
import re
from pathlib import Path

import penman

from graph_editing.graph import alignment
from graph_editing.graph.graph_ops import MODEL

ROOT = Path(__file__).resolve().parents[2]

PUNCT = re.compile(r"^(\W*)(.*?)(\W*)$", re.S)


def _core(token):
    return PUNCT.match(token).group(2)


POSS = re.compile(r"(['\u2019]s)$")


def normalise(name):
    """A name or word compared without case, punctuation and a possessive 's."""
    return _norm(name)


def _norm(s):
    s = POSS.sub("", s.strip())  # "White House's" holds the name "White House"
    return re.sub(r"[^\w]", "", s.lower().replace(",", ""))


def node_text(graph, var):
    """what the graph says a node's words are: its :name (op1, op2...) or its :quant / :value; None
    when it says neither"""
    g = penman.decode(graph, model=MODEL)
    name_of = {s: t for s, r, t in g.triples if r == ":name"}
    if var in name_of:
        ops = sorted(
            ((r, t) for s, r, t in g.triples if s == name_of[var] and r.startswith(":op")),
            key=lambda x: int(x[0][3:]),
        )
        return " ".join(str(t).strip('"') for _, t in ops)
    for s, r, t in g.triples:
        if s == var and r in (":quant", ":value"):
            return str(t).strip('"')
    return None


def nodes_named(graph, name):
    """the variables of the nodes whose :name is exactly `name` (the planner picks the node by the
    name the prompt talks about, not by a tool's candidate list)"""
    g = penman.decode(graph, model=MODEL)
    return [
        s
        for s, r, t in g.triples
        if r == ":name" and _norm(node_text(graph, s) or "") == _norm(name)
    ]


def names_containing(graph, name):
    """[(var, full name)] of the nodes whose :name is `name` or has its words in a row inside it ("Derzis" in
    "Diane Derzis"): the same person or place, called by a part of its name."""
    g = penman.decode(graph, model=MODEL)
    want = [_norm(w) for w in name.split()]
    found = []
    for s, r, t in g.triples:
        if r != ":name":
            continue
        full = node_text(graph, s) or ""
        words = [_norm(w) for w in full.split()]
        if any(words[i : i + len(want)] == want for i in range(len(words) - len(want) + 1)):
            found.append((s, full))
    return found


def replace_part(full, old, new):
    """`full` with the words of `old` (found in a row) replaced by `new`: ("Diane Derzis", "Derzis", "Smith") ->
    "Diane Smith". None when `old` is not in it."""
    words, want = full.split(), [_norm(w) for w in old.split()]
    normal = [_norm(w) for w in words]
    for i in range(len(words) - len(want) + 1):
        if normal[i : i + len(want)] == want:
            return " ".join(words[:i] + new.split() + words[i + len(want) :])
    return None


def name_span(text, name):
    """(a, b) of the ONE place in the text where the words of `name` appear in a row; None when
    absent or more than once (fallback when the aligner did not find the name)"""
    want = [_norm(w) for w in name.split()]
    toks = [_norm(w) for w in text.split()]
    hits = [i for i in range(len(toks) - len(want) + 1) if toks[i : i + len(want)] == want]
    return (hits[0] + 1, hits[0] + len(want)) if len(hits) == 1 else None


def span_of(graph, text, var, spans=None):
    """(start, end) 1-indexed over text.split(), or None when the node is unaligned or out of
    range"""
    spans = spans if spans is not None else alignment.align(graph, text)
    a, b = spans.get(var, (0, 0))
    n = len(text.split())
    return (a, b) if a and 1 <= a <= b <= n else None


def span_holds(graph, text, var, spans=None):
    """True when the words of the span are exactly the words the graph gives the node (so replacing
    the span replaces the name / number and nothing else)"""
    want, sp = node_text(graph, var), span_of(graph, text, var, spans)
    if want is None or sp is None:
        return False
    toks = text.split()[sp[0] - 1 : sp[1]]
    return _norm(" ".join(toks)) == _norm(want)


def number_span(text, value):
    """(i, i) of the ONE word of the text that is the number `value` (digits, commas ignored: 1,500
    = 1500); None when it is absent or appears more than once.
    The aligner puts a :quant node on the counted noun ("organizations"), not on the number, so
    numbers are found in the text itself.
    """
    want = re.sub(r"[,\s]", "", str(value))
    hits = [i for i, t in enumerate(text.split(), 1) if re.sub(r"[,\s]", "", _core(t)) == want]
    return (hits[0], hits[0]) if len(hits) == 1 else None


def replace_span(text, span, new_words):
    """new text = old text with the words span[0]..span[1] replaced by `new_words`; punctuation
    attached to the outer words of the span is kept"""
    toks = text.split()
    a, b = span
    lead = PUNCT.match(toks[a - 1]).group(1)
    last = toks[b - 1]
    m = POSS.search(last.rstrip(".,;:!?)\"'"))
    tail = (m.group(1) if m else "") + PUNCT.match(last).group(3)
    new = (lead + new_words + tail).split(" ") if new_words else []
    return " ".join(toks[: a - 1] + new + toks[b:])


def edit_text(graph, text, var, new_words, spans=None):
    """(new_text, report). report = {"ok": bool, "why": str, "span": (a, b), "old": words replaced};
    ok=False -> text unchanged and the caller must fall back"""
    spans = spans if spans is not None else alignment.align(graph, text)
    sp, how = span_of(graph, text, var, spans), "aligner"
    if sp is None or not span_holds(
        graph, text, var, spans
    ):  # the aligner did not find the name: look for its words in the text
        want = node_text(graph, var)
        sp, how = (name_span(text, want) if want else None), "search"
        if sp is None:
            return text, {
                "ok": False,
                "why": "the name is not aligned and its words are absent or repeated in the sentence",
            }
    return replace_span(text, sp, new_words), {
        "ok": True,
        "why": "",
        "span": sp,
        "how": how,
        "old": " ".join(text.split()[sp[0] - 1 : sp[1]]),
    }


def edit_sentence(sentence, var, new_words):
    """edit_text for a loaded Sentence: uses the alignment the sentence already carries (and falls
    back to the aligner when it carries none)."""
    return edit_text(sentence.graph, sentence.text, var, new_words, spans=sentence.align or None)


def edit_number(text, old_value, new_value):
    """(new_text, report) for set_quantity: the one word that is the old number becomes the new
    number"""
    sp = number_span(text, old_value)
    if sp is None:
        return text, {
            "ok": False,
            "why": "the number is absent or appears more than once in the sentence",
        }
    return replace_span(text, sp, str(new_value)), {
        "ok": True,
        "why": "",
        "span": sp,
        "old": text.split()[sp[0] - 1],
    }


def survey(path=None):
    """Over the final sentence graphs (dataset/data/v2/sentences.jsonl). Names: is the aligned span exactly the name? Numbers (only values that
    are plain numbers): is the number one word of the sentence written in digits?
    A number written as a word ("one reporter" = :quant 1, "two doctors") or implied is counted
    apart: it needs a different edit, not a digit replacement.
    """
    path = path or ROOT / "dataset" / "data" / "v2" / "sentences.jsonl"
    rows = [json.loads(line) for line in open(path) if line.strip()]
    name = [0, 0, 0]  # [targets, unaligned, aligned span is exactly the name]
    num = {"one digit word": 0, "digits repeated": 0, "not written in digits": 0}
    bad = []
    for r in rows:
        g = penman.decode(r["graph"], model=MODEL)
        spans = alignment.align(r["graph"], r["text"])
        for var in [s for s, rel, t in g.triples if rel == ":name"]:
            name[0] += 1
            sp = span_of(r["graph"], r["text"], var, spans)
            if sp is None:
                name[1] += 1
            elif span_holds(r["graph"], r["text"], var, spans):
                name[2] += 1
            elif len(bad) < 8:
                bad.append(
                    (
                        r["sent_id"],
                        "name",
                        node_text(r["graph"], var),
                        " ".join(r["text"].split()[sp[0] - 1 : sp[1]]),
                    )
                )
        for s, rel, t in g.triples:
            if rel in (":quant", ":value") and re.fullmatch(r"\d[\d.,]*", str(t)):
                want = re.sub(r"[,\s]", "", str(t))
                hits = sum(re.sub(r"[,\s]", "", _core(w)) == want for w in r["text"].split())
                num[
                    (
                        "one digit word"
                        if hits == 1
                        else "digits repeated" if hits > 1 else "not written in digits"
                    )
                ] += 1
    return {"name": name, "number": num}, bad


if __name__ == "__main__":
    res, bad = survey()
    n, un, ok = res["name"]
    print(
        f"name   nodes {n:4d} | unaligned {un:4d} ({un / max(n, 1):.0%}) | the aligned span is exactly the name {ok:4d} ({ok / max(n, 1):.0%}) | span present but different {n - un - ok:4d}"
    )
    tot = sum(res["number"].values())
    print(
        f"number nodes {tot:4d} (values that are plain numbers) | "
        + " | ".join(f"{k} {v} ({v / max(tot, 1):.0%})" for k, v in res["number"].items())
    )
    print("names whose span is not exactly the name (sent_id, graph says, span says):")
    for b in bad:
        print("  ", b)
