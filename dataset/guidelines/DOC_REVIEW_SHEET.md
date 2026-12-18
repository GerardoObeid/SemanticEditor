# Document level: rules for annotators, checkers and judges (v1.2)

Condensed from section 7 of OUR_GUIDELINES.md (DL1-DL10, amendment 2026-12-10) and from what the
6-document pilot got wrong. The sentence graphs are final: you link their nodes, you never change
them. If a sentence graph looks wrong, write a `sentence_flags` item (below) and go on.

Format: variables are `s<k>...`, unique in the document (k = sentence number). Use only variables
of the packet's view. EVENT = a node marked EVENT in the view; ENTITY = any other node.

## 1. Temporal (DL1, DL2)
- No document-creation-time node (DL1).
- Every event except ONE root (the first main event of the document) has exactly one link
  `{"event": X, "rel": R, "other": Y}`, read "X happens R Y"; R is `before`, `after`, `overlap` or
  `contained` (X lies inside the time of Y). The links form one tree.
- The anchor Y is FIXED BY PROGRAM (doc_skeleton.py), so the same graph always gets the same tree:
  - a subordinate event (argument, purpose, cause, condition, manner, relative clause: any event
    with an event above it in its sentence graph) -> the nearest event above it. Never moved.
  - the first main event of a sentence -> the first main event of the previous sentence that has
    one; a further main event of the same sentence (coordination) -> the main event before it.
  - You may move a MAIN event's anchor to an earlier event only when a time word or an explicit
    reference of its sentence points there ("the next day" after the hearing of s5, "in 1983"
    against the 1983 event, "this decision"): write it in `anchor_overrides`
    (`{"event", "reason": "the words"}`). Without such words, keep the rule anchor.
  Your job is the RELATION to the given anchor.
- Choosing R, in this order:
  1. explicit order words and dates decide ("before diving in" = the diving is AFTER the
     understanding; a 2013 film is before a 2016 film);
  2. tense: a past perfect ("had no idea") happened before the past event it is told against;
     reported speech: what was said happened before or overlaps the saying, as the tense says;
  3. phasal verbs: the content of `start`/`begin` OVERLAPS the start (it begins there, it is not
     inside it); the content of `stop`/`finish`/`end` is BEFORE the stopping; `continue` overlaps;
  4. steps of instructions, a recipe or a how-to follow each other: `after`;
  5. a state that holds while another event happens: `overlap`; an event inside a longer
     state or period: `contained`.
  `overlap` is never a default; if nothing above decides, use the reading order (`after`).
- Unreal events (negated, wanted, hypothetical, questioned) still get a link, to the event that
  introduces them (want, plan, if-clause...), usually `after` (wanted, planned) or `overlap`.

## 2. Modal (DL3, DL6), UMR-shaped since v1.2
- Sources ("conceivers") are `author`, `null-conceiver`, or an ENTITY node: the one who says,
  writes, thinks, believes, wants, fears... (the `:ARG0` of the speech or belief event, or the
  person of "according to X").
- The program makes the links: every event gets `author`, or the conceiver of the speech/belief
  event whose content it is (the packet's `conceiver_candidates`; `null-conceiver` when no speaker
  is expressed: "it is reported that..."). Each conceiver gets `(author :full-affirmative X)`, or a
  link from the outer conceiver for a report inside a report.
- You only CORRECT sources, in `conceivers`: `{"event": e, "conceiver": c}`:
  - a candidate that is wrong (the event is not part of what c says or believes) -> `author`;
  - a missed source: "according to him", "in her view", a quote without a verb of saying,
    a content clause the rule did not reach. For a conceiver the rule did not know, give its
    parent in `conceiver_parents` (`{"s8p": "author"}`) if it is not author.
- Strength is NEVER chosen here, except for an event that has none in its graph: give it in
  `missing_strength` (`{"event", "strength"}`), relative to its source, by the sentence rule X3:
  assertion `full-affirmative`; must/should, imperative, purpose `partial-affirmative`; may/can,
  conditional, question, want/hope/fear complement `neutral-affirmative`; negated -> the negative
  value. These values are written back into the sentence graphs.
- If you think a graph's strength (or anything else in a graph) is wrong, do not change it: add
  `{"node": v, "field": "modal-strength"|"concept"|"role"|..., "current": ..., "proposed": ...,
  "why": "<= 15 words"}` to `sentence_flags`. The sentence judge decides; both levels then agree.

## 3. Coreference (DL4) and event reference (DL8)
- `coref`: chains of ENTITY nodes from at least two sentences that denote the SAME individual
  thing: a repeated name; a pronoun and its antecedent (also `it` before its noun, if the text
  makes it clear); a definite description and its antecedent ("this USP", "these rough
  drawings", "its chair" -> the committee). The addressee `you` of a how-to or a letter IS one
  entity: chain the 2nd-person nodes. Generic or merely similar things are not chained ("a
  court" and "the Court" only if the same court); two holders of one office are different.
- Same name does not always mean the same entity: check every `same_name_groups` item.
- `same_event`: nodes of different sentences that refer to the same event (a verb, its
  nominalisation "the launch", "post-launch", or "it/this/that/you did it" standing for it). The
  earliest member is an EVENT. A node is in at most one chain of either kind. A requested stay and
  a granted stay are different events.

## 4. Cross-sentence relations (DL7)
- `relations`: `{"rel": "cause"|"condition"|"contrast", "from": e1, "to": e2, "cue": "exact
  words"}` only between events of DIFFERENT sentences and only with an explicit cue (so,
  therefore, as a result, because of this, otherwise, however, but at the start of a sentence, or a
  predicate like "lead to"). `cause`: e1 is the effect. `contrast`: from the later to the earlier
  event. No cue, no link.

## 5. Not defects (never flag)
The absence of a document-creation-time node; `null-conceiver`; a chain that leaves out an
uncertain mention; anchoring to the governing event instead of a sentence-level neighbour; any
choice section 1 allows.
