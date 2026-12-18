"""Adding content the document does not have yet.

A request such as "also include that the reason of the delay is because last class we were delayed"
names no node to change: the content is new. It is previewed as a NEW SENTENCE, in two general steps:

1. `statement`: a very small local model turns the instruction into one standalone sentence in the voice of
   the document (the instruction's own words and facts, nothing added).
2. `anchor`: the new sentence goes after the sentence whose whole meaning is closest to it (dense
   embeddings of full sentences, not matches on single words such as "class").

Nothing is parsed here (the parser is too slow for a preview): `/insert` parses the sentence when the user
applies the edit. The item says where and what; the graph of the new sentence is made then.
"""

AMBIGUOUS = 0.03  # the two closest sentences differ by less than this: the place is a choice

SYSTEM = (
    "You turn an instruction to add something to a text into the sentence to add. Write exactly one "
    "plain sentence that states the new fact, in the same person and tense as the text. Use only the "
    "facts in the instruction. Do not mention the instruction. If the instruction has a pronoun "
    "(she, he, they, it, this) and the context says who or what it is, write that name instead. "
    "If the instruction gives no fact to add, or a pronoun could be several things in the context, "
    "reply with the single word UNCLEAR."
)

SHOTS = [
    (
        "Context: The mayor opened the bridge on Monday.\nNames: the mayor\nInstruction: Also mention that it failed twice.",
        "The bridge failed twice.",
    ),
    (
        "Context: We planned the opening for May.\nNames: -\nInstruction: Add that the opening was delayed because of the "
        "rain the day before.",
        "The opening was delayed because it rained the day before.",
    ),
    (
        "Context: Maria took the train to Lyon.\nNames: Maria, Lyon\nInstruction: Add that she bought a ticket online.",
        "Maria bought a ticket online.",
    ),
    (
        "Context: The files are stored on the server.\nNames: -\nInstruction: well yes the files are copied "
        "it can also change because of the links so add that",
        "The files are copied, and they can also change because of the links.",
    ),
    (
        "Context: The council met on Friday.\nNames: -\nInstruction: Add a detail about the council.",
        "UNCLEAR",
    ),
    (
        "Context: Ana met Lucia at the station.\nNames: Ana, Lucia\nInstruction: Add that she left early.",
        "UNCLEAR",
    ),
]


def states_content(clause, declarative_only=False):
    """True when the clause is not a command to edit but says something: a declarative sentence ("the
    professor was present"), or a request whose object is a "that" clause ("can you add that I am excited").
    Decided from the syntax of the clause, not from its words."""
    from graph_editing.routing.tool_select import _nlp

    doc = _nlp()(clause)
    roots = [t for t in doc if t.dep_ == "ROOT"]
    if not roots:
        return False
    root = roots[0]
    if not declarative_only and any(
        t.dep_ == "ccomp" and any(c.dep_ == "mark" and c.lower_ == "that" for c in t.children)
        for t in doc
        # an imperative verb; or the first word of the request when the tagger took it for a name
        # ("Mention that ..." is read as a proper noun because it starts with a capital)
        if (t.head.pos_ == "VERB" and t.head.tag_ in ("VB", "VBP"))
        or (t.head.i == 0 and t.head.dep_ == "ROOT")
    ):
        return True  # "... add that <content>": the content is the clause after "that"
    has_subject = any(c.dep_ in ("nsubj", "nsubjpass", "expl") for c in root.children)
    asks = clause.rstrip().endswith("?") or any(
        c.dep_ == "nsubj" and c.lower_ == "you" for c in root.children
    )
    return has_subject and root.tag_ != "VB" and not asks


def writing_context(document, after, window=2):
    """(text, names, people) the writer sees: the sentence the new one would follow and the one before it,
    the names of the entities of those sentences (the referents a pronoun can point to), and which of
    them are people."""
    first = max(0, after - window + 1)
    sentences = document.sentences[first : after + 1]
    names, people = [], []
    for sentence in sentences:
        for var, name in sentence.names.items():
            if name not in names:
                names.append(name)
            if sentence.nodes.get(var) == "person" and name not in people:
                people.append(name)
    return " ".join(s.text for s in sentences), names, people


