# Our English sentence-level UMR guidelines, version 1.2

## 0. Status, scope and how to read this

**Status.** Version 1.2 (2026-12-10; 1.1 of 2026-12-09 for the sentence level), the standard of the v2 dataset. It replaces `history/GUIDELINES.md` (v0.2 proposal) and `history/GUIDELINES_v1.md` (an engine-oriented summary). What changed from 1.0 is listed in the last section (amendment of 2026-12-09); the v1 data follows 1.0.

**One principle for spellings.** Meanings follow the UMR guidelines; spellings follow the English release (relation and attribute names, entity type names), because the release is what UMR tools and the shared-task validator read.

**What it is.** A closed, checkable set of rules for the **sentence-level UMR graph of an English sentence**, built on the official UMR 0.9 guidelines (`umr4nlp/umr-guidelines`). Wherever UMR 0.9 is ambiguous, contradicts itself, or cannot be checked by a program, this document picks one reading and records the choice as a **departure** (section 9, ids `DEP-nn`). A graph that follows this document is meant to remain readable by UMR tools; section 10 says how to convert it.

**Why a new document.** An audit of UMR 0.9 (four rule registers: 414 extracted rules and 127 contradictions or gaps, one per range of the text; see `SOURCES.md`) shows that the official text alone does not determine one graph for one sentence. Examples: it lists five aspect values and uses a sixth; it says negation is `:polarity -` and shows negated events without it; it gives two realisations for causes, conditions and concessions with no choice rule; it never says which relation English adjuncts take; its examples contain variables used twice, unbalanced parentheses and capital-letter attribute names. A strict guideline has to settle each of these once.

**Scope.**
- In scope: the English sentence graph (concepts, relations, attributes), plus a **contract layer** kept beside it (section 6).
- In scope, as a documented subset: the document level (temporal dependency, modal dependency, coreference), section 7.
- Out of scope, by decision: `:wiki`, scope nodes, the document-creation-time node. Alignments have their own file, `ALIGNMENT_GUIDELINES.md`.

**Keywords.** MUST and MUST NOT are requirements. SHOULD is a requirement that may be waived only with a logged reason. MAY is optional.

**Rule ids and checks.** Rules are numbered by section (`N` notation, `C` concepts, `R` relations, `A` attributes, `X` contract layer). Each rule says how conformance is checked:

| code | how it is checked |
|---|---|
| **V** | by a program looking at the graph alone (the validator) |
| **T** | by a program looking at the graph and the sentence text (a rule or lexicon) |
| **E** | produced by a deterministic engine that implements the rule |
| **J** | needs a judgement of meaning; checked by a closed question to judges or a person |

Each rule also says where it comes from: `[U x-y-z]` is UMR 0.9 Part x-y-z, `[U+]` is UMR plus a clarification, `[DEP-nn]` is a departure.

---

## 1. Notation and canonical form

A graph is written in PENMAN. The canonical form is part of the standard, so that one graph has one text.

- **N1** A sentence graph MUST be one rooted tree; re-entrancy is expressed only by repeating a variable. Every node MUST be reachable from the root and no variable may be unused. `[U 2-1]` **V**
- **N2** Every variable MUST be unique in the graph and declared exactly once with a concept. `[U+; UMR's own examples reuse variables]` **V**
- **N3** A graph MUST decode and re-encode to the same graph. It MUST NOT contain the same triple twice, a node without a concept, or a node with two concepts. **V**
- **N4** Variable names MUST be `s<k><letters><n>`: `k` is the number of the sentence block in its document, `letters` the first letter of the concept, `n` a counter that starts at 1 and is omitted for the first. Variables are assigned in the traversal order of N7. Names carry no meaning. **V**
- **N5** All relation and attribute names MUST be lowercase, with numbered roles written `:ARG0`..`:ARG6`, `:op1`.. and inverse roles `:ARG1-of`. All attribute values MUST be lowercase. `[DEP-03]` **V**
- **N6** A concept MUST be one token without spaces. A multi-word concept is the lemmas joined with hyphens. `[U 3-1-3-7; DEP-21]` **V**
- **N7** Children of a node MUST be written in this order: the concept, then `:ARGn` ascending, then `:ARGn-of` ascending, then non-core relations in the order of the list in `spec.json` (`non_core_order`), then `:opN` ascending, then attributes in the order `refer-person, refer-number, quant, value, degree, polarity, aspect, mode`. Within the same relation, text order. **V**
- **N8** String constants (names, `:li`, `:time` values) MUST be double-quoted. Numbers MUST be written without quotes, digits only, a dot for the decimal point and no thousands separator. `[U 3-3-4; DEP-16]` **V**
- **N9** `:wiki` MUST NOT appear. `[DEP-01]` **V**

## 2. What is annotated

- **S1** The unit is one sentence as segmented before parsing. Headings, list markers and bare fragments shorter than a clause are not annotated. `[DEP-27]` **T**
- **S2** The text is normalised before annotation: one kind of quote mark, one kind of dash, single spaces, the spelling of the source (no tokenizer spacing such as `House 's` or `do n't`). The normalised text is the one the graph is checked against. `[DEP-27]` **T**
- **S2a** A sentence whose source text lost words (stripped names or values: `such as and ""`, `a height of up to and`) is not annotated and is removed from the document. A document that loses more than 20% of its sentences this way is replaced. Real sentences of the source MUST NOT be dropped: only headings, list markers, titles and bare fragments are left out (S1). `[DEP-27; v1.1]` **T** **J**
- **S3** A sentence MUST have one top node. If it has one main event, that event is the top node. If the main clause is non-verbal, the abstract predicate of section 3.4 is the top node. If an event is an argument of another, or a circumstantial participant of another, the governing event is the top node. If two events are coordinated, the coordinator concept (`and`, `or`, `but-91`, `contrast-91`) is the top node. `[U 5]` **T**
- **S4** Order of work for an annotator or an engine: top node, then participants of each event, then modifiers, then attributes. `[U 5]`

---

## 3. Concepts

### 3.1 Events

- **C1** A word or phrase is an **event** if it is a process or if it is predicated. Predicated processes (finite and non-finite verbs, event nominals, participles, relative-clause verbs) are events. Predicated states and entities in non-verbal clauses are events and take an abstract predicate (3.4). `[U 3-1-1, Table 2]` **J**
- **C2** A state or entity used as a modifier or as a reference (`tall man`, `the man who is tall`, `his happiness`, `the doctor`) is **not** an event. A relative clause whose predicate is a state is a modifier, written by C14. `[U 3-1-1-3; DEP-07]` **J**
- **C3** A nominal is an event only if it names a process. Whether a nominal names a process MUST be decided by a closed yes/no question (3.5); a nominal that names a state or a thing gets a lexical concept and no aspect. An event nominal takes the roleset of its verb or noun frame from the inventory (`abortion` = `abort-01`, `plan` = `plan-01`, `the show` of an event = `show-04`), never a bare noun and never `lemma-00` when a frame exists (v1.1). `[U 3-1-1-2; DEP-06]` **J**
- **C4** A causal relation is an event when predicated (`X caused Y`) and a relation when expressed by a connective (`because of`, `so`). `[U 3-1-1-3]` **T**
- **C5** Modal and temporal auxiliaries (`might`, `should`, `have` in a perfect, `be` in a progressive) are NOT events and NOT nodes; their meaning goes to the contract layer. `want`, `need`, `try`, `plan`, `hope` and other full verbs ARE events. `[U 3-1-3-3]` **T**
- **C6** Phasal verbs (`begin`, `start`, `stop`, `cease`, `continue`, `finish`, `keep` + -ing) MAY be event nodes (`begin-01`, `stop-01`, `continue-01`...), with the governed event as `:ARG1` and their own `:aspect`; a graph that leaves them out and lets them inform only the `:aspect` of the governed event (`Mary stopped mowing the lawn` = `mow-01` with `:aspect endeavor`) is also accepted. An existing phasal node MUST NOT be removed and one MUST NOT be added by an automatic step (removing one can change the scope of a negation: `it didn't stop` is not `it did not rain`). Either way the governed event follows A5 steps 4-6. `[U 3-1-3-3 says the phasal aspect is never a separate event; DEP-38]` **T**
- **C7** Light verb constructions: the concept comes from the eventive noun (`interview-01` for `do interviews`) and the light verb is not a node. `[U 3-1-3-5]` **J**
- **C8** An implicit event MUST NOT be added unless the sentence cannot be read without it; when in doubt, do not add. `[U 3-1-1-4]` **J**

### 3.2 Frames and senses

