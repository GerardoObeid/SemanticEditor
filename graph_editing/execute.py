"""Executing an edit on the text: change only the words the edit is about.

The graph says WHICH node an edit changes and the alignment says WHICH WORDS express that node, so the
text is changed only there and every other word is copied verbatim.

  rewrite_span    a small language model writes the replacement for the aligned words (negate an event,
                  put it in the future ...); the rest of the sentence is not given to it to rewrite
  delete_nodes    the words of the removed nodes are deleted, then the punctuation is tidied (no model)
  plain_rewrite   the baseline: the same model rewrites the whole sentence

`span_edit.py` does the same for a new name or number, where the replacement is known.
"""

import re

from graph_editing.graph import graph_ops
from graph_editing.graph.span_edit import replace_span

CHANGES = {
    "negate": "make the event negative (it did not happen)",
    "future": "put the event in the future tense",
    "past": "put the event in the past tense",
}
# Worked examples, shown to the model as earlier turns: (old words, new words). The words are the verb
# and the two words before it, as in the real request. A very small model copies the sentence back when
# it is only told what to do; the examples show it to answer with the words.
EXAMPLES = {
    "negate": {
        "finite": [
            ("The dog walked", "The dog did not walk"),
            ("was very tired", "was not very tired"),
            ("he would ring", "he would not ring"),
            ("what you know", "what you do not know"),
        ],
        "infinitive": [
            ("ways to improve", "ways not to improve"),
            ("decided to dig", "decided not to dig"),
            ("wants to leave", "wants not to leave"),
        ],
        "gerund": [
            ("than just aiming", "than just not aiming"),
            ("despite seeming", "despite not seeming"),
            ("by waiting", "by not waiting"),
        ],
        "imperative": [
            ("Next, extend", "Next, do not extend"),
            ("Please open", "Please do not open"),
            ("Always remember", "Never forget"),
        ],
    },
    "future": {
        "finite": [
            ("The dog walked", "The dog will walk"),
            ("was very tired", "will be very tired"),
            ("he would ring", "he will ring"),
        ],
    },
    "past": {
        "finite": [
            ("The dog walks", "The dog walked"),
            ("is very tired", "was very tired"),
            ("he will ring", "he rang"),
        ],
    },
}
CUES = {
    "negate": re.compile(r"\b(not|never|no|n't|cannot|without)\b|n't\b", re.I),
    "future": re.compile(r"\b(will|won't|going)\b|'ll\b", re.I),
    "past": re.compile(r"\w+ed\b|\b(was|were|had|did|went|saw|took|made|came|said|met)\b", re.I),
}
SYSTEM = "You rewrite a few words of a sentence. Reply with the new words only."
SYSTEM_SENTENCE = "You edit a sentence. Reply with the edited sentence only, no explanation."
CONTEXT = (
    2  # words before the event's own word that the rewrite may also change (auxiliaries, subject)
)


def _request(change, old_words):
    return f'Change: {CHANGES[change]}.\nOld words: "{old_words}"\nNew words:'


def verb_form(text, position):
    """finite | infinitive | gerund | imperative: the form of the verb at word `position` (1-based),
    read with spaCy (a few milliseconds); the example sentences shown to the model follow it."""
    from graph_editing.routing.ground import nlp

    words = text.split()
    target = words[position - 1].strip(',.;:!?"()')
    tokens = list(nlp()(text))
    token = next((t for t in tokens if t.text == target), None)
    if token is None:
        return "finite"
    if token.tag_ == "VBG":
        return "gerund"
    previous = tokens[token.i - 1].lower_ if token.i else ""
    if token.tag_ == "VB" and (previous == "to" or token.dep_ == "xcomp"):
        return "infinitive"
    if token.tag_ == "VB" and not any(
        c.dep_ in ("nsubj", "nsubjpass", "aux") for c in token.children
    ):
        return "imperative"
    return "finite"


def event_window(sentence, var, context=CONTEXT):
    """(first, last) 1-based: the words aligned to `var` and `context` words before them, or None."""
    first, last = sentence.align.get(var, (0, 0))
    if not first or not 1 <= first <= last <= len(sentence.text.split()):
        return None
    return max(1, first - context), last


def rewrite_span(sentence, var, change, writer, max_extra_words=4):
    """(new_text, report): the words of the event (its aligned words and the `CONTEXT` words before them)
    are replaced by what the model writes for `change` (a key of CHANGES). The rest of the sentence is
    never shown for rewriting and is copied verbatim. report = {ok, why, window, old, new}."""
    window = event_window(sentence, var)
    if window is None:
        return sentence.text, {"ok": False, "why": "the node has no aligned words"}
    words = sentence.text.split()
    old = " ".join(words[window[0] - 1 : window[1]])
    form = verb_form(sentence.text, window[1])
    examples = EXAMPLES[change].get(form) or EXAMPLES[change]["finite"]
    shots = [(_request(change, before), after) for before, after in examples]
    reply = writer(SYSTEM, _request(change, old), shots=shots)
    new = _fit(_first_line(reply), old, words[window[0] - 2] if window[0] > 1 else "")
    if not new or len(new.split()) > len(old.split()) + max_extra_words:
        return sentence.text, {"ok": False, "why": f"unusable reply {reply!r}", "old": old}
    if not CUES[change].search(
        new
    ):  # a small model may answer with an antonym ("Inhale") or the wrong tense
        return sentence.text, {
            "ok": False,
            "why": f"the reply does not {change}: {new!r}",
            "old": old,
        }
    text = replace_span(sentence.text, window, new)
    return text, {"ok": True, "why": "", "window": window, "old": old, "new": new}