def statement(prompt, document, writer, after=None):
    """The sentence to add, written by the model from the instruction and a little of the document around
    the place it goes; None if the reply is unusable or the model says the request is unclear (no fact to
    add, or a pronoun that could be several things)."""
    context, names, people = ("", [], [])
    if after is not None:
        context, names, people = writing_context(document, after)
    reply = writer(
        SYSTEM,
        f"Context: {context or '-'}\nNames: {', '.join(names) or '-'}\nInstruction: {prompt}",
        max_new_tokens=48,
        shots=SHOTS,
    )
    line = (reply or "").strip().splitlines()[0].strip() if (reply or "").strip() else ""
    line = line.strip("\"'")
    if line.upper().rstrip(".") == "UNCLEAR":
        return UNCLEAR
    if len(line.split()) < 3 or len(line.split()) > 40:
        return None
    return line if line.endswith((".", "!", "?")) else line + "."


UNCLEAR = object()  # the writer says the request lacks the fact, or the referent of a pronoun


def anchor(document, text, embedder, query_prefix="", clause=""):
    """(index of the sentence the new one should follow, similarity of each sentence)."""
    texts = [s.text for s in document.sentences]
    vectors = embedder.encode(
        [query_prefix + text, query_prefix + (clause or text)] + texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
    )
    # the new sentence says what is added; the clause also keeps where ("continuing with my weekend")
    similarity = ((vectors[2:] @ vectors[0] + vectors[2:] @ vectors[1]) / 2).tolist()
    return max(range(len(texts)), key=similarity.__getitem__), similarity


def _named_position(targets):
    """The sentence the request itself points to by position ("at the end", "after the first"), when
    the router grounded exactly one."""
    named = {
        t.sent_idx
        for t in targets
        if t.role in ("direct", "anchor") and any(r.startswith("position:") for r in t.reasons)
    }
    return named.pop() if len(named) == 1 else None


EXTEND_SYSTEM = (
    "You add one new fact to a sentence. Rewrite the sentence so that it also says the fact. Keep every "
    "word of the sentence, in the same order; only insert words. Write one sentence and nothing else."
)
EXTEND_SHOTS = [
    (
        "Sentence: We are going to travel to Spain.\nFact: We will visit Madrid.",
        "We are going to travel to Spain and visit Madrid.",
    ),
    (
        "Sentence: She works at Google.\nFact: The office is in Zurich.",
        "She works at Google in Zurich.",
    ),
]


def _words(text):
    return [w.strip(".,;:!?\"'()").lower() for w in text.split() if w.strip(".,;:!?\"'()")]


def keeps_every_word(old, new):
    """True when the words of `old` appear in `new` in the same order (only insertions were made)."""
    rest = iter(_words(new))
    return all(word in rest for word in _words(old))


def inserted_words(old, new):
    """The words `new` adds to `old` (the rest is `old`, in order)."""
    rest, kept, extra = iter(_words(new)), [], []
    wanted = _words(old)
    position = 0
    for word in _words(new):
        if position < len(wanted) and word == wanted[position]:
            position += 1
        else:
            extra.append(word)
    return extra


def repeats_the_sentence(old, new, min_length=4):
    """True when the inserted words say again a content word the sentence already has."""
    known = set(_words(old))
    return any(w in known and len(w) >= min_length for w in inserted_words(old, new))


def _anchored_entity(document, targets):
    """(sentence index, node) of a named entity of the document that the request names, when exactly
    one node holds it: the content then hangs from that node."""
    found = {
        (t.sent_idx, var)
        for t in targets
        if t.role == "direct" and any(r.startswith("entity:") for r in t.reasons)
        for var in t.nodes
    }
    return found.pop() if len(found) == 1 else None


