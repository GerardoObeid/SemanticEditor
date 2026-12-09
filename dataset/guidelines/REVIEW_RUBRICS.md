# Review rubrics (2026-11-25): what a reviewer, a judge or a repairer must check

Compact digest of `OUR_GUIDELINES.md` (which stays the authority; the Amendments at its end override older text). Built from the 218 findings of six specialists on 40 sentences that the GPT-5.4 judge had left "clean": 37 of the 40 needed a fix, almost always a rule that the judge prompt did not contain. Use one rubric at a time.

## 1 Coverage and attachment
- Every content word and relation between clauses is in the graph; nothing is invented (R10: no implicit participant except the imperative subject and control).
- Not annotated on purpose: modals and tense auxiliaries (R13, "contract layer"), discourse markers (R13), headings and list markers ("Conclusion:", "Step 5:", S1), hedge/focus adverbs `possibly, probably, perhaps, simply, just, merely, even` (X5: they are not nodes, no `possible-01`), affix negation, `rather than`.
- A modifier or clause hangs on the node it modifies. A role is used once per node (R1: no two `:ARG1` on one event, no self-loop `X :ARG1-of E` with `:ARG0 X`: choose one direction, `X :ARG0-of E`).
- A re-used variable means the same entity; two nodes for one entity are a duplicate.

## 2 Frames, senses and roles
- Sense must fit the roles (C10). `lemma-00` ONLY if PropBank has no sense of that lemma (C11): check `propbank/data/frames.jsonl` first (`cohost-01`, `hang_out-06`, `alarm-01` exist). An inflected form (`exciting-00`) is never a concept.
- Adjectives/adverbs that are not events take no sense number (C13). An attributive adjective is a lexical `:mod` (C14); a predicative adjective is `have-mod-91` or a state frame.
- Abstract predicates for copular sentences (have-mod-91, have-org-role-92, identity-91, have-place-91, belong-91, exist-91): right arguments, `:aspect state`.
- Non-participant relations come from the closed list (4.2); `instead of X` = `:other-role`.

## 3 Aspect (A5, in order; the first step that applies decides)
Event noun -> `process`; habitual/generic reading -> `habitual`; state, abstract predicate, adjective, stative verb -> `state`; ongoing/progressive/continue -> `activity`; ended with explicit marking ("for 30 minutes", stop + -ing) -> `endeavor` (never the default); any other completed event -> `performance`. No `:aspect` on a node that is not an event (things, people, places, quantities, names, `and/or`, modifiers). `process` is for event NOUNS only, not for verbs or adjectives.

## 4 Entities, numbers, dates (C20-C31, A10)
Named entity: type from the C21 list + `(n / name :op1 "..." ...)`, one word per op, quoted as written (`eBay`, `Triple-A`, hyphens kept), no title in the name, no `:refer-number` on names. A demonym used as a group is not a named person (`Filipinos` = nationality). Years/months/days only inside `date-entity` (C27, integers). Ordinal = `:ord (ordinal-entity :value n)` (C29). Quantity with unit = `<kind>-quantity` (C28); `a couple` = 2, `a number of` = `:quant several`; approximations `approximately/more-than/less-than/at-least/at-most` with `:op1` inside `:quant` (C30). `:refer-number plural` on plural common nouns, never on singular nouns, names, events or coordinators.

## 5 Logic (A7, A8, R13, R14, C31)
`:polarity -` only for an overt negator, on the node really negated (never a double negation: `don't like` = `like-01 :polarity -`). `:mode imperative` only on the main imperative event, never on gerunds, infinitives, coordinators or nouns; `:mode interrogative` on real questions AND embedded questions (`wonder if`, `know what`), `umr-unknown` (never `amr-unknown`) in the role the question word fills. Connectives (R14): `but` = `but-91`; `while/whereas` = `contrast-91`; a sentence-initial `But/However/Yet` is a discourse marker and is OMITTED, no one-argument `contrast-91` wrapper; `because/so` = `:cause` on the effect; `although` = `:concession`; `if/unless` = `:condition`; `by doing` = `:manner`. Coordination: one coordinator (`and/or/but-91/contrast-91`) with `:opN` in text order (R9, C31); two events of speech are two `say-01`. No `say-01` wrapper without a speech cue; `according to X` = `:source`.

## 6 Possessives and reference (C-POSS, A10)
Every possessive (its/his/her/their/our/my/your, X's, Xs') is linked: `:poss` (re-use the possessor's variable), `:part`/`:part-of`, an argument of the possessed event noun, or a role frame; the possessor is the RIGHT entity. A pronoun with an antecedent in the sentence re-uses the antecedent's variable (no second node). Pronoun nodes carry `:refer-person` and `:refer-number` together (`it` is 3rd, not 2nd). Relative clauses and control re-use the right variable.

## Common noun "name" (amendment)
The concept `name` is only for `:name` nodes; the common noun is `name-01` (`:ARG1` the thing named, `:aspect process`).
