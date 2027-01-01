# Alignment guidelines (v1.1, 2027-01-01)

How every node of a v2 sentence graph is linked to the words of its sentence. The UMR 0.9 guidelines do
not define alignments; the rules below follow what the release's human alignments do (226 gold
sentences, 2,069 nodes, counted in `umr_data/`). They depart from the release where the release is
inconsistent and one choice serves the project better, and those departures are marked **(choice)**.

The aim is the one the editor needs: from a node, find the words that express it, and from a word,
find its node.

## Format
- **AL1. Units.** Spans index the stored `tokens` of the sentence (punctuation and clitics apart:
  `is n't`, `that 's`). They are 1-indexed and inclusive: `[3, 4]` = tokens 3 and 4. `[0, 0]` = no word.
- **AL2. One contiguous span per node (choice).** The release allows several spans per node, but only
  6 of its 2,069 nodes use more than one. When a concept is split across the sentence ("have ...
  imposed", "turned it off"), align the word that carries the meaning (`imposed`, `turned`).
- **AL3. Every node has an entry.** Attributes (`:polarity`, `:aspect`, `:quant` values, ...) are not
  nodes and are not aligned.

## What to align
- **AL4. Events and ordinary concepts: the content word.** Align the main verb, noun or adjective, not
  auxiliaries, `to`, or articles: `has been sold` -> `sold`; `the decision` -> `decision`. Derived or
  negated forms go to the node they express: `unhappy` -> `happy-01`, `inability` -> `possible-01`.
- **AL5. Multi-word concepts.** If the concept is written with several adjacent words, the span covers
  all of them: `a few` -> `a-few`, `as well` -> `as-well`, `there were` -> `exist-91`.
- **AL6. Named entities: entity and name share the span (choice).** The entity node (`person`,
  `country`, `organization`, ...) and its `name` node both get the full name, without the article:
  `the Red Cross` -> `[2, 3]` for `organization` and for `name`. The release does both things; sharing
  the span lets an edit of the name find its words directly.
- **AL7. Pronouns and other referring words.** A node with `:refer-person` is aligned to the pronoun
  that introduces it in the graph, that is, the one filling the role where the node first appears
  (normally the subject before an object or a reflexive): in `I never considered myself ...` the
  person node goes to `I`. Possessives (`my wife`) do not add a node; if the person node has no other
  word in the sentence, it takes the possessive.
- **AL8. Composite entities take the whole expression; their parts keep their own words.**
  `date-entity` -> the whole date (`Feb 17 , 2006`); `temporal-quantity`, `monetary-quantity`,
  `distance-quantity` -> number and unit (`three years`); the unit node (`year`) -> the unit word.
  These are the only nodes whose span may contain another node's span.
- **AL9. Abstract predicates (`-91`, `-92`).** Align to the word that expresses them, if there is one:
  the copula for `identity-91` and `have-mod-91` (`is`), `have` for `have-91`, `like` for
  `resemble-91`, `include` / `among` for `include-91`, `more` / `-er` words for `have-degree-91`
  (the comparative word). The role noun of `have-org-role-92` / `have-rel-role-92` (`president`,
  `wife`) belongs to the role node, so the `-92` node is `[0, 0]` unless a separate word expresses it.
- **AL10. Connectives.** `and`, `or`, `but-91`, `contrast-91`, `cause-01`, `because`, `if`, `until`,
  ... -> their word. A list without a conjunction: align `and` to the last comma.
- **AL11. Modal and phasal words** that are nodes in the graph (`possible-01` for `can`,
  `obligate-01` for `must`, `start-01` for `began`) -> that word.

## What not to align
- **AL12. Nodes without a word are `[0, 0]`.** Implicit participants (the subject of an imperative or
  of an infinitive), `thing` / `person` nodes added by the annotation (`what`, `who` are words and do
  get aligned), abstract predicates without a cue word, `-92` nodes, and `amr-unknown` when no question
  word exists. Do not force a span.
- **AL13. Punctuation is never aligned**, except the comma of AL10 and a quotation colon that is the
  only expression of a speech event.
- **AL14. A word belongs to at most one node**, except the shared span of AL6 and the containing spans
  of AL8. If two nodes compete for the same word, the node whose concept matches it keeps it.
- **AL15. Repeated words.** If a word occurs several times, align the occurrence that plays the
  node's role in the sentence, not the first one by default.

## Clarifications (v1.1): how the reviewed data applies the rules
- **AL6** holds also when a common noun of the same type stands apart: in `the bus Takaz`, the entity and `name` both take `Takaz`.
- **Demonyms** (`Germans`, `American`): the word goes to the node that it denotes. If that is the `person`, the country and its name are `[0, 0]`; if it
  is the country (`American actor`), country and name share it.
- **Comparison:** `have-degree-91` is `[0, 0]` when `more` / `most` / `as` has its own node or the word is an inflected adjective. A `more` / `most` node
  takes the word, and is `[0, 0]` when only `-er` / `-est` expresses it.
- **Nouns with an event inside** (`protesters` = `person :ARG0-of protest-01`): the word goes to the event and `person` is `[0, 0]`.
- **Phrasal verbs:** the span has the verb and the particle when they are adjacent (AL5), only the verb when they are not (AL2).
- **One word for several nodes** (`cornfield`, `anything`): the head or the event takes it; a part with no word of its own is `[0, 0]`.

## For a reviewer (model or person)
Check only the spans; never change the graph or the tokens. Report each correction as
`variable: old -> new, rule`, for example `s1p: [4,4] -> [1,1], AL7`. If the graph itself looks wrong,
note it as `graph?` and do not align around the error.