def extend(document, text, anchor, writer):
    """One preview item that adds the fact to the sentence of `anchor`, or None when the model's
    sentence does not keep every original word."""
    from graph_editing.graph.text_patch import text_patches

    index, var = anchor
    sentence = document.sentences[index]
    reply = writer(
        EXTEND_SYSTEM,
        f"Sentence: {sentence.text}\nFact: {text}",
        max_new_tokens=60,
        shots=EXTEND_SHOTS,
    )
    new = (
        (reply or "").strip().splitlines()[0].strip().strip("\"'") if (reply or "").strip() else ""
    )
    if (
        not new
        or new == sentence.text
        or not keeps_every_word(sentence.text, new)
        or repeats_the_sentence(sentence.text, new)
    ):
        return None
    return {
        "kind": "extend",
        "op": {"tool": "extend_sentence", "node": var, "args": {}},
        "index": index,
        "sid": sentence.sid,
        "var": var,
        "concept": sentence.nodes.get(var, ""),
        "before": {"text": sentence.text, "graph": sentence.graph},
        "after": {"text": new, "graph": None},
        "fact": text,
        "graph_diff": None,
        "text_patches": text_patches(sentence.text, new),
        "verified": None,
        "report": {"ok": True, "notes": ["the graph of the sentence is parsed again when applied"]},
    }


def _grounded_sentence(targets, margin=0.5):
    """The one sentence the router grounded the request on (a concept, a word or an entity of the request is
    in it), when it is clearly better than the others: the new fact is placed next to what it is about.
    """
    found = {}
    for t in targets:
        if t.role == "direct" and any(
            r.split(":")[0] in ("concept", "text", "entity") for r in t.reasons
        ):
            found[t.sent_idx] = max(found.get(t.sent_idx, 0), t.score)
    ranked = sorted(found.items(), key=lambda kv: -kv[1])
    if ranked and (len(ranked) == 1 or ranked[0][1] - ranked[1][1] >= margin):
        return ranked[0][0]
    return None


def already_said(document, text, coverage=0.8):
    """Index of a sentence that already has every content word of `text` (lemmas, no stop words), else None.
    A sentence that says the same thing in other words is not found: this catches the plain repetition.
    """
    from graph_editing.routing.tool_select import _nlp

    def lemmas(value):
        return {
            t.lemma_.lower() for t in _nlp()(value) if (t.is_alpha or t.like_num) and not t.is_stop
        }

    wanted = lemmas(text)
    if len(wanted) < 2:
        return None
    for sentence in document.sentences:
        if len(wanted & lemmas(sentence.text)) / len(wanted) >= coverage:
            return sentence.idx
    return None


def nearby_people(document, after, limit=4, reach=12):
    """People the text names, nearest first, looking back from sentence `after` (then forward when nothing
    is behind it): [(name, sentence index)]. A short name that is part of a longer one of the same
    document ("Derzis" in "Diane Derzis") is the same person and shows once, as the longer name."""
    order = list(range(after, max(-1, after - reach), -1)) or []
    order += list(range(after + 1, min(len(document.sentences), after + 1 + reach)))
    people = []  # (name, nearest sentence index), in the order met
    for index in order:
        sentence = document.sentences[index]
        for var, name in sentence.names.items():
            if sentence.nodes.get(var) == "person":
                people.append((name, index))
    names = {  # every person the document names, not only the ones in reach
        name
        for sentence in document.sentences
        for var, name in sentence.names.items()
        if sentence.nodes.get(var) == "person"
    }

    def longest(name):  # "Derzis" is "Diane Derzis" when the document has the longer name
        words = set(name.lower().split())
        longer = [o for o in names if words < set(o.lower().split())]
        return max(longer, key=len) if longer else name

    result = []
    for name, index in people:
        full = longest(name)
        if full not in [r for r, _ in result]:
            result.append((full, index))
    return result[:limit]


def with_name(prompt, name):
    """The prompt with its first gendered third-person pronoun replaced by `name` (None if it has none)."""
    from graph_editing.routing.tool_select import _nlp

    for token in _nlp()(prompt):
        if (
            token.pos_ == "PRON"
            and "3" in token.morph.get("Person")
            and set(token.morph.get("Gender")) & {"Masc", "Fem"}
        ):
            return prompt[: token.idx] + name + prompt[token.idx + len(token.text) :]
    return None


def contained_sentence(document, text, coverage=0.8):
    """Index of a sentence whose every content word is in `text`, when `text` says more than it: the new
    material completes that sentence ("The file is copied, and it can also change") instead of standing
    next to it. None when no sentence is contained, or `text` says no more than the sentence."""
    from graph_editing.routing.tool_select import _nlp

    def lemmas(value):
        return {
            t.lemma_.lower() for t in _nlp()(value) if (t.is_alpha or t.like_num) and not t.is_stop
        }

    wanted = lemmas(text)
    best = None
    for sentence in document.sentences:
        have = lemmas(sentence.text)
        if len(have) < 2 or len(wanted - have) < 2:
            continue
        share = len(have & wanted) / len(have)
        if share >= coverage and (best is None or share > best[0]):
            best = (share, sentence.idx)
    return best[1] if best else None


