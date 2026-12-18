# Review sheet: guidelines v1.1 in short (for reviewers of the v2 dataset)

A condensed form of `OUR_GUIDELINES.md` (v1.1). Rule ids point to the full text, which wins if the
two ever differ. Spellings follow the English UMR release; meanings follow the UMR guidelines.

## Text
- The sentence text is the reference. Headings, titles, list markers, fragments are not annotated (S1).
- A sentence whose source lost words (`such as and ""`, `a height of up to and`) is removed (S2a).

## Concepts
- **Events** (C1-C8): verbs, event nominals, predicated states. Modals and auxiliaries (may, will, have-perfect, be-progressive) are NOT nodes. Light verbs: the eventive noun is the concept (`do interviews` = `interview-01`). No implicit events.
- **Senses** (C9-C13): every event with a PropBank roleset is `lemma-NN` from the inventory; the sense fits the arguments. `lemma-00` only when the lemma has NO roleset at all. An event nominal takes its frame (`abortion` = `abort-01`, `plan` = `plan-01`). Multi-word concepts only if the inventory has them. Adjectives/adverbs that are not events take no sense.
- **Modifiers** (C14): attributive adjective = lexical `:mod`; predicative adjective, participle, comparative = frame as a state event.
- **Entities** (C15-C17): singular lowercase lemma; plural via `:refer-number plural`. Pronouns and generic referents = `person` / `thing`, never the pronoun word. Degree words (very, so) are not nodes: `:degree`.
- **Nationality** (C18): `country` + `:name` with the country name ("American" = `(c / country :name (n / name :op1 "United" :op2 "States"))`), attached by `:mod`, or as the participant when the country acts.
- **Names** (C20-C22): typed node + `:name (n / name :op1 ... )`, one `:opN` per word, as written in the text, accents kept. No article unless part of the official name (The Hague). Titles (Dr., President) are not in the name (role via `have-org-role-92` / `have-role-91`). Types from C21, with the release names: `human-settlement` (city, town, village), `country`; fallback `thing`.
- `name` as a common noun ("his name") = `name-01`.