- **C9** The concept of every event expressed by a word with a PropBank roleset MUST be `lemma-NN` with that roleset's id, from our inventory (`propbank/data/frames.jsonl`). The lemma is the lowercase lemma, not the inflected form. `[U 3-1-4, 2-2-1]` **V** (id exists) **J** (sense is right)
- **C10** The sense MUST be chosen so that the arguments of the event fit the roles of the roleset. A sense that does not exist MUST NOT be invented. `[U+]` **V** (roles exist) **J**
- **C11** An event whose word has no roleset in the inventory MUST be written `lemma-00` and logged as a missing frame. If the inventory has any roleset for the lemma, `lemma-00` is invalid and the fitting roleset is chosen (C10); the checker rejects it (v1.1). It MUST NOT receive an invented sense number, and MUST NOT be forced into an unrelated roleset. `[U 2-2-3; DEP-29]` **V**
- **C12** A multi-word predicate is a single concept only if the inventory has a roleset for it (`take-out-11`, `jump-on-bandwagon-09`); otherwise it is split into its head predicate and a modifier or argument. `[U 3-1-3-7; DEP-21]` **V**
- **C13** An adjective or adverb that is not an event takes no sense number. A word that PropBank lists only as a verb or noun frame MUST NOT be given such a frame when the sentence uses it as an adjective or adverb (`often-05` is invalid). `[U+; DEP-29]` **V** **J**

### 3.3 Non-event concepts

- **C14** A modifier that is a property: if the adjective's lemma has an event frame in the inventory, write it as the frame under an inverse role (`:ARG1-of (b / break-01)`); otherwise write it as a lexical concept under `:mod`. One input gives one output. **Amended 2026-11-24 (practice of the release: 140 lexical `:mod` against ~195 frames):** an ATTRIBUTIVE adjective (`a high fever`, `the big day`) is a lexical `:mod`; a PREDICATIVE adjective (`the fever is high`), a participle and a comparative property keep their frame as a state event; the `:ARG2` property of `have-degree-91` is always a lexical concept. `[U 5, 3-2-2-2; DEP-07]` **V** **T**
- **C15** A lexical concept (an entity, a modifier without frame) is the lowercase **singular** lemma with no sense number. Plurality is expressed by `:refer-number plural`, never by the form of the concept. `[U 2-1; DEP-03]` **V** **T**
- **C16** A pronoun, an unspecified or generic referent is a generic concept: `person` for people, `thing` for everything else, never the pronoun word. `[U 3-1-3-1, 3-3-5]` **T**
- **C17** A degree word (`very`, `somewhat`, `as ... as`) is NOT a node; it becomes the `:degree` attribute of the word it modifies (A8). `[U 3-3-6; DEP-17]` **V**
- **C18** A nationality adjective is a `country` node with `:name` and the country name, attached with `:mod`: `the French victory` = `(v / win-01 :ARG0 (c / country :name (n / name :op1 "France")))` when the country is the participant, `Canadian suppliers` = `(s / supplier :mod (c / country :name (n / name :op1 "Canada")))` otherwise; never a lexical concept like `canadian`. (v1.1: was a `nationality` node; the release writes `country`.) `[U 3-1-2; DEP-18]` **V** **T**
- **C19** Numbers, dates and quantities use the abstract concepts of section 3.6. `[U 2-2-3]` **V**

### 3.4 Named entities

- **C20** Every explicitly named entity MUST be a node of a type from the closed list below with a `:name` child `(n / name :op1 "..." :op2 "...")`, one `:opN` per orthographic word in text order, quoted as written, accents included (`"São"`, never `"Sao"`). An article is part of the name only when it is part of the official name (`The Hague`, `The Beatles`); otherwise it is left out (`the Pink House` = `:op1 "Pink" :op2 "House"`). A word that is not a name (`the same name`, a heading) is never a `:name`. A multi-word name MUST NOT be a multi-word concept (`Betty Ford` is `person :name (name :op1 "Betty" :op2 "Ford")`, never `Betty-Ford`). `[U 3-1-2, 3-2-2-4; DEP-19]` **V**
- **C21** The type MUST come from this list (UMR Table 5 with its names normalised to hyphens): `animal, plant, language, nationality, person, social-group, family, ethnic-group, regional-group, religious-group, clan, organization, international-organization, business, company, government-organization, political-organization, criminal-organization, armed-organization, academic-organization, association, sports-organization, religious-organization, geographic-entity, ocean, sea, lake, river, gulf, bay, strait, peninsula, mountain, volcano, valley, canyon, island, desert, forest, celestial-body, moon, planet, star, constellation, region, local-region, country-region, world-region, geo-political-entity, city, city-district, county, state, province, territory, country, facility, airport, station, port, tunnel, bridge, road, railway-line, canal, building, theater, museum, palace, hotel, worship-place, market, sports-facility, park, zoo, amusement-park, vehicle, ship, aircraft, aircraft-type, spaceship, car-make, cultural-artifact, work-of-art, picture, music, literature, dance, show, broadcast-program, publication, book, newspaper, magazine, journal, cultural-activity, event, incident, natural-disaster, earthquake, war, conference, game, festival, ceremony, law, court-decision, treaty, award, food-dish, notational-system, writing-script, music-key, musical-note, variable, computer-program, biomedical-entity` and the biomedical subtypes of Table 5. If no type fits, the generic `thing` is used and the node is logged. Where the English release uses another name for the same type, the release name is written (v1.1): `human-settlement` for a city, town or village (not `city`); `country` for a nationality (C18). `[U 3-1-2 Table 5; DEP-19]` **V**
- **C22** A title or honorific before a name (`Dr.`, `President`) is not part of `:name`. If it denotes a role it is written with `have-org-role-92` or `have-role-91` (3.5); otherwise it is omitted. `[U+; DEP-19]` **J**

### 3.5 Non-verbal clauses: abstract predicates

The abstract predicates are a closed list. Their roles are fixed (UMR Table 8).