def plain_rewrite(sentence, old_words, change, writer):
    """The baseline: the model rewrites the whole sentence."""
    reply = writer(
        SYSTEM_SENTENCE,
        f'Sentence: {sentence.text}\nChange only the event "{old_words}": {CHANGES[change]}. '
        "Keep every other word exactly as it is.",
        max_new_tokens=80,
    )
    return _first_line(reply, strip_stop=False)


def delete_nodes(sentence, removed):
    """(new_text, report): delete the words aligned to the removed nodes. `removed` is a set of
    variables (the nodes `graph_ops.remove_subgraph` takes out). Nodes with no aligned words are
    listed in report["unaligned"]: the text may still say what they stood for."""
    words = sentence.text.split()
    drop, unaligned = set(), []
    for var in removed:
        first, last = sentence.align.get(var, (0, 0))
        if first and 1 <= first <= last <= len(words):
            drop.update(range(first - 1, last))
        elif sentence.nodes.get(var) not in ("name", "and", "or"):
            unaligned.append(var)
    if drop:
        drop |= _left_over(sentence.text, drop)
    if not drop:
        return sentence.text, {
            "ok": False,
            "why": "no removed node has aligned words",
            "unaligned": unaligned,
        }
    kept = []
    for i, word in enumerate(words):
        if i not in drop:
            kept.append(word)
            continue
        stop = re.search(r"[.,;:!?)\"']+$", word)  # punctuation written on the deleted word stays
        if stop and kept and not kept[-1][-1:] in ".!?":
            kept[-1] = kept[-1].rstrip(",;:") + stop.group()
    return _tidy(" ".join(kept)), {
        "ok": True,
        "why": "",
        "deleted": len(drop),
        "unaligned": unaligned,
    }


def _left_over(text, drop):
    """Word positions (0-based, over text.split()) that only made sense with the deleted words, read from the
    syntax of the text: what depends on a deleted word ("a", "severely" of a deleted noun or verb), and a
    preposition or conjunction all of whose objects are deleted ("with" of "with security cameras").
    """
    from graph_editing.routing.tool_select import _nlp

    doc = _nlp()(text)
    starts, position = [], 0
    for word in text.split():
        position = text.index(word, position)
        starts.append(position)
        position += len(word)
    word_of = {}
    for token in doc:
        word_of[token.i] = max((i for i, a in enumerate(starts) if a <= token.idx), default=0)
    gone = {t.i for t in doc if word_of[t.i] in drop}
    grew = True
    while grew:
        grew = False
        for token in doc:
            if token.i in gone or token.dep_ == "ROOT":
                continue
            children = list(token.children)
            dependent = token.head.i in gone and (
                token.dep_ == "poss"
                or token.pos_
                in (
                    "DET",
                    "ADJ",
                    "ADV",
                    "ADP",
                    "NUM",
                    "PART",
                    "SCONJ",
                    "CCONJ",
                )
            )
            carrier = (
                token.pos_ in ("ADP", "CCONJ", "SCONJ")
                and children
                and all(c.i in gone or c.is_punct for c in children)
            )
            joined = [c for c in token.head.children if c.dep_ == "conj"]
            lonely = token.pos_ == "CCONJ" and joined and all(c.i in gone for c in joined)
            if dependent or carrier or lonely:
                gone.add(token.i)
                grew = True
    return {word_of[i] for i in gone} - drop


def removed_nodes(sentence, var):
    """The variables `remove_subgraph` takes out with `var` (the node and what hangs below it)."""
    graph, report = graph_ops.remove_subgraph(sentence.graph, var)
    if not report["ok"]:
        return set()
    import penman

    after = {s for s, r, t in penman.decode(graph).triples if r == ":instance"}
    return set(sentence.nodes) - after


def _fit(new, old, previous_word):
    """The reply written to take the place of `old`: it keeps the capital of a sentence-initial word and
    does not repeat the word that stands right before the window."""
    words = new.split()
    if words and previous_word and words[0].lower() == previous_word.lower().strip(",.;:"):
        words = words[1:]
    if words and old[:1].isupper() and words[0][:1].islower():
        words[0] = words[0][:1].upper() + words[0][1:]
    return " ".join(words)


def _first_line(reply, strip_stop=True):
    """The first line of the reply without quotes (and, for a few words, without a final stop)."""
    line = reply.strip().splitlines()[0] if reply.strip() else ""
    ends = "\"'`." if strip_stop else "\"'`"
    return re.sub(rf"^[\"'`]+|[{re.escape(ends)}]+$", "", line.strip()).strip()


def _tidy(text):
    """Punctuation left behind by deleted words: ", ,", a comma before the final stop, a capital."""
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r"([,;:])\s*([,;:])", r"\1", text)
    text = re.sub(r"^[,;:]\s*", "", text)
    text = re.sub(r"[,;:]\s*([.!?])$", r"\1", text)
    return (text[:1].upper() + text[1:]).strip()