## Abstract predicates (3.5, C23-C26). Closed list; roles fixed:
| predicate | ARG1 | ARG2 | ARG3 | ARG4 | ARG5 |
|---|---|---|---|---|---|
| `have-91` (X has Y) | possessor | possessum | | | |
| `belong-91` (X belongs to Y) | possessum | possessor | | | |
| `exist-91` (there is X in Y) | location | theme | | | |
| `have-place-91` (X is in Y) | theme | location | | | |
| `have-mod-91` (X is Y, property) | theme | property | | | |
| `have-role-91` (X is a Y) | theme | reference point | object category | | |
| `have-org-role-92` (X is the Y of Z) | theme | organization | title | job description | |
| `have-rel-role-92` (X is Y's Z) | theme | relative | theme's role | relative's role | basis |
| `identity-91` (X is Y) | theme | equated referent | | | |
| `have-degree-91` | domain | property | degree | compared-to | superlative reference |
| `have-quant-91` | thing quantified | quantity | degree | compared-to | superlative reference |
| `include-91` (X is among Y) | subset | superset | relative size | | |
Also valid: `and`, `or`, `but-91`, `contrast-91`, `unexpected-co-occurrence-91`, `rate-entity-91`. Any other `-91/-92` is invalid. Never `:domain`, `be`, `have-03` or `belong-01` for possession.
- **Copula choice** (C24): adjective/property `have-mod-91`; indefinite NP naming a category `have-role-91`; definite NP or name for a specific referent `identity-91`; kinship `have-rel-role-92`; organisation role `have-org-role-92` (only for a role in an organisation: "had the opportunity" is NOT one); location `have-place-91`; "there is" `exist-91`; possession `have-91` / `belong-91`.
- Inside a noun phrase use relations instead (C25): `:possessor`, `:place`, `:mod`; roles as `(p / person :ARG1-of (h / have-org-role-92 ...))`.

## Numbers, dates, quantities (C27-C31)
`date-entity` with `:year :month :day :weekday :time ...` only; `temporal-quantity`, `distance-quantity`, `monetary-quantity`, `percentage-entity` with `:quant` + `:unit`; ordinals `:ord (o / ordinal-entity :value n)`; vague quantities `:quant many/few/several/some/all...`; `a number of` = several, `a lot of` = many; approximations `(a / approximately :op1 n)`, `more-than`, `less-than`, `at-least`, `at-most`; ranges `(r / range :op1 a :op2 b)`.

## Relations
- **Participants** (R1-R10): numbered roles `:ARG0-6` of the roleset only (check with `tools.py frames`); no `:actor/:theme/:undergoer`. Passive = active graph; no invented agent. Relative clauses and participles: `:ARGn-of` on the head noun. Agentive nouns decomposed only if the verb's ARG0 is the agent (`runner` = person :ARG0-of run-02). Control subjects re-use the controller's variable. Imperative subject = `(p / person :refer-person 2nd)` + `:mode imperative`. No other implicit participants.
- **Non-core relations** (4.2, closed): `:temporal :duration :frequency :place :direction :path :goal :source :extent :manner :instrument :companion :affectee :material :purpose :cause :condition :concession :mod :possessor :part :age :group :topic :medium :example :name :ord :unit :scale :range :value :li :polite :other-role` (last resort). `:duration`/`:frequency` MUST be written when stated. `according to X` = `:source X`.
- **Connectives** (R14): and/or = `and`/`or` + `:opN`; but = `but-91`; while/whereas (contrast) = `contrast-91`; because/since/due to/so = `:cause` on the effect; if/unless = `:condition` (unless + `:polarity -`); although = `:concession`; in order to = `:purpose`; by doing = `:manner`; when/while/before/after/until = `:temporal`.
- **Possessives** (C-POSS): every possessive is linked (`:possessor`, `:part-of`, an argument of the possessed event, or a role predicate), re-using the possessor's variable.
- A `person`/`thing` with no child at all is not written (R16).

## Attributes
- **Aspect** (A3-A5), on every event, first step that applies: (1) event noun `process`; (2) habitual (always, usually, every X, used to, habitual simple present) `habitual`; (3) state (abstract predicate, adjective, stative verb) `state`; (4) ongoing, no end `activity`; (5) ended with explicit marking and no result (stop -ing, for + duration) `endeavor`; (6) otherwise `performance`.
- **Modal strength** (A-MODAL, X3), on events only, right after `:aspect`: assertion, `will` = `full-affirmative`; must/should, probably, imperative, purpose clause, complement of plan/intend/decide/expect = `partial-affirmative`; may/might/can/could, maybe/possibly, conditionals, questions, complement of want/hope/fear/allow = `neutral-affirmative`; negated events and complements of deny/prevent/doubt = negative values (`full-negative` by default). Hedges are never `full-affirmative`.
- **Mode** (A7): `imperative`, `interrogative`, `expressive` (interjections only), on the main event; none for declaratives. No `umr-unknown` anywhere; a yes/no question = `:mode interrogative` alone.
- **Polarity** (A9): `:polarity -` only for overt negators (not, never, no, nobody, without + -ing), on the negated node; affix negation (unhappy) is not annotated.
- **Reference** (A10): pronouns and implicit participants get `:refer-person` + `:refer-number`; plural common nouns `:refer-number plural`; never `singular` on common nouns; names, mass nouns, quantities none.
- **Degree** (A12): `intensifier` (very, so, really, extremely, too), `downtoner` (slightly, somewhat, a bit), `equal` (as ... as).

## Speech (DEP-28)
With a speech cue (said, told, asked, added, replied, announced), the speech event MUST be in the graph: speaker `:ARG0`, content `:ARG1` (e.g. `say-01`). No speech event without a cue. No `:quote`.

## Not defects (never report)
Numbered roles instead of `:actor/:theme`; `:modal-strength` on events; no `:wiki`; `:possessor` spelling; variable names; line layout; phasal verbs as nodes or not (C6, both allowed); any choice the rules mark MAY.