JUDGE_SYSTEM = (
    "You compare two statements. Answer with one word: SAME if the second statement says what the first "
    "already says (even in other words), OPPOSITE if it says the contrary, MORE if the first says part of it "
    "but the second adds a new fact, or NEW if the first does not say it."
)
JUDGE_SHOTS = [
    (
        "First: The mayor opened the bridge on Monday.\nSecond: The bridge was opened by the mayor.",
        "SAME",
    ),
    (
        "First: The mayor opened the bridge on Monday.\nSecond: The mayor did not open the bridge.",
        "OPPOSITE",
    ),
    (
        "First: The mayor opened the bridge on Monday.\nSecond: The bridge was opened in 2019.",
        "MORE",
    ),
    ("First: The mayor opened the bridge on Monday.\nSecond: The park has a new fountain.", "NEW"),
]


def judge(document, text, writer, ranked, neighbours=3):
    """("same" | "opposite", sentence index) or None: the small model reads the new statement against its
    closest sentences, one closed question each. Embeddings find the neighbours but cannot tell a repeat from a
    new fact about the same thing (measured: repeated and new statements have the same similarity), so the
    model decides. "same" needs two of the three neighbours to agree (one is often wrong); "opposite" is taken
    from the closest sentence only. Measured on 11 statements of one document, so only a first check.
    """
    votes = []
    for index in ranked[:neighbours]:
        reply = writer(
            JUDGE_SYSTEM,
            f"First: {document.sentences[index].text}\nSecond: {text}",
            max_new_tokens=4,
            shots=JUDGE_SHOTS,
        )
        votes.append((reply or "").strip().upper().split()[:1])
    words = [v[0].strip(".,") if v else "" for v in votes]
    if words and words[0] == "OPPOSITE":
        return "opposite", ranked[0]
    same = [ranked[i] for i, w in enumerate(words) if w == "SAME"]
    if len(same) >= 2:
        return "same", same[0]
    return None


def partly_said(document, text, share=0.66, most_new=3):
    """Index of the sentence that already says most of `text` and lacks only a little ("The building was sold in
    2023" against "... the building had been sold"): the missing words are a detail of that sentence, so it is
    extended, not repeated. None when no sentence has `share` of the content words of `text`, or when more
    than `most_new` of them are missing."""
    from graph_editing.routing.tool_select import _nlp

    def lemmas(value):
        return {
            t.lemma_.lower() for t in _nlp()(value) if (t.is_alpha or t.like_num) and not t.is_stop
        }

    wanted = lemmas(text)
    best = None
    for sentence in document.sentences:
        have = lemmas(sentence.text)
        missing = wanted - have
        found = len(wanted) - len(missing)
        if wanted and found / len(wanted) >= share and 0 < len(missing) <= most_new:
            if best is None or found > best[0]:
                best = (found, sentence.idx)
    return best[1] if best else None


def opposite(document, text, index):
    """True when sentence `index` and `text` say the same with opposite polarity: one is negated and the
    other is not (read from the negation in the words and `:polarity -` in the graph)."""
    from graph_editing.routing.tool_select import _nlp

    negated_text = any(t.dep_ == "neg" for t in _nlp()(text))
    sentence = document.sentences[index]
    negated_graph = any(a.get(":polarity") == "-" for a in sentence.attrs.values())
    return negated_text != negated_graph