| predicate | ARG1 | ARG2 | ARG3 | ARG4 | ARG5 |
|---|---|---|---|---|---|
| `have-91` (X has Y) | possessor | possessum | | | |
| `belong-91` (X belongs to Y) | possessum | possessor | | | |
| `exist-91` (there is X in Y) | location | theme | | | |
| `have-place-91` (X is in Y) | theme | location | | | |
| `have-mod-91` (X is Y, a property) | theme | property | | | |
| `have-role-91` (X is a Y) | theme | reference point | object category | | |
| `have-org-role-92` (X is the Y of Z) | theme | organization | title | job description | |
| `have-rel-role-92` (X is Y's Z) | theme | relative | theme's role | relative's role | basis |
| `identity-91` (X is Y) | theme | equated referent | | | |
| `have-degree-91` (X is more/most/as Y) (v1.1) | domain | property | degree | compared-to | superlative reference |
| `have-quant-91` (there are more/as many X) (v1.1) | thing quantified | quantity | degree | compared-to | superlative reference |
| `include-91` (X is among Y) (v1.1) | subset | superset | relative size | | |

Also valid: the coordinators of C31 (`but-91`, `contrast-91`, `unexpected-co-occurrence-91`) and `rate-entity-91` (C28). Any other `-91`/`-92` concept is invalid (v1.1). `have-degree-91`, `have-quant-91` and `include-91` were used in the data and in the release but missing from this table in 1.0.

- **C32** A role phrase with an organisation (`Canada's Minister of Health`, `the president of the university`) is `have-org-role-92` with `:ARG1` the person, `:ARG2` the organisation as a node of its own that keeps every word of the phrase (`(m / ministry :mod (h / health) :possessor (c / country :name (n / name :op1 "Canada")))`), `:ARG3` the title. A word of the phrase MUST NOT be dropped, and `:ARG2` MUST NOT be replaced by a country when the organisation is a ministry, company or body of it. `[U 3-2-1-3; DEP-34]` **J**
- **C33** A word is decomposed into a verb frame plus participants only if the decomposed meaning is the same: `Canadian suppliers` is `(s / supplier :mod (n / nationality :name (m / name :op1 "Canada")))`, never `company :ARG0-of supply-01 :ARG1 Canada` (that means "supplying Canada"). When in doubt the noun stays lexical. `[U 3-2-1-3; DEP-34]` **J**
- **C34** `a number of`, `a lot of`, `lots of`, `plenty of`, `a few` are written `:quant` with `several`, `many`, `many`, `many`, `few`; they never become a `number` node, `include-01` or `multiple`. `[U 3-3-4; DEP-34]` **V**
- **C23** A non-verbal clause MUST use one of these predicates and MUST NOT use `:domain`, the verb `be`, or the PropBank `have-03` or `belong-01` for possession. `[U 3-1-3-6, 3-2-1-1-1; DEP-07]` **V**
- **C24** Choice rule for a copular clause "X is Y":
  - Y is an adjective or a property: `have-mod-91`.
  - Y is an indefinite noun phrase naming a category: `have-role-91`.
  - Y is a definite noun phrase or a name naming a specific referent: `identity-91`.
  - Y is a kinship term: `have-rel-role-92`; an organisation role (`president of`, `minister of`): `have-org-role-92`.
  - X is located at Y: `have-place-91`; existential "there is X in Y": `exist-91`.
  - X has Y as a predicate: `have-91`; "Y is X's": `belong-91`. `[U 3-1-3-6, Table 4; U+]` **J**
  - (v1.1) Every copular clause is checked against this list; a predicate outside the table of 3.5 (`and-91`, `also-91`, `own-91`, `have-org-role-91`) is invalid.
- **C25** Where the meaning is expressed inside a noun phrase and not as a clause, the phrase relation is used instead of the predicate: possession `:possessor`, location `:place`, property `:mod`; kinship and organisation roles use the inverse form `(p / person :ARG1-of (h / have-rel-role-92 ...))`. `[U 3-1-3-6, Table 4]` **J**
- **C26** The list above is closed. `have-condition-91` and `have-concession-91` are NOT used (R14). `[DEP-08]` **V**

### 3.6 Numbers, dates, quantities, lists

- **C27** A date is `date-entity` with only: `:calendar, :century, :day, :dayperiod, :decade, :era, :month, :quarter, :season, :time, :timezone, :weekday, :year, :year2`. Year, month and day are integers; a weekday is a concept (`friday`); `:time` is a quoted 24-hour `"hh:mm"`; `:time` MUST NOT be used outside a `date-entity`. `[U 3-2-2-1]` **V**
- **C28** A quantity with a unit is `<kind>-quantity` (`temporal-quantity`, `distance-quantity`, `monetary-quantity`, `percentage-entity`, `rate-entity-91`, `seismic-quantity`...) with `:quant` and `:unit`. A substance with a measure term has the substance as head: `(m / milk :quant 3 :unit (c / cup))`. `[U 2-2-3, 3-2-2-5]` **V**
- **C29** An ordinal is `:ord (o / ordinal-entity :value n)`, with `:range` giving a period if there is one. `[U 3-2-2-5]` **V**
- **C30** `:quant` takes a number (N8) or one concept from the vague-quantifier list `many, much, few, little, several, some, all, most, any, each, every, no`. An approximation is a concept with `:op1`: `:quant (m / more-than :op1 3)`; closed list `more-than, less-than, at-least, at-most, approximately`. A numeric range is `(r / range :op1 6 :op2 7)`. `[U 3-3-4, 3-2-2-5; DEP-16]` **V**
- **C31** Coordination is an abstract concept with `:op1`..`:opN` in text order. The list is closed: `and, or, but-91, contrast-91, unexpected-co-occurrence-91`. `[U 3-1-6]` **V**

---

## 4. Relations

### 4.1 Participant roles

- **R1** The participants of an event MUST be written with the numbered roles `:ARG0`..`:ARG6` of its roleset (or the abstract predicate's table in 3.5). Each used role MUST exist in the roleset. The Stage-0 general roles of UMR (`:actor :undergoer :theme :recipient :force :causer :experiencer :stimulus :start`) MUST NOT be used in English, because English has frame files. `[U 3-2-1, Stage 1; U 2-1]` **V**
- **R2** The filler of an argument MUST play the role the roleset assigns it in that sentence. This cannot be checked by a program; each (event, role, filler) is checked by a closed question and a failure is reported as a defect. `[U+]` **J**
- **R3** A passive and its active are annotated identically: the agent keeps its agent role, the patient its patient role, and an agentless passive gets no invented agent. `[U 3-2-1, valency alternations]` **T** **J**
- **R4** A relative clause, a participle or a participant nominalization is attached with the inverse role `:ARGn-of` on the head noun, where `n` is the role the head plays in the embedded event. `(s / sweater :ARG1-of (s2 / see-01 ...))`. `[U 3-2-1-3]` **V** (n exists in the roleset)
- **R5** An agentive noun is decomposed (`runner` is `(p / person :ARG0-of (r / run-02))`) only when the base verb has a roleset in the inventory whose ARG0 is the agent; otherwise it is a lexical concept. `[U 3-2-1-3; DEP-07]` **J**
- **R6** A reflexive or reciprocal uses one node for both roles (the same variable under `:ARG0` and `:ARG1`). `[U 3-2-1-1-2]` **V** **J**
- **R7** The subject of a control or raising complement is the controller's variable, never a new node. `[U+]` **J**
- **R8** The subject of an imperative MUST be written explicitly: `(p / person :refer-person 2nd :refer-number singular)` under the agent role, and the imperative event takes `:mode imperative` (A8). `[U 3-3-2]` **T**
- **R9** Coordinated participants fill one role slot whose child is a coordination concept (3.6). `[U 3-2-2-4]` **V**
- **R10** Implicit participants are annotated only in the cases R7 and R8. No other implicit participant is added, and an unexpressed participant is never invented to fill a roleset. `[U 3-2-1-2 requires implicit participants; DEP-13]` **J**

### 4.2 Non-participant relations (the closed list)

An argument of an event that is not a role of its roleset takes one of these relations. The list is closed: any other relation name is invalid. `[U 3-2-2; DEP-12]` **V**

| relation | use | child | notes |
|---|---|---|---|
| `:temporal` | when something happens (PropBank ARGM-TMP, a time clause with `when/while/as/before/after`) | event, `date-entity`, `temporal-quantity` as a point in time, a time word (`yesterday`) | `before`/`after` as `:temporal (b / before :op1 event)` |
| `:duration` | how long | `temporal-quantity` | MUST be written when the sentence states a duration |
| `:frequency` | how often | an integer or `rate-entity-91` | MUST be written when the sentence states a frequency |
| `:place` | where it happens (ARGM-LOC) | a place or entity | |
| `:direction` `:path` `:goal` `:source` | cardinal direction; extended path; destination and origin of motion that are not roles of the roleset | | |
| `:extent` | measure of extent (`ran seven miles`) | quantity | |
| `:manner` | how (ARGM-MNR); a "by doing" means clause | | |
| `:instrument` `:companion` `:affectee` `:material` | with a tool; with someone; for or against someone; made of | | adjuncts only |
| `:purpose` | purpose clause (`in order to`, `so that`) (ARGM-PRP) | event | |
| `:cause` | cause or reason (ARGM-CAU, `because`, `due to`, `since` as cause) | | merges UMR `:cause` and `:reason` |
| `:condition` | `if`, `unless` clause | event | `unless` = `:condition` with `:polarity -` on the condition |
| `:concession` | `although`, `though`, `even though` | event | |
| `:mod` | typifying modifier (subclass or quality): adjectives without frame, demonstratives, determiners, adverbs such as `only`, `also` | concept | C14 |
| `:possessor` | the owner of a noun phrase | person or entity | possessum is the parent; spelled as in the release (v1.1, was `:poss`) |
| `:part` | the whole of a part | | part is the parent |
| `:age` `:group` `:topic` `:medium` `:example` | age (temporal-quantity); members of a group; subject matter; language or channel; illustrative example | | |
| `:name` `:opN` | name node and its words | | 3.4 |
| `:ord` `:unit` `:scale` `:range` `:value` | ordinal, unit, scale, range, value | | 3.6 |
| date relations | `:calendar :century :day :dayperiod :decade :era :month :quarter :season :time :timezone :weekday :year :year2` | | only under `date-entity` |
| `:li` | list item marker, a quoted string | | |
| `:polite` | deference, value `+` | | rare |
| `:other-role` | last resort when no relation above fits | any | each use MUST be logged; a sentence with more than one is reviewed |

- **R11** Rewrites that are applied before checking: `:poss` to `:possessor` (v1.1; 1.0 went the other way), `:reason` to `:cause`, `:destination` to `:goal`, `:list-item` to `:li`. `[DEP-11]` **V**
- **R12** Forbidden names: `:domain` (use 3.5), `:prep-*`, `:consist`, `:conj-as-if`, `:concessive-conditional`, `:refer-definiteness`, `:configuration`, `:FR`, `:x :y :z :color :size :orientation :framework :anchor`, every Stage-0 role of R1, and the capitalised variants (`:Place-of`, `:Pred-of`, `:Polarity-of`). `[DEP-12]` **V**
- **R13** PropBank modifiers that are not relations: a discourse marker (`however`, `well`) is omitted unless it is a coordinator of 3.6; negation (ARGM-NEG) is the `:polarity` attribute; a modal (ARGM-MOD) is the contract layer. `[DEP-14]` **T**
- **R14** One relation per clause connective. The same connective gets the same graph whether it coordinates or subordinates:

| connective | graph |
|---|---|
| and, plain addition | `and` with `:opN` |
| or | `or` with `:opN` |
| but (adversative) | `but-91` with `:ARG1` and `:ARG2` |
| while, whereas (pure contrast) | `contrast-91` with `:ARG1` and `:ARG2` |
| because, since (cause), due to, so (effect) | `:cause` on the effect event, the cause as child |
| if, unless | `:condition` on the consequence, the condition as child |
| although, though, even though | `:concession` |
| in order to, so that | `:purpose` |
| by doing X | `:manner` |
| when, while, as, before, after, once, until | `:temporal` |

  `[U 3-1-6; DEP-08, DEP-09]` **T** **J**
- **R16** A `person` or `thing` node with no child at all (no name, modifier, `:refer-` attribute or inverse role) is a placeholder and MUST NOT be written: an agentless passive or an unexpressed participant has no node (R10). A pronoun or `someone` has `:refer-person` and `:refer-number`. `[DEP-13, DEP-34]` **V**
- **R15** Scope nodes (`scope`, `:Pred-of`) are NOT annotated. Distributive and collective readings are left to the surface order. `[U 3-1-5 makes scope optional; DEP-22]` **V**

---

## 5. Attributes

- **A1** The attributes are `:aspect :modal-strength :mode :polarity :refer-person :refer-number :quant :value :degree`. An attribute value is never a node, except the node forms of `:quant` (C30). `:modstr`, `:modpred` and `:quot` MUST NOT appear in the sentence graph; modal strength is written as `:modal-strength <value>` (amendment 2026-11-29: X3, A-MODAL). `[U 2-2-5; DEP-02]` **V**
- **A2** Attribute order follows N7. A node MUST NOT carry the same attribute twice. **V**

### 5.1 Aspect

- **A3** Every event node (a concept with a sense id, an abstract predicate, a `lemma-00`) MUST carry exactly one `:aspect`, except an event nominal that is judged not to be an event (C3), which is not an event at all. `[U 3-3-1 "annotated for every event"; DEP-04, DEP-06]` **V**
- **A4** The values are `state, habitual, activity, endeavor, performance, process`. Finer values of the UMR lattice are rewritten to their parent: `inherent-state`, `point-state`, `reversible-state`, `irreversible-state` to `state`; `undirected-activity`, `directed-activity` to `activity`; `semelfactive`, `undirected-endeavor`, `directed-endeavor` to `endeavor`; `accomplishment` and `achievement` values to `performance`; `atelic-process`, `imperfective` and `perfective` MUST NOT be written (the procedure of A5 always reaches one of the six). Values are lowercase, one token. `[U 3-3-1; DEP-04]` **V**
- **A5** The value is decided by this procedure, in order; the first step that applies decides. `[U 3-3-1-1..5; DEP-05, DEP-06]` **E**
  1. The event is realised by a noun that names an event: `process`. A noun that names a state or a thing is not an event (C3).
  2. The event is presented as habitual (a habitual adverb, `every X`, `used to`, `whenever`, a habitual reading of a simple-present dynamic verb): `habitual`.
  3. The event is a state: an abstract predicate, an adjective, a stative verb (also when progressive), or an ambiguous verb read as a state: `state`.
  4. The event is ongoing with no evidence of an end (progressive, `keep/continue/start + -ing`): `activity`.
  5. The event ends with explicit marking and no result state (`stop + -ing`, a durative adverbial `for ...`, a motion with a path and no goal): `endeavor`. `endeavor` is NEVER the default.
  6. Any other ended event, and any event with explicit completion (`finish + -ing`, `in` + a duration): `performance`.
- **A6** The lexicons that the procedure uses (habitual adverbs, stative verbs, ambiguous verbs, motion verbs, terminative, continuative, inceptive and completive verbs) are in `lexicons.json` and are part of this standard. A word that is in no list is treated as dynamic. A fact the program cannot compute (does this noun name an event? is this simple present read habitually? is this ambiguous verb a state here?) is a closed yes/no question to two judges; the answer is used only when both agree, otherwise the event is left undecided and reported. `[U+]` **E** **J**

### 5.2 Mode, polarity, reference

- **A7** `:mode` takes `imperative`, `interrogative` or `expressive`, only on the main event of the clause, and only for those clause types. A declarative clause has no `:mode`. `expressive` is used only for interjections that refer to no event, entity or property (`wow`, `hmm`); it is not used for emphasis or an exclamation mark. `[U 3-3-2; DEP-25]` **V** **T**
- **A8** (WITHDRAWN 2026-11-29: no `umr-unknown`, see A-NOUNK) A polar question takes `:mode interrogative` and `:polarity (u / umr-unknown)` on the main event. A question with a question word (wh-question) takes `:mode interrogative` and puts `(u / umr-unknown)` in the role the question word fills (`Who saw the dog?` is `see-01 :ARG0 (u / umr-unknown) :ARG1 (d / dog) :mode interrogative`). An embedded yes/no question is the embedded clause with the same two attributes; there is no `truth-value` node. `[U 3-3-2 and 3-3-3 use umr-unknown without defining it; the English release uses it for both purposes (412 times as polarity, more than 350 times as an argument or modifier); DEP-15]` **T**
- **A9** `:polarity` takes only `-` (the `umr-unknown` alternative is withdrawn, A-NOUNK). `:polarity -` is written on the node that the negator governs, for an overt negator word (`not`, `n't`, `never`, `no`, `nobody`, `nothing`, `neither`, `nor`, `without` + gerund), once per negation. Negation by affix (`unhappy`) is NOT annotated, and the concept stays lexical. A negated event carries a NEGATIVE `:modal-strength` value (`full-negative` by default; amendment 2026-11-29, it replaces the old "no modal-strength on a negated event"). `[U 3-3-3; DEP-14]` **T**
- **A10** `:refer-person` (`1st`, `2nd`, `3rd`) and `:refer-number` (`singular`, `plural`) are written together on every `person` or `thing` node that comes from a pronoun, an indexed or implicit participant. They are not written on named persons. `:refer-number plural` MUST be written on every common-noun entity node with plural form; `singular` MUST NOT be written on common nouns (v1.1: was MAY be omitted, which left it to chance). Mass nouns, names and quantities carry no `:refer-number`. The two attributes are never swapped. `[U 3-3-5; DEP-03]` **V** **T**
- **A11** `:quant` and `:value` follow C30 and N8. `[U 3-3-4]` **V**
- **A12** `:degree` takes `intensifier`, `downtoner` or `equal`. The English words are mapped by the lexicon (`very, so, really, extremely, too, ...` intensifier; `slightly, somewhat, a bit, kind of, ...` downtoner; `as ... as` equal). A degree word that is not in the lexicon is neither written as a node nor as an attribute, and is reported. `[U 3-3-6; DEP-17]` **V** **T**

---

## 6. The contract layer (our extension)

UMR leaves out what an editor that must preserve meaning needs ("will go" and "went" differ, the graph does not say). Each sentence therefore has a record **beside** the graph, never inside it, so that the graph stays valid UMR.

- **X1** For every event the record gives: `aspect` (copied from the graph), `tense`, `perfect`, `progressive`, `voice`, `negated`, `modal`. `[DEP-26]` **E**
- **X2** `tense` is `past`, `present`, `future`, `conditional` or `none`. A finite verb takes its tense from its form; an auxiliary chain is decided by its first auxiliary (`had`/`was` past, `has`/`is` present, `will`/`shall`/`'ll` future, `would` conditional); `be going to` is future; the copula of a non-verbal clause gives the tense of the clause; modals (`may can must should might could`) are modality and give `none`; infinitives, gerunds, participles without an auxiliary, nouns and imperatives give `none`. An embedded non-verbal predicate gives `none`. `perfect` is `have` + past participle, `progressive` is `be` + -ing, `voice` is `passive` with a passive auxiliary. **E**
- **X3** `modal` is the author's modal strength of the event, by the lexicon of UMR 4-3-2 in `lexicons.json`: `full-affirmative` for a declarative assertion and `will`; `partial-affirmative` for `must/should`, `probably`, an imperative, a purpose clause, and the complement of `plan/intend/decide/expect`; `neutral-affirmative` for `may/might/can/could`, `maybe/possibly`, conditionals, questions, and the complement of `want/hope/fear/allow`; the three negative values for the negated forms and for complements of `deny/prevent/forbid/doubt`. The strength of an event under a modal predicate sits on the link from that predicate. An event reported by another source is left undecided. `[U 4-3-1-1, 4-3-2; DEP-02, DEP-13, DEP-28]` **E**
- **X4** Spans quoted with matching quotation marks are recorded with their offsets and kind (`direct_speech`, `direct_quote`, `title_or_mention`, `scare_quote`), so that an editor can keep them verbatim. A speech event exists in the graph only if the sentence has an overt communication verb or attribution phrase; the graph never gets an implicit `say-01` wrapper and never a `:quote` relation. `[DEP-28]` **T**

---

- **X5** Hedge and focus adverbs that are not nodes (`possibly`, `potentially`, `probably`, `perhaps`, `simply`, `just`, `merely`, `even`) are recorded in the contract record of the event they scope over, in the field `hedges`, as the English word. A hedge never disappears. `[DEP-34]` **T**
- **X6** For every entity node the record gives `definiteness`: `definite` (`the`, a possessive, a demonstrative), `indefinite` (`a`, `some`, a bare plural), `generic`, or `none` (names, pronouns, mass nouns without article). `[DEP-34]` **J**
- **X7** The record is written by a model in this version and checked by program for the closed values of X1-X3, X5, X6; the deterministic engines of X2 and X3 are not used yet. `[DEP-34]`

## 7. The document level (a documented subset)

UMR's document level has three parts: temporal dependency, modal dependency and coreference. UMR 0.9 is inconsistent there (its tense links use three different anchors for the same tense, `:includes` contradicts `:contained`, `:subset-of` is reversed in two examples, its purpose and conditional conversions contradict the prose), so we annotate a **subset** that can be checked. It is written beside the sentence graphs, per document, never inside them. A document annotation covers only the sentences that are graph-conformant. An **event** below is any node for which A3 requires an `:aspect`. Variables are unique in a document because N4 puts the sentence number in them.

- **DL1** There is NO document-creation-time node and no link to the time of writing. `[DEP-30]` **V**
- **DL2 Temporal.** Every event except one (the root, the first main event of the document) has exactly one link `<event> :<rel> <other event>` to an event of the same document. `<rel>` is `before` (the event happens before the other), `after`, `overlap`, or `contained` (the event happens inside the time of the other). `:includes` and `:depends-on` are not used. The links form one tree rooted at the root event. A link to an event that is not realised (a negated, hypothetical or merely wanted event) is still written. `[U 4-2; DEP-31, DEP-35]` **V** (tree, closed list) **J** (the relation)
- **DL3 Modal (v1.2).** The modal dependency is a tree rooted at `author`, shaped as in the release (UMR 4-3): its inner nodes are **conceivers**, `author`, `null-conceiver` (a conceiver the text does not express: "it is reported that") or an ENTITY node of the document that says, writes, thinks, believes, wants or fears something (the `:ARG0` of the speech or belief event, or the person of "according to X"). Every event has exactly one link `<conceiver> :<strength> <event>`: `author`, or the conceiver whose content the event belongs to. Every conceiver other than `author` has exactly one link `<parent> :full-affirmative <conceiver>` from `author` or, for a report inside a report, from the outer conceiver. A conceiver is not in a later sentence than its events. `<strength>` is one of `full-affirmative, partial-affirmative, neutral-affirmative, full-negative, partial-negative, neutral-negative`, relative to the conceiver (DL6). (1.0 and 1.1 used the speech event itself as the source; the release uses the person, which also covers "according to him" where there is no speech event.) `[U 4-3; DEP-02, DEP-32]` **V** **J**
- **DL4 Coreference.** A chain lists the variables, from two or more different sentences, that denote the same entity: `same-entity: <var> <var> ...`. Only non-event nodes are listed (people, things, organisations, places, named entities). A repeated name with the same type, a pronoun and its antecedent, and a definite description and its antecedent are chains; a generic or merely similar entity is not. Events are handled by DL8; `:subset-of` and bridging (a part, a member or a set that is mentioned only indirectly) are not annotated. A variable is in at most one chain. `[U 4-1; DEP-33]` **V** **J**
- **DL5** The annotation is silver: it is produced by a model from the sentence graphs and text, checked by program for DL1-DL4, DL7 and DL8 (structure only) and never used as gold. A judgement defect is reported, not hidden. `[U+]`
- **DL6 (v1.2)** The strength of an event's modal link is the `:modal-strength` of the event in its sentence graph: one value, at both levels. An event whose graph has none (X3 leaves an event reported by another source undecided) gets its value at the document level, relative to its conceiver, by the rules of X3, and that value is written back into the sentence graph. A document annotator who finds a sentence graph wrong does not overrule it: the item goes back to the sentence level, is judged there, and both levels are rebuilt from the decision. (1.0 and 1.1 kept the document value when the two disagreed.)
- **DL7 Links between sentences (cause, condition, contrast).** A link `<event> :cause <event>`, `<event> :condition <event>` or `<event> :contrast <event>` joins two events of DIFFERENT sentences (inside one sentence the relation is already in the sentence graph, C4, C26, R14). `:cause`: the first event is the effect and the second its cause (the same direction as the sentence-level `:cause`, whose child is the cause). `:condition`: the first event holds only if the second does. `:contrast`: the two events are opposed; it is written once, from the later event to the earlier one. A link requires an explicit cue in the text: a connective or phrase that crosses the sentence boundary (`so`, `therefore`, `because of this`, `as a result`, `otherwise`, `however`, `but` at the start of a sentence), or a predicate that states the relation (`cause`, `lead to`, `result in`). A relation that is known only from world knowledge, with no cue, is NOT linked: when in doubt, no link (as C8). The cue lists belong in `lexicons.json` (key `discourse_cues`, to be added). An event may have several such links; they do not form a tree. `[DEP-36]` **V** (closed list, different sentences, both ends are events) **T** (a cue is present between the two sentences) **J** (the relation holds)
- **DL8 Event reference.** A chain `same-event: <var> <var> ...` lists, from two or more different sentences, the nodes that refer to the same event: an event node, a nominalisation of it (`the crash`), or a pronoun or demonstrative node that stands for the event or for a whole earlier sentence (`this`, `that`, `it`, `the decision`). The earlier end MUST be an event node (A3). A chain whose only later members are pronouns is allowed. A variable is in at most one chain of DL8, and never also in a chain of DL4: a nominalisation (`the crash`) is read as an event, not as an entity. `:subset-of` between events is not annotated. `[U 4-1-2; DEP-37]` **V** **J**
- **DL9 Build mode.** The document layer MAY be built for the whole document at once or sentence by sentence. In the sentence-by-sentence mode, the annotator of sentence n sees the text and graph of all earlier sentences and the links already written, adds only links whose NEWER end is a node of sentence n, and never changes an earlier link. The file records the mode. The two modes can give different links; no claim is made that they agree, and a change in the middle of a document means the links that touch the changed sentence are re-derived (DL10). `[U+]`
- **DL11 Export (v1.2).** In the UMR block a link is written as the release writes it, `(parent :rel child)`, in the sentence of its newer end: our temporal link "X happens before Y" is `(Y :before X)` (the release writes `(document-creation-time :before s3d)` for a past event s3d); modal links are `(conceiver :strength event)`; chains become `(earlier :same-entity later)` and `(earlier :same-event later)` for each consecutive pair. DL7 links have no place in the UMR block and stay in our files. (The v1 exporter wrote temporal links the other way round.) `[U 4-2, 4-3; release]`
- **DL10 Dependency between sentences (informative).** Two sentences depend on each other when a link of DL2, DL3, DL4, DL7 or DL8 joins a node of one with a node of the other. The set of sentences reachable from a changed sentence along these links is its **impact set**. An editor uses it as the list of sentences that may have to change as well. The layer is silver (DL5) and incomplete, so the impact set is a list of candidates, never a proof that nothing else is affected. `[U+]`

Alignments, the Stage-0 mechanisms and the non-English phenomena stay out of scope.

---

## 8. Conformance: what "follows the guidelines" means

A statement that data follows this standard MUST say which of these it means.

- **Graph-conformant**: every **V** and **T** rule passes. This is strict and checkable by a program; it is the level at which "strict adherence" can be claimed without qualification.
- **Engine-conformant**: the **E** rules reproduce the stored values (aspect and contract layer) when run again; every value has the rule that produced it.
- **Judge-checked**: for each **J** rule, the number of items that were checked by closed questions, and how many were flagged as defects. A **J** rule can never be certified for every item; it is reported as a rate.
- **Round-trip-checked**: a reconstructor that sees only the graph and the contract record (never the text) writes the sentence; a judge compares it with the original and lists material differences (information lost, added or changed); the graph and record are repaired and the loop is repeated until the judge reports none or three rounds are used. The share of sentences without a material difference is reported. Perfect wording is not required; meaning is.
- **Open defects** are listed per sentence. A sentence with an open defect is *provisional*. Nothing is called gold unless a person checked it.

The rule counts by check type are: **V** 43, **T** 20, **E** 5, **J** 19 (a rule with several codes counts for each; 1 rule (S4) describes a procedure and carries no check).

**Resolution of doubt.** When a rule needs a fact that the program cannot compute, the question is closed (yes / no / unclear), two judges answer, and the answer is used only if both agree. An unclear or disputed fact leaves the item undecided and reported; it is never guessed.

---

## 9. Departures from UMR 0.9

Ids are stable labels, not a count. "UMR" gives where the official text stands; the line numbers refer to `sources/umr_guidelines_0.9.md`.

| id | UMR 0.9 | our rule | why |
|---|---|---|---|
| DEP-01 | `:wiki` is defined and used (5077, 3-2-2-4) | `:wiki` MUST NOT appear (N9) | project decision; values in UMR's own examples are inconsistent (`Edmond_Pope` for "Edmund Pope") |
| DEP-02 | modal strength is a document-level relation (4-3) but its examples put `:modstr` in the sentence graph, and `:modpred`/`:quot` likewise | **reversed 2026-11-29**: `:modal-strength` IS in the sentence graph, on event nodes beside `:aspect` (A-MODAL); the document level (DL3) is built from it | the parser is trained on it, the release convention is `:modal-strength full-affirmative` right after `:aspect`, and the editing contract needs the value per event |
| DEP-03 | attribute names and values appear in many spellings: `:ref-person` and `:refer-person` (6254), `Singular` vs `singular`, `:Aspect`, `:Modstr`, `Imperative` | one spelling: lowercase names and values; `:refer-person`, `:refer-number`; English number values `singular`, `plural` | the text of 3-3-5 and the release agree on `refer-`; `non-singular` of the lattice is not used in English |
| DEP-04 | five aspect values listed (461), `process` used in examples (627, 1705, 2131), a lattice of 23 values (5262-5284), spelling `Inherent State` (5655) | six coarse values; finer ones rewritten to the parent (A4); aspect is obligatory on every event | one closed list; English offers little overt aspect marking so fine values cannot be judged |
| DEP-05 | `endeavor` needs explicit marking (3-3-1-5), yet Part 4 examples give `The dog barked last night` `endeavor` with none | follow 3-3-1-5: `endeavor` only with explicit marking (A5 step 5) | the aspect chapter is the normative one |
| DEP-06 | nominal events are `process` (3-3-1-1); nominals of states are not events (3-1-1) | a nominal is decided by a closed question; state or thing nominals get no aspect (C3, A3) | the rule needs a test; we use two judges and a yes/no question |
| DEP-07 | property modifiers are `:mod` or `:ARG1-of (have-mod-91 ...)` with no rule (8069-8071); copular relative clauses unspecified (1125-1138); 1729-1730 allows the `be` verb as a predicate | abstract predicates always (C23), inventory test for adjectives (C14), no `:domain` | one input one output |
| DEP-08 | causes, conditions and concessions have two realisations (`cause-01` or `:cause`; `have-condition-91` or `:condition`; `have-concession-91` or `:concession`, 2348-2518) | relations only; the two predicates are not used (C26, R14) | the text gives no choice rule |
| DEP-09 | "coordination and subordination are not annotated differently" (2117) but examples differ (2271-2339) | one graph per connective (R14) | made the sentence true |
| DEP-10 | `:duration` and `:frequency` are optional (4991) | MUST be written when the sentence states them | optional rules cannot be checked |
| DEP-11 | the text writes `:poss`, the release `:possessor`; `:reason`, `:destination`, `:list-item` occur in the release | `:possessor` (v1.1), `:cause`, `:goal`, `:li` (R11) | closed relation list; spellings follow the release |
| DEP-12 | Stage-0 roles (Table 9) are "S0 only" and never said to be allowed or forbidden for English S1 (gap G14); `:other-role` is both a placeholder (2760) and a last resort (5234) | Stage-0 roles forbidden (R1); relation list closed (4.2); `:other-role` only as logged last resort | English adjunct relations had no stated list; PropBank ARGM mapping is ours |
| DEP-13 | implicit participants MUST be annotated at Stage 1 (3785), no criterion | only the imperative subject and control re-entrancy (R7, R8, R10) | a decidable subset |
| DEP-14 | `:polarity -` for overt negation (462) but negated events carry only `:modstr FullNeg` (1475, 1497, 2333, 2408); affixal negation `unhappy` gets `:polarity -` (6178-6183) | overt negator words only; no affixal negation; one `:polarity` per negation (A9) | one deterministic test |
| DEP-15 (WITHDRAWN 2026-11-29, A-NOUNK) | `umr-unknown` appears (6166) and is never defined; polar vs content questions unclear | polar: `:mode interrogative` + `:polarity (umr-unknown)`; wh: `:mode interrogative` + `umr-unknown` as the argument (A8), as the release does | defined once, from the release |
| DEP-16 | `:quant` is numeric (464) but examples use `A`, `6,000,000`, a node | numbers only without commas; vague quantifiers and approximations as listed concepts; ranges as `range` (C30) | closed forms |
| DEP-17 | `:degree` takes three values (466) but the English example keeps `very` as a node (6282) | degree words never nodes (C17, A12) | one form |
| DEP-18 | `nationality` exists in Table 5 (1216) but the release writes the country (`French` = `country` "France") | every nationality adjective is `country` + `:name` (C18; v1.1, was `nationality`) | one form, the release's |
| DEP-19 | entity types in Table 5 are spelled with `_` and `-`, and some types appear twice (1239-1299); no fallback | normalised names, closed list, fallback `thing` (C21); titles not in `:name` (C22) | one list |
| DEP-20 | variable uniqueness is never stated; examples reuse variables (1937, 2399); parentheses unbalanced (2153, 2439) | unique variables and one canonical text (N1-N8) | strict checking needs them |
| DEP-21 | multi-word concepts: hyphen vs underscore (1888 vs 2324), no English criterion (449) | hyphen only; a multi-word concept only if the inventory has it (C12) | testable |
| DEP-22 | scope annotation is optional with two different triggers (2067-2099) | not annotated (R15) | cannot be checked, rare |
| DEP-25 | `expressive` is applied to a full event in the only example (6127) | only for interjections (A7) | follow the definition |
| DEP-26 | tense is not in the sentence graph | the contract layer (section 6) | editing needs it |
| DEP-27 | not stated | text normalisation and segmentation are part of the standard (S1, S2) | the graph must refer to a fixed text |
| DEP-28 | `:quot` for reported events (4-3-1-3); the only example is malformed (8160) | speech events only with an overt cue; with a cue (`said`, `told`, `asked`, `added`, `according to` is `:source`) the speech event MUST be written, speaker as `:ARG0`, content as `:ARG1`; no `:quote` in the graph (the export may add it); quoted spans in the record (X4); events reported by another source undecided (X3) | nested sources need the document level; v1.1 adds the MUST because the parser drops the speaker |
| DEP-30 | the temporal tree is rooted at the document-creation-time (4-2) | no such node; the root is the first main event (DL1, DL2) | the project is about an alternative representation of the sentences, not of the time of writing |
| DEP-31 | temporal relations include `:includes`, `:contained`, `:depends-on` with contradictory examples | four relations only (DL2) | one reading each |
| DEP-32 | modal strength has Unspecified and nested sources with a malformed example (8160) | six values, sources `author` or a speech or belief event (DL3) | checkable |
| DEP-33 | coreference has `:same-entity` and `:subset-of` (reversed in two examples) | `same-entity` for entities only (DL4) | the subset needs bridging judgements |
| DEP-34 | roles of organisation phrases, agentive nouns and vague quantities are unspecified (3-2-1-3, 3-3-4); hedges and definiteness are not represented | rules C32-C34, R16, X5-X7 | found by round-trip reconstruction of d0000: `Health`, `Canadian`, `possibly` were lost |
| DEP-35 | event-event temporal relations are annotated only when clearly supported by morpho-syntactic clues or a clear sequence (4-2) | every event except the root has exactly one link (DL2) | the tree must be connected so that a subgraph can be traced; a link that two judges cannot decide is left undecided and reported (section 8), not guessed |
| DEP-36 | no document-level discourse relations; connectives are annotated inside the sentence only (3-1-6, 3-1-1-3) | cause, condition and contrast links between events of different sentences, only with an explicit cue (DL7) | an editor needs to know which sentence depends on which; no relation is added without a cue |
| DEP-37 | event coreference is `:same-event` and `:subset-of` between events (4-1-2) | `same-event` only; pronouns and demonstratives that stand for an event or sentence are members of the chain (DL8) | `:subset-of` needs bridging judgements; the anaphor to an event is what makes a deletion leave dangling text |
| DEP-38 | phasal aspect is never a separate event (3-1-3-3) | phasal verbs MAY be event nodes (C6); both forms pass the checker | the release gold uses them (13 times in train) and so does the parser (about 1,100 nodes in data/parse_v2); removing one is not deterministic (negation scope). Decided with the user on 2026-11-22; a future rule may fix one form |
| DEP-29 | senses come from PropBank (3-1-4) with no rule for missing ones; `-00` appears for a lexicon to be extended (2033) | `lemma-00` for a missing frame; senses never invented (C11, C13) | strict |

**Out of scope on purpose:** the document-creation-time node; `:subset-of` and bridging (indirect mentions of a part, member or set); relations between sentences that have no cue in the text (implied causes); alignments; the Stage-0 mechanisms for languages without frame files; the non-English phenomena of Part 3-1-3 (incorporation, associated motion, applicatives); Part 6 of UMR 0.9 (its integrated examples are Arapaho, not English).

---

## 10. Interoperability with UMR

Our sentence graph is UMR with these differences, so converting is mechanical:

| ours | UMR 0.9 / release |
|---|---|
| lowercase attribute names and values | the release spellings are already lowercase in the data; the guidelines capitalise in places |
| `:aspect performance` etc. (six values) | the same words, capitalised in examples |
| `:refer-person`, `:refer-number` | `:ref-person`, `:ref-number` in parts of the text, `:refer-` in the release |
| no `:modstr` in the graph | add it from the contract layer: `full-affirmative` to `FullAff`, `partial-affirmative` to `PrtAff`, `neutral-affirmative` to `NeutAff`, `full-negative` to `FullNeg`, `partial-negative` to `PrtNeg`, `neutral-negative` to `NeutNeg` |
| no `:wiki` | optional in UMR |
| `lemma-00` for a missing frame | allowed by UMR for a lexicon to be extended |
| contract layer | not part of UMR; drop it |
| `:ARG0`..`:ARG6` on every frame (R1) | the release mixes numbered roles with `:actor`, `:theme`, `:undergoer` on the same frames (`tell-01`, `sell-01`); no mechanical mapping exists |

**Scoring against the release (v1.1).** Because of the last row, a comparison with release graphs reports two Smatch scores: the plain one, and a role-agnostic one where every participant role (`:ARGn`, `:actor`, `:theme`, `:undergoer`, `:experiencer`, `:stimulus`, `:goal`, `:recipient` and their inverses) is replaced by one label in both graphs. The second one separates convention from error.

---

## 11. Versions and change

This is version 1.1 (2026-12-09; the changes are the last amendment below). Version 1.0 (draft) was revised on 2026-11-16 with DL7-DL10 and DEP-35 to DEP-37 (document level; no sentence-level rule changed). A change to a rule or a lexicon creates a new version; every dataset record stores the version it was produced under; a changed rule means the affected stages are run again from the sentence graph and no value is changed by hand. The machine-readable forms of the closed lists are `spec.json` and `lexicons.json`; `spec.json` still follows the older proposal and has to be regenerated from this document before any data is checked against it.

**Files.** `OUR_GUIDELINES.md` (this document), `examples.jsonl` (worked examples, each checked by the validator), `lexicons.json`, `spec.json`, `SOURCES.md` (what was read), `history/` (earlier drafts), and the registers of the official text in `registers/` (rules, closed lists, contradictions and worked examples of UMR 0.9, by line number).

---

## Amendments made during the 2026-11-24 consistency pass (the dataset was normalised to these)
- **Approximations** (C30): `around/about/almost/nearly` -> `approximately`, `over` -> `more-than`, written inside `:quant`/`:value` of the quantity (`:quant (a / approximately :op1 250)`); a percentage has the approximator around the node. `a couple` -> `2`.
- **Causal connectives** (C4): `because`, `so`, `owing to`, `given` are the `:cause` relation of the EFFECT clause; `cause-01` is used only for `X causes Y`. `although/though/despite` are `:concession`.
- **According to X** is `:source X` on the clause, never a `say-01` wrapper.
- **Nationality adjectives** (C18) are `nationality` nodes with the country name (`"Ukraine"`, not `"Ukrainian"`).
- **Names carry no `:refer-number`** (A10), also plural groups; named-entity types come from the C21 list (bands, labels, media outlets -> `organization`/`company`; species -> `plant`/`animal`; towns and villages -> `city`; deities, spirits, indexes -> `thing`).
- **Affix negation** (`noncompliance`, `unchanging`, `unfairly`, `impractical`) is not annotated (A9); `rather than` is not a negator.
- **Embedded questions** (yes/no: `:mode interrogative` alone since 2026-11-29; the `umr-unknown` part below is withdrawn) (`wonder if`, `know what`, `how they ...`) take `:mode interrogative`, plus `:polarity (u / umr-unknown)` for yes/no; the unknown is `umr-unknown`, never `amr-unknown`.
- **Possessives are always linked** (C-POSS, added 2026-11-25; mandatory for the gold, because an edit that renames or replaces the possessor must reach what it owns). Every possessive in the sentence (`its, his, her, their, our, my, your`, `X's`, `Xs'`) is one link between the possessor and the possessed, written in ONE of these ways: (1) `:possessor` from the possessed node to the possessor; when the possessor is already a node of the graph its VARIABLE is re-used (re-entrancy: `(d / doctor :possessor s12o)` for "JWHO ... its doctors"), never a copy; if the possessor is only a pronoun, a `person`/`thing` node with `:refer-person` and `:refer-number`; (2) `:part-of` / `:part` for body parts and parts of a thing ("your hands" = `(h / hand :part-of s15p)`); (3) the possessor is an argument of the possessed event noun ("his fears" = `fear-01 :ARG0 Sam`); (4) `have-org-role-92` / `have-rel-role-92` for a role noun with its organisation or person ("the clinic's owner"). A possessive inside a quoted name ("Women's Health Organization") is part of the name and needs no link. The program check is `judge.possessive_hints`; a sentence it flags must be fixed or explicitly confirmed by the reviewer in `out/final/poss_confirmed.json`, and `training/lora/build_data.py` refuses to build with an unconfirmed flag.
- **`name` as a common noun** (added 2026-11-25): the concept `name` is reserved for `:name` nodes (the checker rejects any other child). A common noun "name" ("a friend's name", "its original name", "replace the names") is the event noun `name-01` with `:ARG1` the thing named and `:aspect process`.
- **"instead of X"** (added 2026-11-25): there is no closed relation for it; X goes under `:other-role` of the clause it replaces ("instead of phone numbers, write down ..." = `:other-role (n / number :mod (p / phone))` on the writing event).
- **Modals are not nodes** (restated): can, could, may, might, should, must, will, would are not annotated at sentence level; a judge or reviewer must not report them as missing.

## Amendment of 2026-11-29: modal strength is in the sentence graph (reverses DEP-02)
The 2026-11-22 text kept modal strength out of the sentence graph. That was an error of the first reading and is withdrawn: the chosen parser is trained with `:modal-strength`, the release writes it, and the user confirmed it belongs at sentence level.
- **A-MODAL** Every event node (every node that has `:aspect`) MAY carry `:modal-strength <value>`, written right after `:aspect`. Values: `full-affirmative, partial-affirmative, neutral-affirmative, full-negative, partial-negative, neutral-negative`. It is NEVER on a node without `:aspect` (coordinators, persons, names, quantities). The value is decided by the rules of X3 (code: `dataset/code/parse/add_modal.py` (historical: needs archived inputs)); an event whose value the rules cannot decide (reported by another source, or a cue conflict) is left WITHOUT a value, not guessed. The checker (`5_standardize/check.py`) enforces the six values and `modal_on_non_event`; a missing value is not a failure.
- The judge and the repairer keep the values, report one only when it clearly contradicts the sentence, and give a value to any event node they add.
- DL3/DL6 (document-level modal tree) are built from these values; where they disagree with the sentence value the difference is reported.

## Amendment of 2026-11-29 (2): no `umr-unknown` in the sentence graph (withdraws A8's placeholder, the `:polarity (umr-unknown)` of A9/A1, DEP-15 and the embedded-question line)
Decision of the user: a graph never contains `umr-unknown`. Every place where it appeared is revised and assigned BY HAND by a reviewer who reads the sentence (worksheet: `data/umr_unknown_worksheet.tsv`); no placeholder is left.
- **A-NOUNK** The concept `umr-unknown` is forbidden (gate: `umr_unknown`). Where a value is unknown the reviewer chooses one of: (a) a concrete concept the sentence supports (a wh-word stands for the node it asks about: `person`, `thing`, `place`, `date-entity` for a time, a concrete concept otherwise); (b) drop the argument or attribute when the sentence does not express it (a role that is not in the text is omitted, not filled); (c) for a yes/no question, `:mode interrogative` alone, with NO `:polarity` attribute. `:polarity` takes only `-` (A9 is narrowed accordingly), and an attribute value is never a node except the node forms of `:quant` (A1).
- The judge, the repairer and the corrector are told never to write `umr-unknown`; the gate rejects any that remains, so a sentence with one is not accepted until it is assigned.
- Not decided here: whether a wh-question word should later get a dedicated convention. Until then (a) applies.

## Amendment of 2026-12-09: version 1.1, the standard of the v2 dataset
Why: an audit of v1 (2,271 sentences, 99 documents), the parser's errors on our 170 test sentences, a 60-sentence sample of the release gold (shared-task English test) and the training logs showed that several rules were applied in two ways, and that some of our spellings and types differ from the release for no reason. The v2 dataset is revised to this version; the plan is `docs/V2_REVISION_PLAN.md`.

New or changed rules:
- **Spelling principle** (section 0): meanings follow the guidelines, spellings follow the release.
- **S2, S2a**: the source spelling is kept (no tokenizer spacing); sentences that lost words in the source are removed; real sentences are never dropped.
- **C3**: an event nominal takes the roleset of its verb or noun frame (`abortion` = `abort-01`).
- **C11**: `lemma-00` is invalid when the inventory has a roleset for the lemma.
- **C18 / DEP-18**: a nationality is a `country` node, not `nationality`.
- **C20**: names keep accents; no article unless it is part of the official name; non-names are never `:name`.
- **C21**: the release's type names where they differ (`human-settlement`, not `city`).
- **C24, 3.5**: abstract predicates outside the table of 3.5 are invalid (the gate checks them); the table gains `have-degree-91`, `have-quant-91` and `include-91`.
- **R11 / DEP-11, 4.2, C25, C-POSS**: `:possessor`, not `:poss`.
- **A10**: `singular` is never written on common nouns; `plural` always on plural common nouns.
- **DEP-28**: with a speech cue the speech event MUST be written (speaker `:ARG0`, content `:ARG1`).
- **Section 10**: comparisons with the release report a role-agnostic Smatch beside the plain one.

Unchanged on purpose, although the data broke them (v2 enforces them): C24 (copula choice), R1 (numbered roles only; the release mixes in `:actor`/`:theme`, which we do not adopt), A5 (aspect procedure, habitual first), X3 / A-MODAL (hedges are not full-affirmative).

### Amendment of 2026-12-10 (version 1.2: the document level)

Made before the document level of v2 is built, from the 6-document pilot and a comparison with the document blocks of the English release. The condensed form for annotators is `DOC_REVIEW_SHEET.md`.
- **DL3**: modal sources are conceivers (`author`, `null-conceiver`, the entity who says or believes), as in the release; they were speech events. Each conceiver hangs from `author` or from the outer conceiver.
- **DL6**: one modal strength per event, the sentence graph's; disagreements go back to the sentence level; missing values are filled at the document level and written back.
- **DL2 anchors** (second pass, same day): the anchor of every event is fixed by rule (`doc_skeleton.py`): a subordinate event links to the nearest event above it in its sentence graph; the first main event of a sentence to the first main event of the previous sentence; a coordinated main event to the main event before it. Only a main event may take another earlier anchor, when a time word or explicit reference of its sentence points there (recorded with the words). Annotators choose the relation only. This makes the tree a function of the graphs, so it is consistent across documents and learnable.
- **DL11** (new): export in the release's `(parent :rel child)` order; fixes the reversed temporal links of the v1 exporter.
- **A9 enforced**: a negated event with an affirmative strength now fails the gate (`v11_negated_affirmative`); 7 v2 graphs were corrected.
- **S1/S2a applied**: list items that are full sentences are kept without their number or bullet, and sentences the splitter cut at an abbreviation or after a quoted exclamation are rejoined (39 sentences restored, 19 rejoined in the new documents).

Unchanged on purpose: DL1 (no document-creation-time node) and DL2 (events only as temporal anchors). The release also anchors events to a document-creation-time node (by tense) and to time expressions; that layer is mostly deterministic (tense, dates) and is added later by program on top of the event tree, not by the annotators (decision 2026-12-10).


### Amendment of 2026-12-13 (version 1.3: loops and list markers; applied in v3)

Decided with the user after the official validator run on v3 (evaluation session, `comparison/V3_POLISH_PROPOSAL.md`).
- **N1a (no loop in meaning direction).** Following the relations in their meaning direction (an inverse `:X-of` read as `:X` the other way) MUST NOT lead from a node back to itself. When a modifier M hangs from a node X AND takes X as one of its own arguments, the link is stated twice; keep ONE:
  - with a meaning relation (`:purpose`, `:condition`, `:temporal`, `:manner`, `:cause`, `:concession`): keep that relation and drop M's argument that points back to X, which is understood (`a representation to facilitate reasoning` = `represent :purpose (facilitate-01 :ARG1 reasoning)`, not `... facilitate-01 :ARG0 represent`). The scope is unchanged: `or :condition (allow-01)` still conditions every conjunct;
  - with `:topic` or `:mod`: keep the argument as a relative clause (R4, `post :ARG0-of (ask-02 ...)`) and drop the `:topic`/`:mod`.
  A loop through three or more nodes is broken at the link the sentence states least directly; it is decided case by case. `[U 2-1; validator cycle check]` **V**
- **N8 / 4.2 `:li` (clarified).** `:li` is only for the marker of an item in a list, written as in the text and quoted (`:li "(a)"`, as in the UMR guidelines). A reference to a numbered thing (`steps 6 & 7`, `stage 2`) is not a list marker: it is `:ord (o / ordinal-entity :value 6)`, as the data already writes `stage 2`.

### Amendment of 2026-12-13 (version 1.4: five conventions made uniform; applied to v3 and the expansion)

Decided with the user ("whatever keeps us consistent") after the agent passes on the expansion showed each of these written in two or three ways. Each follows PropBank, the existing rules (A9, the "instead of" note of 2026-11-25) or the v3 majority.
- **seem-01** (PropBank): `:ARG1` is what seems (the situation or attribute, usually a clause), `:ARG2` only the perceiver ("seems *to me*"). An attribute or clause is never `:ARG2`.
- **involve-01** (PropBank): `:ARG1` is the part or participant included, `:ARG2` the whole, activity or group it is included in, `:ARG0` a causer. "The method involves two steps" = method `:ARG2`, steps `:ARG1`; "people involved in the accident" = people `:ARG1`, accident `:ARG2`.
- **Negation without a negator word** (A9 applied): `instead of X`, `fail to X`, `X-free`, `lack`, `refuse`, `under-explored` have no `:polarity -`; the meaning stays lexical. `instead of X`: X under `:other-role` of the clause it replaces (note of 2026-11-25), and an event X is `full-negative` (it does not take place). `fail to X`: `fail-01 :ARG1 <who fails> :ARG2 X` (PropBank: ARG1 thing failing, ARG2 task), X `full-negative`. `X-free`: lexical, one concept as the data writes it (`stress-free`, `bug-free`), no polarity.
- **"can't help but V"** (v3): `help-02 :polarity - :ARG1 V`, help-02 `full-negative`; V is `full-affirmative` (it happens).
- **S2a applied**: a sentence whose source text lost words (link or template text removed by the source dataset: "an average speed of.", "six La Liga, four, four") is kept in the files with `excluded: "source damaged"` and left out of counts, splits and evaluation; its graph is not used.

### Amendment of 2026-12-18 (version 1.5: percentages, numbered references, citations; applied to v3 and the expansion)

Decided with the user after a regex pass over all the data found these written in several ways. Two of them were already rules (C28, C30, amendment 1.3) that a few graphs broke; the third is new.
- **Percentages (C28, C30 clarified).** Every percentage of the text is a `percentage-entity` with `:value`; never a bare number under `range`, an approximator or `:value` of another concept, and never `percent-entity`. An approximator or a range goes around the percentage, as for other quantities: `:quant (a / approximately :op1 (p / percentage-entity :value 75))`; "6-7%" = `(r / range :op1 (p / percentage-entity :value 6) :op2 (p2 / percentage-entity :value 7))` (8 of 13 ranges were already written so; the other 5 were changed).
- **Numbered references (amendment 1.3 applied).** "Section 4.4", "Figure 2", "step 3" and a bare "7 contains our remarks" are `:ord (o / ordinal-entity :value N)` on the thing referred to (103 of 107 cases already were); a number is never written as the `:name` of a section, figure, step or point. Numbers that are part of a real name stay in the name (Flight 447, USB 3.0, Route 1, the series 52).
- **Citations (new).** "X et al." and "X and Y (2001)" in running text are the people cited, written like other people: `(p / person :name (n / name :op1 "X"))`, one node per name, joined with `and` when there are several; the year, if given, as `:temporal (d / date-entity :year 2001)`. "et al." is never part of the name; the cited group "X et al." is `:refer-number plural` (A10 refined below). A list of cited works in parentheses ("(e.g., Gu, Kelly, and Xiu; Patton and Weller)") is written as `:example` of what it illustrates, one `and` per work; a person cited twice is the same node.
- **Entity types (C21 amended).** A named entity whose type is a synonym or spelling variant of a type of the list takes the list type (`movie`/`film` -> `work-of-art` only when it is listed so; `airplane`, `plane` -> `aircraft`; `website`, `app` -> `computer-program`; `university`, `college`, `school` -> `academic-organization`; `street`, `highway`, `route` -> `road`; `continent` -> `world-region`; `disease` -> `biomedical-entity`; the full map is `~/Desktop/SEMPROJ_archive/2026-12-18_types/mapping.json`). A type that says more than any list type (`horse`, `court`, `algorithm`, `theory`, `church`) is kept rather than replaced by a broader one or by `thing`, so that the graph does not lose meaning; `thing` is only for an entity no word describes. Named wars stay `war-01`: they anchor temporal links. 531 named nodes were mapped (155 graphs of v3, 413 of the expansion).
- **A10 refined.** A name that refers to one individual carries no `:refer-number` and no `:refer-person 3rd` (50 removed: "Cindy", "Edwards"). A name keeps `:refer-number plural` when the text speaks of several things or people under it: a model, type or product ("two L-100 aircraft", "AK-47 rifles", "Model 1822 muskets"), a plural title ("two Academy Awards"), coordinated names that share a plural head ("Elmwood and Forest avenues"), and a cited group "X et al." (174 kept, 16 added). A name keeps `:refer-person 2nd` (or `1st`) when it is the person spoken to (or the speaker): "Hey Lucy, do you remember ..." (5 kept). This replaces the sentence "names ... carry no `:refer-number`" of A10 and the note of 2026-12-09.