def plan(document, prompt, writer, embedder, query_prefix="", targets=()):
    """(previews, status, note). One preview item of kind "insert": {after, text, similarity}."""
    if writer is None:
        return [], "needs_arguments", "adding content needs the small language model (writer)"
    # where the new sentence is likely to go, before it is written: the writer reads the text around it
    guess = _named_position(targets)
    if guess is None:
        guess = _grounded_sentence(targets)
    if guess is None:
        guess = anchor(document, prompt, embedder, query_prefix, clause=prompt)[0]
    who = None
    if (
        with_name(prompt, "x") is not None
    ):  # "she"/"he": the person is searched, not guessed by the writer
        people = nearby_people(document, guess)
        if not people:
            return (
                [],
                "needs_arguments",
                "the request names a person only by a pronoun and the text has no person to point to; say who",
            )
        who = {"chosen": people[0][0], "candidates": [n for n, _ in people]}
        prompt = with_name(prompt, who["chosen"])
    text = statement(prompt, document, writer, after=guess)
    if text is UNCLEAR:
        return (
            [],
            "needs_arguments",
            "the request does not say what to add, or who or what a pronoun in it refers to; say it in the request",
        )
    if text is None:
        return [], "needs_arguments", "the sentence to add could not be written from the request"
    anchored = _anchored_entity(document, targets)
    if anchored is not None:
        item = extend(document, text, anchored, writer)
        if item is not None:
            return [item], "ready", "add the detail to the sentence of the entity it is about"
    inside = contained_sentence(document, text)
    if inside is not None:
        sentence = document.sentences[inside]
        var = next(iter(sentence.nodes), None)
        item = extend(document, text, (inside, var), writer) if var else None
        if item is not None:
            return (
                [item],
                "ready",
                f"the new text completes sentence {inside + 1}: it is added there",
            )
    partly = partly_said(document, text)
    if partly is not None and not opposite(document, text, partly):
        sentence = document.sentences[partly]
        var = next(iter(sentence.nodes), None)
        item = extend(document, text, (partly, var), writer) if var else None
        if item is not None:
            return (
                [item],
                "ready",
                f"sentence {partly + 1} says most of this: the rest is added there",
            )
    after, similarity = anchor(document, text, embedder, query_prefix, clause=prompt)
    named = _named_position(targets)
    grounded = _grounded_sentence(targets) if named is None else None
    if named is not None:
        after = named
    elif grounded is not None:
        after = grounded
    said = already_said(document, text)
    ranked = sorted(range(len(similarity)), key=similarity.__getitem__, reverse=True)
    verdict = None
    if said is None and partly is None:
        verdict = judge(document, text, writer, ranked)
        if verdict is not None and verdict[0] == "same":
            said = verdict[1]
    if said is None and partly is not None:
        said = partly  # most of it is there and the detail could not be added to that sentence
    item = {
        "kind": "insert",
        "op": {"tool": "insert_sentence", "after": after},
        "index": after + 1,
        "after": {"text": text, "graph": None},
        "before": {"text": None, "graph": None},
        "follows": document.sentences[after].text,
        "similarity": [round(s, 3) for s in similarity],
        "candidates": [{"after": i, "similarity": round(similarity[i], 3)} for i in ranked[:3]],
        "ambiguous": named is None
        and grounded is None
        and len(ranked) > 1
        and similarity[ranked[0]] - similarity[ranked[1]] < AMBIGUOUS,
        "placed_by": (
            "the request names the position"
            if named is not None
            else "the sentence the request is about" if grounded is not None else "meaning"
        ),
        "already_in_document": said,
        "graph_diff": None,
        "text_patches": [],
        "verified": None,
        "report": {"ok": True, "notes": ["the graph of the new sentence is parsed when applied"]},
    }
    if who is not None:
        item["who"] = who
        if said is None:
            note = f"'{who['chosen']}' was taken for the pronoun" + (
                f"; other people nearby: {', '.join(who['candidates'][1:])}"
                if len(who["candidates"]) > 1
                else ""
            )
            return [item], ("needs_choice" if len(who["candidates"]) > 1 else "ready"), note
    if (said is not None and opposite(document, text, said)) or (
        verdict is not None and verdict[0] == "opposite"
    ):
        said = verdict[1] if verdict is not None and verdict[0] == "opposite" else said
        item["contradicts"] = said
        return (
            [item],
            "needs_choice",
            f"sentence {said + 1} says the opposite; negate that sentence instead of adding a contradiction, or add it anyway",
        )
    if said is not None:
        return (
            [item],
            "needs_choice",
            f"sentence {said + 1} already says this; add it anyway or leave the document as it is",
        )
    return [item], "ready", "add a new sentence after the closest sentence in meaning"
