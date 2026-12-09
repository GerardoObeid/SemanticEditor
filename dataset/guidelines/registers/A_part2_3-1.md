# Rule register A: official UMR guidelines 0.9, lines 420-2632 (Part 2, Part 3-1)

Source: /Users/gerardo_obeid/Desktop/SEMPROJ/dataset/5_llm/cache/umr_guidelines_0.9.md. All line numbers refer to that file. "unverified" = my reading, not stated outright in the text. Non-English examples are used only where they show a language-independent principle.

## 1. Rules

### 1a. Graph basics, concepts, relations, attributes (Part 2-1, 2-2)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| A-R1 | 424, 523 | The sentence graph must be a single-rooted, directed, node- and edge-labelled graph; nodes are concepts, edges are relations. | structure | F | "single-rooted, directed, node- and edge-labeled graph" (424) | incomplete: connectedness, acyclicity and what happens with multi-sentence input are not stated | clarify: require exactly one root, all nodes reachable from root, reentrancy only by variable reuse |
| A-R2 | 430-441 | Every node is written `(var/ concept ...)`, relations as `:rel`, re-entrancy by repeating the variable. | structure | F | `:ARG1 p` (434) | incomplete: uniqueness of variables is never stated; examples violate it (see C-12) | clarify: variables unique per graph, declared once |
| A-R3 | 446 | A concept may be a plain lemma (e.g. `today`) when no sense is used. | vocabulary | F | "`today` ... is a lemma" (446) | incomplete: lemma casing, handling of inflected/derived words (pupil, bush) not specified | clarify: lowercase lemma of the head word |
| A-R4 | 447, 551-553 | For English predicates the concept is a sense-disambiguated PropBank frame (`taste-01`). | vocabulary | F | `taste-01` (447) | contradicts: many English examples use bare lemmas for predicates (`drink`, `make` 1452-1453, `defend` 2365, `sleep-01` 1658) | clarify: English predicates always PropBank `lemma-NN`; bare lemma only for non-predicate (nominal/entity) concepts |
| A-R5 | 2033 | When no sense inventory exists, use the lemma; a predicate to be added to a lexicon later gets suffix `-00`. | convention | F | "the suffix -00 can be added" (2033) | incomplete: whether `-00` is allowed for English (where inventory exists but lacks the frame) is not stated | clarify: for English use `-00` only for predicates missing from PropBank |
| A-R6 | 448-449, 1887-1889 | A multi-word expression that forms one concept is written by concatenating the lemmatised words (`more-than`, `take-out-11`). | convention | F | `take-out-11` (1888) | ambiguous: hyphen joins in 1888, 1932 (`jump-on-bandwagon-09`) but underscore at 2324 (`go_out-17`); when to form MWE "determined language by language" (449) and never given for English | modify: always hyphen; supply an English MWE criterion/list |
| A-R7 | 450 | Each named entity gets a named-entity type concept plus a `name` concept; the surface name is given as string constants. | structure | F | `(p/ person :name (n/ name :op1 "Edmund" :op2 "Pope"))` (431-432) | none | adopt |
| A-R8 | 451, 666-704 | Abstract concepts (no corresponding word) are introduced where the concept is inferred, e.g. `ordinal-entity`, `have-91`, quantity and date concepts. | convention | S | `ordinal-entity` (451) | incomplete: no complete list of abstract concepts in this range (see 3-1-3-8 comment at 2028 "we need a list of such predicates") | clarify: closed list in our guideline (collect in Closed lists) |
| A-R9 | 455, 553-577 | English participant roles are the PropBank numbered roles `:ARG0`, `:ARG1`...; generic roles (`:actor`, `:undergoer`) are only for languages without frame files. | vocabulary | F | "`:ARG0` and `:ARG1` are participant roles defined for `taste-01`" (455) | contradicts: English examples with `:actor`/`:undergoer` (1454, 1462, 1463, 1530-1531 region, 2503, 2508) and `:actor`-style in Part 3-1-3-2 | adopt for English; fix examples |
| A-R10 | 456, 777-784 | Non-participant relations (`:temporal`, `:ord`, `:range`, `:mod`, `:medium`, `:topic`...) are listed in Part 3-2-2 (out of range). | vocabulary | F | `:temporal (t2/ today)` (435) | incomplete: list is outside my range; examples here use `:time`, `:place`, `:location`, `:goal`, `:extent`, `:frequency-of`, `:Place-of` (1940, 2405, 2332, 2532, 2595, 2009, 763) without definition | clarify: check against 3-2-2 register |
| A-R11 | 458-467 | UMR has seven attribute types: Aspect, Polarity, Mode, Quantity (`:quant`), Value (`:value`), Degree (`:degree`), Reference (`:ref-person`, `:ref-number`). | attribute | F | (458-467) | ambiguous: "seven" counts Reference as one type though two relations; `:modstr`, `:modpred`, `:quot` are listed separately as "modal values" (469) and are not counted | clarify: define attribute list as an explicit set of relation names |
| A-R12 | 461, 805-812 | Annotate `:aspect` only on eventive concepts. | attribute | S | "Aspect is annotated for eventive concepts only" (461) | incomplete: not stated that EVERY event must carry `:aspect`; many examples omit it (1692-1715 partly, 1932-1941 no modstr, 2073-2080 none) | clarify: define when aspect is obligatory (every event node) |
| A-R13 | 461, 1555 | Aspect values at default granularity are `Activity`, `Habitual`, `State`, `Endeavor`, `Performance`. | vocabulary | F | (461, 810-811) | contradicts: examples use `Process` (627, 1705, 2131, 2132 region) which is not in this list | modify: fix closed list, replace `Process` in tests; (Part 3-3-1 decides) |
| A-R14 | 462, 830-835 | `:polarity` takes only the negative value (`-`); it is annotated when there is an overt negation marker or negating affix at the sentence level. | attribute | T | "Polarity is only annotated for negative polarity" (462) | contradicts: negated events in examples carry only `:modstr FullNeg`/`NeutNeg` with no `:polarity -` (1475, 1497, 2160, 2333, 2408) but others carry both (2206-2207, 2537-2538, 2558-2559, 2610/2620) | modify: one deterministic rule (e.g. overt negator => `:polarity -` on that event AND matching modstr) |
| A-R15 | 830-835 | Propositional negation belongs to the document-level modal annotation and `:modstr`; `:polarity` only flags overt negation exponents (including negating affixes, e.g. `unhappy`) for later scope/modal use. | scope | S | "morphologically negated adjectives like _unhappy_" (834) | ambiguous: whether `unhappy` becomes `:polarity -` on `happy` is implied, not shown; no example | clarify: decide explicit list of negating affixes (un-, non-, -less ...) or drop affix polarity |
| A-R16 | 463 | `:mode` is typically on the main predicate; values `imperative`, `expressive`, `interrogative`. | attribute | T | (463) | contradicts: values are capitalised in examples (`Imperative` 2232, `Interrogative` 2200, `Expressive` 2055); also used on non-main predicates (2200, 2207, 2247) | modify: fix case and scope of `:mode` |
| A-R17 | 464, 2-2-5 | `:quant` value is a number. | attribute | F | `:quant 3` (841) | contradicts: `:quant A` (2076), `:quant (a/ approximately :op1 570)` (2040), `:quant 6,000,000` (740, with commas) and quant used as non-numeric flag for "less trained annotators" (817-819) | modify: define numeric (digits only, no commas) vs node-valued vs scope-quantifier values |
| A-R18 | 465, 436 | `:value` is a numerical attribute (used with `ordinal-entity`). | attribute | F | `:value 1` (436) | incomplete: other uses deferred to 3-2-2 | adopt |
| A-R19 | 466 | `:degree` takes `intensifier`, `downtoner` or `equal`. | attribute | F | (466) | contradicts: example 1936 uses `:degree (f / far)` and 1971 `:degree (x20/大-01)` as nodes, not attribute values | modify: separate attribute `:degree` (3 values) from relation use |
| A-R20 | 467 | `:ref-person` takes a person feature (`1st`, `2nd`, `3rd`); `:ref-number` takes `Singular`, `Dual`, `Paucal`, `Plural`; used for pronouns, indexed/implicit arguments and overt nominal number. | attribute | F | `:ref-person 1st :ref-number Singular` (621-622) | contradicts: `:ref-person Obviative` (1349, Arapaho); `:refer-person Plural` typo (2612); list "e.g." so open-ended | clarify: English uses only 1st/2nd/3rd and Singular/Plural |
| A-R21 | 467, 489, 2224 | Count nouns referring to participants carry `:ref-number`; this is how "overt nominal number" is represented. | attribute | S | `(b/ boy :ref-number Singular)` (488-489) | incomplete/contradicts: omitted on `water` (841), `chicken` (2327), `check` (2461), `pupil` quantified with number (2040), `loon` (1934), `questions` (2075), `army` (2381) | clarify: state precisely which nouns get `:ref-number` (count, non-quantified? mass excluded?) |
| A-R22 | 469-473 | Modal relations `:modstr`, `:modpred`, `:quot` are annotated at sentence level even though the modal structure is document-level. | attribute | S | (469-473) | incomplete: values of `:modstr` (`FullAff`, `PrtAff`, `NeutAff`, `FullNeg`, `NeutNeg` seen) and `:quot` are defined in Part 4-3 (out of range); `Aff` seen at 1756 | clarify: closed list from 4-3 |
| A-R23 | 481-502 | Modal predicates (`possible-01`, `obligate-01`) are NOT graph nodes in UMR; the modality is on the event via `:modstr` and the document-level `:modal` structure. | structure | T | "The boy can go" -> `go-01 ... :modstr NeutAff` (493-497) | ambiguous: example 2b gives `can` => `:modstr NeutAff` while "should", "might" aren't mapped here; no table in range | clarify: table of English modals -> modstr (Part 4-3) |
| A-R24 | 504 | A `scope` concept represents relative scope of quantifiers and negations (details A-R93 onward). | scope | S | - | none | adopt |
| A-R25 | 505-506, 845 | UMR-new elements: `:aspect`, `:degree`, `:ref-person`, `:ref-number`, scope concept. | attribute | F | (845) | none | adopt |
| A-R26 | 553-577 | A predicate's participants are daughters of the predicate linked by participant-role edges. | structure | F | (567-568) | none | adopt |
| A-R27 | 610-614 | The same concept may label a verb, noun or any other part of speech expressing the same semantics (`travel-01` for "travelled" and "his travels"). | convention | T | `(t/ travel-01 :ARG0 (p2/ person ...))` (623-624) | none | adopt |
| A-R28 | 636-651 | Several words that cannot be semantically decomposed (idioms) are annotated as one concept. | convention | S | "elvongkeskama tayep" 'rescue' (642-646) | ambiguous: "cannot be decomposed felicitously" has no operational test | clarify: closed MWE list for English |
| A-R29 | 668-682 | Use an abstract concept (e.g. `have-91`) instead of a language/word-specific one where this makes annotation cross-linguistically comparable. | convention | S | `have-91` for "exist" verb (676-678) | none for English except see A-R50 | adopt |
| A-R30 | 698-704 | Quantities use abstract concepts `distance-quantity`, `temporal-quantity`, `monetary-quantity`; dates use `date-entity`. | vocabulary | F | `temporal-quantity :quant 5 :unit (m/ month)` (719-721) | incomplete: complete list of `-quantity` concepts not in range; `:unit` value uses a plain concept | clarify: closed list |
| A-R31 | 745-749 | Rates use `rate-entity` with `:ARG1`/`:ARG2`. | vocabulary | F | `(r/ rate-entity :ARG1 1 :ARG2 (t/ temporal-quantity ...))` (745-748) | incomplete: only one example; `:ARG1 1` constant | clarify: define roles |
| A-R32 | 767-768, 781-783 | A `date-entity` takes temporal relations `:year`, `:month`, `:day` etc. | structure | F | `:year 1966` (768) | incomplete: full relation list in 3-2-2 | clarify |
| A-R33 | 788-795 | `:mod` covers all typifying modifiers; `:medium`, `:topic`, `:group` remain as finer values under `:mod` on a lattice. | vocabulary | S | "women's magazine" (791) | ambiguous: when to choose `:mod` vs finer value or `:ARG1-of X-nn` property form (compare `:mod (n/ new)` 2572 vs `:ARG1-of (h/ hot-05)` 1904, `:ARG1-of (m/ moral-02)` 1950) | clarify: decision rule for adjectives |
| A-R34 | 796-801 | Aspect is the `:aspect` attribute; `:duration` and `:frequency` remain as relations for finer aspectual information. | attribute | S | `:frequency (r/ rate-entity ...)` (745) | incomplete: when `:duration`/`:frequency` are additionally required | clarify |
| A-R35 | 801 | `:other-role` is the relation for meanings with no straightforward annotation. | vocabulary | F | (801) | incomplete: no use conditions | clarify: allowed only as last resort |
| A-R36 | 809-812 | Attributes attach a value from a closed list to a concept node. | structure | F | (809) | none | adopt |
| A-R37 | 823-829, 837-843 | In mensural constructions the substance is the head and the measure term is a modifier via `:unit`, even for loose measures (cup, bag, bottle). | structure | T | `(w/ water :quant 3 :unit (b/ bottle))` (840-842) | incomplete: container vs measure ("bowl of punch" 2530 has `:unit` but no `:quant`); AMR-style `:ARG1` of container not excluded | clarify: when no number, still `:unit` |

### 1b. Event identification (Part 3-1-1)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| A-R38 | 856-858 | Events are identified by semantic type plus information packaging, not by part of speech. | procedure | S | (857-858) | none | adopt |
| A-R39 | 905-909 | A word/phrase is an event if it is a process OR is predicated (bold cells of Table 2). | procedure | S | Table 2 (896-900) | none | adopt |
| A-R40 | 913-932 | Predicated processes (unmarked verbs, finite, independent or dependent clauses) are always events. | procedure | T | "*repaired*", "*went*" (925-926) | none | adopt |
| A-R41 | 936-958 | Processes in reference or modification (event nominals, non-finite complements, participles, relative clauses) are events. | procedure | S | "The storm damaged the roads" (949), "wanted to go" (952) | ambiguous: `storm` is listed as an event nominal; no test for process-denoting nouns beyond semantics | clarify: guideline needs a testable criterion or word list |
| A-R42 | 960-967 | Event status does not depend on morphology (non-deverbal event nouns are events; deverbal non-process nouns are not). | procedure | S | `ceremony` event (971), `driver` not (975) | none | adopt |
| A-R43 | 977-993 | The same word is an event or not depending on whether it denotes a process (`final exam` as event vs physical object). | procedure | S | (984, 988) | none | adopt |
| A-R44 | 995-1003 | Participles/non-finite forms are events unless part of a compound; test: the described event must be ongoing at reference time. | procedure | S | `floating hospitals` vs `firing squad` (997-998) | none | adopt |
| A-R45 | 1009-1013 | Predicated states with two places (`love`) are annotated like predicated processes (ordinary predicate node). | procedure | T | "My cat loves wet food" (1017) | none | adopt |
| A-R46 | 1019-1022 | Predicated states and entities in non-verbal clauses use special abstract predicates. | procedure | S | Table 3 (1026-1034) | none | adopt |
| A-R47 | 1039-1052 | There are four semantic types of non-verbal clause (possession, location, property, object); possession and location are additionally "thetic/presentational"; object predication is "predicational" or "equational". | vocabulary | S | Table 3 | ambiguous: predicational vs equational depends on context ("can be difficult to distinguish" 1047-1048) | clarify: decision test (is the object a category or a specific referent?) |
| A-R48 | 1054-1056, 1068-1109 | Label the non-verbal clause event with the predicate from Table 4: `have-91`, `belong-91`, `exist-91`, `have-place-91`, `have-mod-91`, `have-role-91`, `have-rel-role-92`, `have-org-role-92`, `identity-91`. | vocabulary | F | (1068-1109) | ambiguous: three object-predication predicates are listed under one clause type with no rule for choosing among them | clarify: choice rule (role/kinship/organisation) |
| A-R49 | 1056 | `have-91` and `belong-91` are abstract, not the PropBank `have-03`/`belong-01`. | convention | F | (1056) | contradicts: `have-03` used for "you have a black heart" (2022) while "has 570 pupils" uses `have-91` (2037) | clarify: when `have-03` is still allowed (non-possession senses only) |
| A-R50 | 1064-1109 | Table 4 column "If Phrasal" gives the relation (`:poss`, `:place`, `:mod`) used when the meaning is expressed by a phrase rather than a clause; for object predications the cell repeats the predicate name. | structure | S | `:poss`, `:place`, `:mod` (1070-1090) | ambiguous: "phrasal" is not defined; the column is not mentioned in the prose; cells for have-role-91 etc. just repeat the predicate | clarify: define "phrasal" (no predicate verb, nominal modifier) |
| A-R51 | 1116-1141 | States and entities in modification or reference are NOT events (`tall man`, `man who is tall`, `his happiness`, `man who is a doctor`, `the doctor`). | procedure | S | (1123-1141) | ambiguous: `who is tall` is a clause with copula, which could count as predication (1009: "anything that is predicated is an event"); relation to Table 2 "relative clauses" cell (898-899) | clarify: state explicitly that relative-clause copular predicates are modifiers, give the target graph (`:mod`? `:ARG1-of`?) |
| A-R52 | 1143-1154 | A causal relation is an event when predicated (`caused`) but not when expressed by a connective (`because of`). | procedure | S | (1150-1154) | incomplete: the graph for `because (of)` (`:cause`) is only given at 2348/2402 | adopt |
| A-R53 | 1160-1164 | Add an implicit event only if clearly required; "when in doubt, don't add". | procedure | S | (1163-1164) | incomplete: what the node looks like (concept, sense, aspect, modstr) is not specified | clarify |
| A-R54 | 1166-1184 | An implicit event whose antecedent event is in the text is annotated as coreferent with that event. | procedure | S | `stopped [smoking]` (1173-1175) | incomplete: coreference is document level (Part 4-1); sentence-level graph is not described | clarify |
| A-R55 | 1186-1209 | An implicit event with no antecedent takes the most abstract/least specific event concept (`say`, `go`), never a guessed specific one (`sail`). | procedure | S | `[to go]`, `[they said]` (1194, 1199, 1203-1209) | none | adopt |

### 1c. Named entities (Part 3-1-2)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| A-R56 | 1216 | Every named entity gets a type from Table 5. | vocabulary | F | `nationality`, `person` (1216) | incomplete: no fallback when no type fits; `thing` (1348, 1901) and `place` (2197, 2405) are used but absent from Table 5 | clarify: add generic fallback types |
| A-R57 | 1220-1225 | Nationality adjectives of named entities are `nationality` with `:name`; "businessman" is `have-role-91` with `:ARG3`. | structure | T | (1220-1225) | contradicts project policy: includes `:wiki` | modify: drop `:wiki` (project decision) |
| A-R58 | 1229, 1237-1276 | The hierarchy in Table 5 is the complete type vocabulary (Class > Type > Subtype). | vocabulary | F | Table 5 | ambiguous: naming inconsistent (underscore `social_group`, `international_organization` vs hyphen `celestial-body`, `geo-political-entity`); `canal` appears under facility, in the commented table under geographic; `company` and `business` both; row layout of `cultural-artifact` is malformed | modify: normalise names |
| A-R59 | 1233-1234, 1278-1299 | Commented-out older table is not normative. | convention | F | HTML comments | incomplete: differences vs Table 5 (e.g. `military`, `team`, `league`, `political-party`, `market-sector`, `political-movement`, `product`, `publication`) not explained | clarify: treat Table 5 only |

### 1d. Concept-word mismatches (Part 3-1-3)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| A-R60 | 1309-1312 | Morphologically complex words need not be decomposed; one word may map to several concepts. | convention | S | - | none (language-independent) | adopt |
| A-R61 | 1354-1362, 1410-1413 | Indexed (affix-expressed) or implicit arguments are annotated like free pronouns, using the entity concept (`person`, `thing`) with ref attributes. | procedure | S | `(p/ person :ref-person 1st :ref-number Singular)` (1342-1344) | none (language-independent; in English this is pro-drop/imperative subjects, e.g. 2220) | adopt |
| A-R62 | 1410 | If an indexing affix is coreferent with an overt nominal argument in the clause, do not annotate it separately. | procedure | T | Table 6 (1410) | none | adopt |
| A-R63 | 1364-1397, 1415-1423 | Incorporated noun: separate argument concept if no independent NP for it can occur; "verbal classifier": no separate concept. | procedure | S | Table 6 | none for English (non-English only) | adopt (note: not applicable to English) |
| A-R64 | 1438-1446, 1524-1531 | Valency-changing categories: identify two events iff verb root and the valency-change concept can be negated independently; else one event. | procedure | S | "unity under negation" (1439) | ambiguous: negation test is a native-speaker judgement | clarify: English: periphrastic `make X V` = two events |
| A-R65 | 1441-1498 | In English causatives with `make`, create a cause event: `(d/ drink :cause (m/ make ...))`, negation applied per event via `:modstr`. | structure | F | (1450-1481) | contradicts: uses `:actor`, `:undergoer`, no PropBank sense numbers; `:cause` child is the causer-event with the effect as root | modify: use `:ARGn`/senses; confirm `cause-01` vs `:cause` (see C-8) |
| A-R66 | 1551-1555 | Phasal aspect (inchoative, completive, continuative) is never a separate event; it only informs `:aspect`. | procedure | S | `mu-re 'become black'` -> single `have-mod-91` (1563-1572) | incomplete: mapping from phasal meaning to aspect value is in 3-3-1 (out of range); English phasal verbs (begin, stop, continue) not discussed here though `stopped [smoking]` (1173) | clarify |
| A-R67 | 1575-1580 | Modal auxiliaries (might, should) and temporal auxiliaries (have, be in perfect/progressive) are not events. | procedure | T | "He might/should go", "She has gone/is going" (1577-1580) | none | adopt |
| A-R68 | 1584-1590, 1594-1621 | `want` is an independent event in English (desire can be modalized independently); the wanted event is its `:ARG1` with `:modpred` pointing back to the wanting event. | structure | F | `(g/ go-01 ... :modpred w)` (1600-1604) | ambiguous: direction of `:modpred` (child -> parent variable) is not explained; `modstr` absent on `go-01` | clarify |
| A-R69 | 1623-1629 | In a language where the desire cannot be modalized independently, no separate event is created; conatives, optatives, frustratives follow the same test. | procedure | S | (1623-1629) | incomplete: results for English `try`, `wish`, `fail` are not stated | clarify: English decision for try/wish/fail |
| A-R70 | 1635-1640 | Associated motion is a separate predicate iff it can take its own arguments (source/goal NPs); otherwise one event. | procedure | S | `while coming here from Puerto Casado` (1676-1677) | none | adopt |
| A-R71 | 1675-1679, 1658-1672 | English "while coming here" = two events: `sleep-01` with `:temporal (c2/ come-01 ...)`. | structure | F | (1666-1670) | none | adopt |
| A-R72 | 1684-1687 | Light verb construction: create the concept from the eventive noun (`interview-01`), drop the light verb; the verb may contribute to aspect. | procedure | S | `do interviews` -> `interview-01` (1708) | incomplete: no light-verb list or test; verb-to-aspect mapping not shown | clarify |
| A-R73 | 1722-1730 | In English, predicate nominals and possessives/locatives use the abstract Table 4 predicates, not the verbs `be`/`have`. | procedure | S | `(h/ have-role-91 ...)` for "is an American businessman" (1220) | contradicts: 1729-1730 says "one could simply identify the 'have' or 'be'-verb as a predicate" | modify: delete that sentence; always abstract predicate |
| A-R74 | 1774-1779 | With no overt predicate word (juxtaposition), recognise the clause type and use the abstract predicate with the numbered roles of Table 8. | procedure | S | (1749-1756) | none | adopt |
| A-R75 | 1781-1783 | With predicativized arguments, still build an abstract predicate and an argument concept for the predicativized word. | procedure | S | `ɨara-yara` -> `have-91 :ARG2 canoe` (1765-1771) | none (non-English; language-independent) | adopt |
| A-R76 | 1788-1881 | Role inventory of non-verbal predicates (Table 8): have-91 ARG1 possessor, ARG2 possessum; belong-91 ARG1 possessum, ARG2 possessor; exist-91 ARG1 location, ARG2 theme; have-place-91 ARG1 theme, ARG2 location; have-mod-91 ARG1 theme, ARG2 property; have-role-91 ARG1 theme, ARG2 reference point, ARG3 object category, ARG4 object category(2); have-org-role-92 ARG1 theme, ARG2 organization, ARG3 title, ARG4 job description; have-rel-role-92 ARG1 theme, ARG2 relative, ARG3 theme's role, ARG4 relative's role, ARG5 relationship basis; identity-91 ARG1 theme, ARG2 equated referent. | vocabulary | F | Table 8 | contradicts: `exist-91` example uses only `:ARG2` for theme and `:mod` for locative (2050-2053); have-role-91 "ARG3 object category, arg1 / ARG4 object category, arg2" is unexplained; role `have-rel-role-92 :ARG3 (grandmother)` without ARG2 (1455-1456) | clarify: define ARG3/ARG4 of have-role-91; state which roles may be omitted |
| A-R77 | 1888-1889 | A multi-word concept may carry a sense number (`take-out-11`). | vocabulary | F | (1888) | none | adopt |
| A-R78 | 1927-1941 | Idioms get one concept with its own arguments (`jump-on-bandwagon-09 :ARG0 :ARG1`). | structure | F | (1932-1941) | ambiguous: `:ARG1 (p / person ...)` is "his wagon" turned into a person; no explanation | clarify |
| A-R79 | 1943-1944 | Non-predicate multi-word concepts are plain concatenations without sense number (`as-well`). | vocabulary | F | `:mod (a2/ as-well)` (1956) | none | adopt |
| A-R80 | 1962-1964 | Chinese: characters of one concept are segmented into one word; discontinuous MWEs still form one concept. | convention | T | - | none (not English) | drop for English guideline |
| A-R81 | 1998-1999 | Constructions that map several words to one concept use abstract predicates (e.g. `correlate-91` for "the X-er, the Y-er"). | vocabulary | S | (2003-2025) | incomplete: only one such predicate given; "we need a list of such predicates" (2028); example uses `have-degree-91 :ARG1 0` (2018-2019) with a malformed constant | clarify: closed list |

### 1e. Word senses (Part 3-1-4) and scope (Part 3-1-5)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| A-R82 | 2033 | Sense disambiguation requires an inventory; for English the PropBank frame files provide senses for predicates and their arguments. | vocabulary | F | (2033) | none | adopt |
| A-R83 | 2035-2043 | "The school has approximately 570 pupils" -> `have-91 :ARG1 school :ARG2 (pupil :quant (approximately :op1 570))`. | structure | F | (2037-2042) | contradicts: `:quant` not numeric (see A-R17); `pupil` has no `:ref-number Plural` | clarify |
| A-R84 | 2065-2069 | Scope is annotated only when elements are interpreted out of textual order; the default is textual order. | scope | S | (2067-2068) | ambiguous: two different triggers are given: "out-of-order" (2068) vs "diverges from the lexical default" (2099) | clarify: single trigger |
| A-R85 | 2072-2080 | Scope node: `:Pred-of (s/ scope :ARG0 p :ARG1 q)` attached to the predicate, ARG0 outscoping ARG1 (unverified). | structure | F | (2078-2080) | incomplete: argument order semantics not defined; `:Pred-of` capitalisation and relation not defined elsewhere in range; `:quant A` value undefined; negation `:polarity -` is put on `question` not on the predicate | clarify: formal definition, quantifier value list |
| A-R86 | 2083-2089 | Distributive vs collective ambiguity exists with quantifiers, numerals and plural arguments; default readings follow lexical semantics. | scope | S | (3a-3c) 2093-2097 | none | adopt as background |
| A-R87 | 2089, 2099 | Do NOT annotate scope for summation readings. | scope | S | `Ten hurricanes hit six states` (2097) | none | adopt |
| A-R88 | 2099 | Do NOT annotate scope when the reading follows from lexical semantics. | scope | S | `run`, `carry a piano` (2099) | ambiguous: depends on world knowledge | clarify: word list |
| A-R89 | 2099-2107 | Annotate scope only when an overt element (`together`, `each`) forces a non-default reading. | scope | T | (4a)-(4c) 2103-2107 | incomplete: no graphs given for (4a)-(4c) | clarify: supply target graphs |

### 1f. Discourse relations (Part 3-1-6)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| A-R90 | 2113 | Discourse relations cover event-event relations expressed obligatorily by conjunctions or deranked verb forms; NOT optional discourse adverbs. | convention | T | (2113) | ambiguous: boundary of "optional discourse adverbs" (then, still, so) undefined | clarify: word list |
| A-R91 | 2117 | Annotators may choose finer lattice values when confident, coarser when in doubt. | procedure | S | (2117) | ambiguous: "confident" is subjective; not machine-checkable | modify: fix a default (coarse) value per connective |
| A-R92 | 2117 | Coordination and subordination expressing the same relation should NOT be annotated differently. | procedure | S | (2117) | contradicts: examples give different graphs for the two forms (2272-2285 temporal vs `and`; 2291-2316; 2323-2339) | modify: single graph per relation |
| A-R93 | 2121-2137 | Disjunction: abstract concept `or` with `:op1`, `:op2`... | structure | F | (2125-2137) | none | adopt |
| A-R94 | 2142 | Inclusive disjunction: `inclusive-disj` with `:opX`. | vocabulary | F | (2142) | none (example is Hua) | adopt |
| A-R95 | 2144 | Exclusive disjunction: `exclusive-disj` with `:opX`. | vocabulary | F | (2144, 2192-2207) | none | adopt |
| A-R96 | 2212 | Apprehensive: relation `:apprehensive` from the protected-against-event's counterpart, or coarse `or`. | vocabulary | F | `Grab a stick lest he attack you` (2218-2235) | ambiguous: "annotators may use higher-level or lower-level" (2212) | clarify |
| A-R97 | 2259 | Additive: abstract concept `additive` with `:opX`. | vocabulary | F | (2259) | incomplete: no example uses `additive` (examples use `and` for coordinated additive meanings) | clarify |
| A-R98 | 2261 | Simultaneous: `:temporal` relation at sentence level, `:overlap` at document level. | vocabulary | F | (2269-2285) | ambiguous: `:temporal (listen-01 ...)` lacks a variable (2278) | clarify |
| A-R99 | 2263 | Pure addition: relation `:pure-addition` between two events. | vocabulary | F | (2303) | none | adopt |
| A-R100 | 2265 | Substitution: relation `:substitute`; the child is the replaced event and the parent the replacement; the replaced is `:ARG2`, the replacement `:ARG1`. | vocabulary | F | (2329-2336) | contradicts: a relation cannot be ARG1/ARG2 (example 2329 has no ARG roles); direction stated inconsistently ("child is the event being replaced" vs "rejected alternative is :ARG2") | modify: define unambiguously |
| A-R101 | 2342 | Consecutive: abstract concept `consecutive` with `:opX`. | vocabulary | F | (2342) | incomplete: never exemplified | clarify |
| A-R102 | 2344 | Purpose: `:purpose` relation. | vocabulary | F | (2365) | none | adopt |
| A-R103 | 2346 | Means: `:manner` relation. | vocabulary | F | (2382) | none | adopt |
| A-R104 | 2348 | Causal: `cause-01` predicate or `:cause` relation. | vocabulary | F | (2402) | ambiguous: two options and no rule when to use which; `cause-01` roles undefined | modify: choose one default |
| A-R105 | 2350 | Conditional: `have-condition-91` predicate or `:condition` relation. | vocabulary | F | (2153, 2419) | ambiguous: same two-option issue; roles of `have-condition-91` not defined (example: ARG1 consequence, ARG2 condition, 2154-2161, unverified) | modify: choose one default |
| A-R106 | 2352-2354 | Anterior/Posterior: `:temporal` relation (with `before`/`after` and `:op1`) plus document-level relation. | vocabulary | F | (2439-2447, 2458-2466) | incomplete: the `before`/`after` concepts and `:op1` are not mentioned in prose, only in example; examples are unbalanced (C-14) | clarify |
| A-R107 | 2468 | Conjunctive (coarsest additive+consecutive): abstract concept `and` with `:opX`. | vocabulary | F | (2272-2285) | none | adopt |
| A-R108 | 2470 | Pure contrast: `contrast-91` with numbered roles. | vocabulary | F | (2481-2493) | incomplete: roles ARG1/ARG2 only shown in example | clarify |
| A-R109 | 2472 | Unexpected co-occurrence: `unexpected-co-occurrence-91` with `:ARG1`, `:ARG2`. | vocabulary | F | (2501-2511) | none | adopt |
| A-R110 | 2516 | Negative circumstantial: `:manner` relation with a negative polarity attribute. | vocabulary | F | (2534-2538) | none | adopt |
| A-R111 | 2518 | Concessive: `have-concession-91` predicate or `:concession` relation. | vocabulary | F | (2574) | ambiguous: two options; roles of `have-concession-91` undefined | modify: choose one default |
| A-R112 | 2520 | Concessive conditional: relation `concessive-condition` (written without colon in prose). | vocabulary | F | `:concessive-condition` (2592) | ambiguous: colon missing in 2520 | clarify |
| A-R113 | 2602-2604 | Subtraction: `:subtraction` relation whose child is the absent second event. | vocabulary | F | (2615) | contradicts: example child is a `person` (Joe Exotic), not an event | modify |
| A-R114 | 2623 | Adversative: `but-91` with `:ARG1`, `:ARG2`. | vocabulary | F | (2623) | none (never exemplified) | adopt |
| A-R115 | 2625-2629 | `And + unexpected`, `And + contrast`, `And + but` are abstract concepts taking `:opX`, used when a language does not distinguish them. | vocabulary | F | (2625-2629) | incomplete: concept names not given | clarify: names |
| A-R116 | 2115 | The discourse lattice is defined in an image (not in the text). | vocabulary | F | (2115) | incomplete: image not available in markdown; hierarchy must be reconstructed from prose | clarify: reconstruct (see Closed lists) |

## 2. Closed lists

### 2a. Attributes and values (lines 458-467, 810-811)
- Seven types (458-467): Aspect, Polarity, Mode, Quantity, Value, Degree, Reference.
- Aspect (461): `Activity`, `Habitual`, `State`, `Endeavor`, `Performance`. (Examples additionally use `Process`: 627, 1705, 2131.)
- Polarity (462): negative only; value `-` (examples 2079, 2206).
- Mode (463): `imperative`, `expressive`, `interrogative` (examples capitalised).
- Degree (466): `intensifier`, `downtoner`, `equal`.
- Reference (467): `:ref-person` `1st`, `2nd`, `3rd` (and `Obviative` 1349); `:ref-number` `Singular`, `Dual`, `Paucal`, `Plural`.
- Modal relations (469-473): `:modstr`, `:modpred`, `:quot`. Values seen in range: `FullAff` (441), `NeutAff` (497), `PrtAff` (2234), `FullNeg` (1475), `NeutNeg` (2205); `Aff` (1756, probably error).
- Inherited from AMR (814): `:polarity`, `:mode`, `:quant`, `:value`. New in UMR (845): `:aspect`, `:degree`, `:ref-person`, `:ref-number`.

### 2b. Non-verbal clause predicates (Table 4, 1068-1109; Table 8, 1800-1878)
| clause type | predicate | "if phrasal" | ARG1 | ARG2 | ARG3 | ARG4 | ARG5 |
|---|---|---|---|---|---|---|---|
| thetic/presentational possession | `have-91` | `:poss` | possessor | possessum | - | - | - |
| predicative possession | `belong-91` | `:poss` | possessum | possessor | - | - | - |
| thetic/presentational location | `exist-91` | `:place` | location | theme | - | - | - |
| predicative location | `have-place-91` | `:place` | theme | location | - | - | - |
| property predication | `have-mod-91` | `:mod` | theme | property | - | - | - |
| object predication | `have-role-91` | `have-role-91` | theme | reference point | object category, arg1 | object category, arg2 | - |
| object predication | `have-org-role-92` | `have-org-role-92` | theme | organization | title of role | job description | - |
| object predication | `have-rel-role-92` | `have-rel-role-92` | theme | relative | theme's role | relative's role | relationship basis |
| object equation / equational | `identity-91` | `identity-91` | theme | equated referent | - | - | - |

Prose count "seven abstract concept predicates" (1774) vs nine predicates here. Table 3 (1026-1034): 7 rows of clause types (possession thetic/predicational, location thetic/predicational, property, object predicational, object equational).

### 2c. Other abstract concepts named in range
`have-91` (689), `ordinal-entity` (436), `more-than` (437), `temporal-quantity` (438), `distance-quantity`, `monetary-quantity` (702-703), `date-entity` (704, 767), `rate-entity` (745), `name` (450), `scope` (2078), `correlate-91` (2006), `have-degree-91` (2018), `have-condition-91` (2153), `have-concession-91` (2518), `contrast-91` (2470), `unexpected-co-occurrence-91` (2472), `but-91` (2623), `or`, `and`, `additive`, `consecutive`, `inclusive-disj`, `exclusive-disj`, `cause-01` (2348), `umr-unknown` (1715), `before` (2439), `after` (2458), `person`, `thing` (generic entity types for pronouns/unspecified), `individual-person` (Chinese, 1985).

### 2d. Discourse lattice (2111-2629), reconstructed from prose (image at 2115 not readable)
| value | UMR realisation | lines |
|---|---|---|
| Disjunctive | `or` + `:opX` | 2121 |
| Inclusive disjunctive | `inclusive-disj` + `:opX` | 2142 |
| Exclusive disjunctive | `exclusive-disj` + `:opX` | 2144 |
| Apprehensive (under exclusive) | `:apprehensive` (or coarse `or`) | 2212 |
| Additive | `additive` + `:opX` | 2259 |
| Simultaneous (under additive) | `:temporal`; doc-level `:overlap` | 2261 |
| (pure) Addition (under additive) | `:pure-addition` | 2263 |
| Substitution (under additive; also between conjunctive and adversative) | `:substitute` | 2265 |
| Consecutive | `consecutive` + `:opX` | 2342 |
| Purpose (under consecutive) | `:purpose` | 2344 |
| Means (under consecutive) | `:manner` | 2346 |
| Causal (under consecutive) | `cause-01` or `:cause` | 2348 |
| Conditional (under consecutive) | `have-condition-91` or `:condition` | 2350 |
| Anterior (under consecutive) | `:temporal` (+ doc-level) | 2352 |
| Posterior (under consecutive) | `:temporal` (+ doc-level) | 2354 |
| Conjunctive (covers additive + consecutive) | `and` + `:opX` | 2468 |
| (pure) Contrast | `contrast-91` | 2470 |
| Unexpected co-occurrence | `unexpected-co-occurrence-91` (`:ARG1`, `:ARG2`) | 2472 |
| Negative circumstantial (under unexpected) | `:manner` + negative polarity | 2516 |
| Concessive (under unexpected) | `have-concession-91` or `:concession` | 2518 |
| Concessive conditional (under unexpected) | `concessive-condition` | 2520 |
| Subtraction (under contrast) | `:subtraction` | 2602-2604 |
| Adversative (contrast + unexpected) | `but-91` (`:ARG1`, `:ARG2`) | 2623 |
| And + unexpected | abstract concept (name not given) + `:opX` | 2625 |
| And + contrast | abstract concept (name not given) + `:opX` | 2627 |
| And + but | abstract concept (name not given) + `:opX` | 2629 |

### 2e. Named-entity types (Table 5, 1239-1275) EXACTLY (Class: Type / Subtype)
- animal; plant; language; nationality; person (no sub-types)
- social_group: family; ethnic-group; regional-group; religious-group; clan; organization (subtypes: international_organization, business, company, government_organization, political_organization, criminal_organization, armed_organization, academic_organization, association, sports_organization, religious_organization)
- geographic_entity: ocean, sea, lake, river, gulf, bay, strait, peninsula, mountain, volcano, valley, canyon, island, desert, forest
- celestial-body: moon, planet, star, constellation
- region: local-region, country-region, world-region
- geo-political-entity: city, city-district, county, state, province, territory, country
- facility: airport, station, port, tunnel, bridge, road, railway-line, canal, building, theater, museum, palace, hotel, worship-place, market, sports-facility, park, zoo, amusement-park
- vehicle: ship, aircraft, aircraft-type, spaceship, car-make
- cultural-artifact: work-of-art; picture; music; literature; dance; show; broadcast-program; publication (subtypes: book, newspaper, magazine, journal)
- cultural-activity
- event: incident, natural-disaster, earthquake, war, conference, game, festival, ceremony
- law: court-decision, treaty
- award; food-dish
- notational-system: writing-script, music-key, musical-note
- variable; computer-program
- biomedical-entity: molecular-physical-entity, small-molecule, protein, protein-family, protein-segment, amino-acid, macro-molecular-complex, enzyme, nucleic-acid, pathway, gene, dna-sequence, cell, cell-line, species, taxon, disease, medical-condition

### 2f. Event identification (Table 2, 896-900)
Events (bold): entities in predication (predicate nominals, complements); states in predication (predicate adjectives, complements); processes in reference (event nominals, complements, infinitives, gerunds), in modification (participles, relative clauses), in predication (unmarked verbs). Non-events: unmarked nouns, relative clauses/PPs on nouns (entity modification), deadjectival nouns, unmarked adjectives.

### 2g. Other
- Valency rule table (1535-1538): independently negatable -> separate events; else single event.
- Pronominal-affix / incorporation table (1408-1423).
- Sentence-level relations used in examples but not defined in range: `:temporal`, `:time`, `:place`, `:location`, `:goal`, `:extent`, `:manner`, `:cause`, `:condition`, `:concession`, `:purpose`, `:poss`, `:part`, `:mod`, `:unit`, `:topic`, `:medium`, `:source`, `:range`, `:ord`, `:frequency-of`, `:ARGn-of`.

## 3. Contradictions, ambiguities and gaps

- C-1 Aspect vocabulary. 461 and 810-811 list Activity, Habitual, State, Endeavor, Performance; examples use `:aspect Process` (627 "I heard about his travels", 1705, 1700-1709 region, 2131 "walk-01 ... :aspect Process"). Also `:Aspect` capitalised (2370, 2390, 2619), `:MODSTR` (2620).
- C-2 Mode case. 463 "`imperative`, `expressive`, and `interrogative`" vs `:mode Imperative` (2232), `Interrogative` (2200), `Expressive` (2055).
- C-3 Polarity vs modstr. 462 "Polarity is only annotated for negative polarity as indicated by a negation marker" and 830-831 "The `:polarity` value is used to indicate any overt morphosyntactic exponents of negation". But negated English events with overt "not" have no `:polarity`: 1475 ("did not make", FullNeg), 1497 ("not drink"), 2333 ("didn't go out"), 2408 ("couldn't find"), 2160. Others have both: 2206-2207 (NeutNeg + `:polarity -`), 2537-2538, 2558-2559, 2610 + 2620. Also 2079: `:polarity -` placed on `question` for a clause negation.
- C-4 Table 8 vs example `exist-91`. 1820-1822: `exist-91` ARG1 location, ARG2 theme. Example 2050-2053: `exist-91 :mod (x2/ 还) :ARG2 (人物 ...)`; locative absent, `:mod` used.
- C-5 "seven abstract predicates" (1774) vs nine in Table 4 (1068-1109) and Table 8 (1800-1878). The count 7 may refer to clause types (Table 3 has 7 rows).
- C-6 Table 4 "If phrasal" column (1065-1109): never explained in prose; for object predications it duplicates the predicate name.
- C-7 1729-1730 "In English ... one could simply identify the 'have' or 'be'-verb as a predicate" vs 1054-1056 and examples 1220, 2037 (abstract predicates). Also 2022 uses `have-03` ("you have a black heart") where `have-91` is expected by 1056 for possession.
- C-8 Causal and conditional have two realisations: 2348 "`cause-01` predicate or the `:cause` participant role"; 2350 "`have-condition-91` predicate or the `:condition`"; 2518 "`have-concession-91` ... or the shortcut `:concession`". No rule chooses. Example 1895 `cause-01 :ARG1 (and ...)` (cause-01 used for "so"), examples 2402/2419/2574 use relations, 2153 uses `have-condition-91`.
- C-9 Coordination vs subordination. 2117 "We therefore do not require annotators to annotate the same meaning differently when expressed through coordination as opposed to subordination". Examples show different graphs for the two paraphrases: 2271-2285 (`:temporal` vs `and`, with different aspect for `listen-01`: State in both), 2290-2316, 2322-2339 (`:substitute` vs `and`). Yet (5a)-(5f) give one graph for both paraphrases (2358, 2376, 2395, 2415, 2430, 2452).
- C-10 `:substitute` (2265): "takes the event being replaced as its child and the replacement event as its parent. The rejected alternative is annotated as `:ARG2`, while the replacement is annotated as `:ARG1`." A relation does not take ARG roles; example 2329-2336 has neither.
- C-11 `:subtraction` (2604) "takes the absent second event as its child" vs example 2615 child is `(p2/ person :name Joe Exotic)`.
- C-12 Variable uniqueness violated: 1937 `(p / person` and 1941 `(p / pretty)`; 2399 `(s/ state ...)` and 2405 `(s/ state ...)`; 2291/2297 `(h/ have-04` and `(h/ hand` (one graph in the "Or" column); 2154/2161: `a`, `r`, `h` check; 2326-2335 duplicate `(c/ ...)` in separate graphs fine. Text never states uniqueness.
- C-13 Duplicate attributes on one node: 2181-2183 (`:aspect Performance :modstr FullAff ... :aspect State`) on `have-condition-91` example; unbalanced parentheses in 2153-2183.
- C-14 Unbalanced or malformed PENMAN: 2439-2447 (`before` not closed, so `:aspect Performance :modstr FullAff` attach to `before`), 2458-2466 (same with `after`); 2398 `"Sarah` and 2400 `"California` unclosed strings; 2509 `'school)`; 2278 `:temporal (listen-01` without variable.
- C-15 `:wiki` appears in 431, 1221, 1224, 2399, 2405, 743 although the rest of the guideline never defines it in range; `Edmond_Pope` vs name "Edmund Pope" (431-432). Project decision: no `:wiki`.
- C-16 English roles. 455 says English uses PropBank numbered roles; yet 1454, 1460, 1462 (`:actor`, `:undergoer`) and 2503 (`:experiencer`) in English-labelled examples. English predicates without sense: `drink`, `make` (1452-1453), `defend` (2365), `get-5` (2377, not `-05`), `show` (2303), `spill`, `somersault`, `carry-01` ok.
- C-17 Multi-word concept formation: hyphen (1888, 1932, 1956) vs underscore (`go_out-17` 2324); `get-5` (2377). Criterion for forming MWEs at 449 "determined on a language-by-language basis" never given for English.
- C-18 Property/modifier encoding. `:mod` (2572, 1570), `:ARG1-of (h/ hot-05)` (1904), `:ARG1-of (m/ moral-02)` (1950), `:ARG1-of (l2 / left-19)` (1935), `:ARG1-of (b/ black-06)` (2025), `:ARG1-of (n/ normal-02)` (1924). No rule when each is used (adjective with PropBank frame vs `:mod`).
- C-19 Relative-clause copula (1125-1126, 1137-1138): "The man, who is tall" "states in modification ... are not identified as events", vs 1009 "anything that is predicated is identified as an event" and Table 2 listing relative clauses as modification of processes. Annotators need the target graph for "who is tall"/"who is a doctor" and it is not given in range.
- C-20 `:quant` values: 464 numerical; 2076 `:quant A`; 2040 `:quant (a/ approximately :op1 570)`; 740 `6,000,000`; 817-819 `:quant` as flag for less-trained annotators (language-independent but unclear).
- C-21 `:degree`: 466 attribute with 3 values vs 1936 `:degree (f / far)` and 1971 `:degree (x20/ ...)` used as relation to nodes.
- C-22 `ref-number`/`ref-person` coverage is not specified: nouns without (see A-R21); `it` -> `thing :ref-number Singular` without ref-person (1901, 2417) but `he` -> `person :ref-person 3rd` (2379). Unspecified: gender, generic `they` (2296 `person` bare), `someone` (2075 `person` bare), `people` (2611).
- C-23 `:modpred` direction (473 "relation between a modal complement-taking predicate and its complement") vs example 1604 `:modpred w` on the complement pointing to the matrix (unverified reading). `:modstr` omitted from complement `go-01` (1600-1604) but present on the complement in 493-497.
- C-24 Modals: 481 says modality concepts are document-level, 1575-1580 says modal and temporal auxiliaries are not events; but example 2291 uses `have-04` for "have your hand stamped" and drops "have to" (modal) into `:modstr PrtAff` without explanation; English `need` ("We need a consignment number", 1194) is an event? not decided.
- C-25 Scope: 2067-2068 trigger "out-of-order" vs 2099 trigger "diverges from lexical default". Example 2072-2080: scope node attached by `:Pred-of`; `:quant A`; negation on `question`. No graphs for (4a)-(4c) (2103-2107) or 2087.
- C-26 `:time` (1940) vs `:temporal` (435, 2439) vs `:location` (2332, 2337) vs `:place` (1662, 2405) vs `:Place-of` (763): same meaning, different relation names.
- C-27 Substitute/Consecutive/Additive abstract concepts (`additive`, `consecutive`) are defined in prose (2259, 2342) but all coordinated examples use `and`; relation between `additive`/`consecutive` and `and` is "subsumption" only.
- C-28 `concessive-condition` written without colon in 2520 but with colon in 2592; `:apprehensive` has a colon in 2212, 2225.
- C-29 Names for `And + unexpected`, `And + contrast`, `And + but` concepts are not given (2625-2629). Lattice image (2115) absent.
- C-30 Implicit events (1160-1209): node form not specified; whether implicit events get aspect/modstr unspecified.
- C-31 Light verbs: no list, no mapping to aspect (1687).
- C-32 `have-04` (2291), `get-05` (2311), `get-5` (2377), `trip-03` (1711): sense number format inconsistent (`-5` vs `-05`).
- C-33 Table 5: `canal` under facility vs commented table under geographic (1289 vs 1252); `company`/`business` duplicate; underscore/hyphen mix; `cultural-artifact` row layout broken (1258-1265); no `thing`/`place`/`organization` as standalone type (organization only under social_group).
- C-34 Numerals/dates: "UMR currently has seven attribute types" counted 458 but `:modstr` and others in a separate list; `:quant` ambiguous.
- C-35 Example 436-439 `ord ... :range (m/ more-than ...)`: `:ord` introduced without definition in range; "today for the first time in more than eight months" mixes `:temporal`, `:ord`.
- C-36 Gap: no rule in range on when a negated adjective with affix (`unhappy`, 834) is `:polarity -` or lexical antonym.
- C-37 Gap: no rule for quotation/speech events (`:quot`) in range; implicit `say` (1201) only.
- C-38 Gap: what counts as "overt negation marker" for non-verbal negation (`no`, `never`, `nothing`, `without` 2526: "without doing a somersault" -> `:polarity -` on somersault).
- C-39 `Part 3-1-3-6` heading says language-independent abstract predicates; sections 3-1-3-1 to 3-1-3-4 are non-English phenomena.

## 4. Worked examples
Copied verbatim by script from the source file (tabs preserved); the source line range is in each header. Examples marked FLAG contain an issue listed in section 3.

### E1. Sentence-level graph with name, ordinal, more-than; FLAG :wiki, aspect/modstr (lines 428-441)
```
Snt1: Edmund Pope tasted freedom today for the first time in more than eight months.

(t/ taste-01
  :ARG0 (p/ person :wiki "Edmond_Pope"
         :name (n/ name :op1 "Edmund" :op2 "Pope"))
  :ARG1 (f/ free-04
         :ARG1 p)
  :temporal (t2/ today)
  :ord (o/ ordinal-entity :value 1
        :range (m/ more-than
                :op1 (t3/ temporal-quantity :quant 8
                    :unit (m2/ month))))
  :aspect Performance
  :modstr FullAff)
```

### E2. Modal 'can' becomes modstr; modal moved to document level (lines 493-500)
```
(g/ go-01  
    :ARG0 (b/ boy
    	:ref-number Singular)
    :aspect State
    :modstr NeutAff)

(s0/sentence
  :modal (AUTH :NEUT s0g))
```

### E3. Mensural: substance is head, measure is :unit (lines 839-843)
```
Three bottles of water
(w/ water
	:quant 3
	:unit (b/ bottle))
```

### E4. have-role-91 for predicate nominal; FLAG :wiki (lines 1218-1227)
```
<span id="3-1-2 (1)">3-1-2 (1)</span> Edmond Pope is an American businessman.
(h/ have-role-91
      :ARG1 (p/ person :wiki "Edmond_Pope"
            :name (n/ name :op1 "Edmund" :op2 "Pope"))
      :ARG3 (b/ businessman
      	    :mod (n2/ nationality :wiki "United_States"
	          :name (n3/ name :op1 "America")))
      :aspect State
      :modstr FullAff)         
```

### E5. English causative, affirmative; FLAG :actor/:undergoer, no senses (lines 1450-1465)
```
<span id="3-1-3-2 (1a)">3-1-3-2 (1a)</span> Grandmother made the kid drink the water.
(d/ drink
    :cause (m/ make
    	:actor (p/ person
	    :ARG1-of (h/ have-rel-role-92
		 :ARG3 (g/ grandmother))
	    :ref-number Singular)
    	:aspect Performance
	:modstr FullAff)
    :actor (k2/ kid
    	:ref-number Singular)
    :undergoer (w/ water)
    :aspect Performance
    :modstr FullAff)
```

### E6. Causative, negation on causing event (FullNeg, no :polarity) (lines 1466-1481)
```
<span id="3-1-3-2 (1b)">3-1-3-2 (1b)</span> Grandmother did not make the kid drink the water.
(d/ drink
    :cause (m/ make
    	:actor (p/ person
	    :ARG1-of (h/ have-rel-role-92
		 :ARG3 (g/ grandmother))
	    :ref-number Singular)
    	:aspect Performance
	:modstr FullNeg)
    :actor (k2/ kid
    	:ref-number Singular)
    :undergoer (w/ water)
    :aspect Performance
    :modstr NeutAff)
```

### E7. Causative, negation on caused event (lines 1483-1498)
```
<span id="3-1-3-2 (1c)">3-1-3-2 (1c)</span> Grandmother made the kid not drink the water.
(d/ drink
    :cause (m/ make
    	:actor (p/ person
	    :ARG1-of (h/ have-rel-role-92
		 :ARG3 (g/ grandmother))
	    :ref-number Singular)
    	:aspect Performance
	:modstr FullAff)
    :actor (k2/ kid
    	:ref-number Singular)
    :undergoer (w/ water)
    :aspect Performance
    :modstr FullNeg)
```

### E8. want-01 is a separate event, :modpred (lines 1594-1607)
```
<span id="3-1-3-3 (2a)">3-1-3-3 (2a)</span> She wants to go to school.
(w/ want-01
    :ARG0 (p/ person
    	:ref-person 3rd
	:ref-number Singular)
    :ARG1 (g/ go-01
    	:ARG1 p
        :ARG4 (s/ school)
        :aspect Performance
	:modpred w)
    :aspect State
    :modstr FullAff)
```

### E9. want-01 under a possibility modal (lines 1608-1621)
```
<span id="3-1-3-3 (2b)">3-1-3-3 (2b)</span> She may want to go to school.
(w/ want-01
    :ARG0 (p/ person
    	:ref-person 3rd
	:ref-number Singular)
    :ARG1 (g/ go-01
    	:ARG1 p
        :ARG4 (s/ school)
        :aspect Performance
	:modpred w)
    :aspect State
    :modstr NeutAff)
```

### E10. Light verb dropped, interview-01 (lines 1689-1716)
```
<span id="3-1-3-5 (1)">3-1-3-5 (1)</span>  Where do you get this information from that Obama uses tax payer money to do interviews and bus trips?

(g / get-01
      :aspect Performance
      :ARG0 (p / person 
                :ref-number Singular
		:ref-person 2nd)
      :ARG1 (i / information
            :mod (t / this)
            :topic (u / use-01
	          :aspect Habitual
                  :ARG0 (p2 / person :name (n / name :op1 "Obama"))
                  :ARG1 (m / money
                        :source (p3 / person
                              :ARG0-of (p4 / pay-01
			            :aspect Process
                                    :ARG1 (t2 / tax-01))))
                  :ARG2 (a2 / and
                        :op1 (i2 / interview-01
			      :aspect Habitual
                              :ARG1 p2)
                        :op2 (t4 / trip-03
			      :aspect Habitual
                              :ARG0 p2
                              :medium (b / bus)))))
      :ARG2 (a / umr-unknown))
```

### E11. Phrasal-verb multi-word concept take-out-11 (lines 1893-1925)
```
<span id="3-1-3-7 (1a)">3-1-3-7 (1a)</span> So I normally steep it in hot water , then take it out and stir - fry it.
(c/ cause-01
      :ARG1 (a/ and
            :op1 (s/ steep-01
                  :ARG0 (p/ person
		        :ref-person 1st
			:ref-number Singular)
                  :ARG1 (t/ thing
		        :ref-number Singular)
                  :ARG2 (w/ water
                        :ARG1-of (h/ hot-05))
		  :aspect Habitual
		  :modstr FullAff)
            :op2 (a2/ and
                  :op1 (t2/ take-out-11
                        :ARG0 p
                        :ARG1 t
			:aspect Habitual
			:modstr FullAff)
                  :op2 (s2/ stir-01
                        :ARG0 p
                        :ARG1 t
			:aspect Habitual
			:modstr FullAff)
                  :op3 (f/ fry-01
                        :ARG0 p
                        :ARG1 t
			:aspect Habitual
			:modstr FullAff)
                  :temporal (t3/ then)))
      :ARG1-of (n/ normal-02))
```

### E12. Idiom multi-word concept; FLAG duplicate variable p, :time (lines 1930-1942)
```
<span id="3-1-3-7 (1b)">3-1-3-7 (1b)</span>  Pretty soon the far left loons will jump on his wagon.
(j / jump-on-bandwagon-09
      :aspect Performance
      :ARG0 (l / loon
            :ARG1-of (l2 / left-19
                  :degree (f / far)))
      :ARG1 (p / person
               :ref-person 3rd
	       :ref-number Singular)
      :time (s / soon
            :mod (p / pretty)))
```

### E13. Non-predicate multi-word concept as-well (lines 1946-1959)
```
<span id="3-1-3-7 (1c)">3-1-3-7 (1c)</span> The moral aspects of the movement intrigued him as well
(i/ intrigue-01
      :ARG0 (a/ aspect
            :ARG1-of (m/ moral-02)
            :poss (m2/ movement-07)
	    :ref-number Plural)
      :ARG1 (p/ person
            :ref-person 3rd
	    :ref-number Singular)
      :mod (a2/ as-well)
      :aspect State
      :modstr FullAff)
```

### E14. have-91 for possession; FLAG :quant node (lines 2035-2043)
```
<span id="3-1-4 (1)">3-1-4 (1)</span> The school has approximately 570 pupils.
(h/ have-91
      :ARG1 (s/ school)
      :ARG2 (p/ pupil
            :quant (a/ approximately :op1 570))
      :aspect State
      :modstr FullAff)
```

### E15. Scope node, out-of-order reading; FLAG :Pred-of, :quant A (lines 2072-2080)
```
Someone didn't answer all the questions
(a/ answer-01
   :ARG0 (p/ person)
   :ARG1 (q/ question
              :quant A
              :polarity -)
   :Pred-of (s/ scope
                :ARG0 p
                :ARG1 q))
```

### E16. Disjunction: or (lines 2125-2138)
```
I will go for a walk or play some soccer.
(o/ or
   :op1 (w/ walk-01
   	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:aspect Process
	:modstr FullAff)
   :op2 (p2/ play-01
   	:ARG0 p
	:ARG1 (s/ soccer)
	:aspect Process
	:modstr FullAff))
```

### E17. Apprehensive relation (lines 2218-2235)
```
Grab a stick lest he attack you!
(g/ grab-01
     :ARG0 (p/ person
          :ref-person 2nd
	  :ref-number Singular)
     :ARG1 (s/ stick
          :ref-number Singular)
     :apprehensive (a/ attack-01
          :ARG0 (p2/ person
	       :ref-person 3rd
	       :ref-number Singular)
	  :ARG1 p
	  :aspect Performance
	  :modstr FullAff)
     :mode Imperative
     :aspect Performance
     :modstr PrtAff)
```

### E18. Simultaneous: :temporal vs and (two graphs side by side); FLAG missing variable, contradicts 2117 (lines 2271-2286)
```
I read a book while I listened to music. / I read a book while listening to music. / I read a book and listened to music.
(r/ read-01				Or		(a/ and
   :ARG0 (p/ person						:op1 (r/ read-01
   	:ref-person 1st							:ARG0 (p/ person
	:ref-number Singular)							:ref-person 1st
   :ARG1 (b/ book								:ref-number Singular)
   	:ref-number Singular)						:ARG1 (b/ book
   :temporal (listen-01								:ref-number Singular)
   	:ARG0 p								:aspect Performance
	:ARG1 (m/ music)						:modstr FullAff)
	:aspect State						:op2 (l/ listen-01
	:modstr FullAff)						:ARG0 p
   :aspect Performance							:ARG1 (m/ music)
   :modstr FullAff)							:aspect State
   									:modstr FullAff))
```

### E19. Purpose relation (lines 2358-2372)
```
I grabbed a stick in order to defend myself. / I grabbed a stick and defended myself.
(g/ grab-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (s/ stick
		:ref-number Singular)
	:purpose (d/ defend
		:ARG0 p
		:ARG1 p
		:aspect Performance
		:modstr FullAff)
	:Aspect Performance
	:modstr FullAff)
```

### E20. Means relation (manner); FLAG get-5 (lines 2376-2391)
```
He got into the army by lying about his age. / He lied about his age and got into the army.
(g/ get-5
	:ARG1 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG2 (a/ army)
	:manner (l/ lie-01
		:ARG0 p
		:ARG1 (t/ thing
			:ARG2-of (a2/ age-01
				:ARG1 p))
		:aspect Performance
		:modstr FullAff)
	:Aspect Performance
	:modstr FullAff)
```

### E21. Conditional relation (lines 2415-2426)
```
If you touch it, it might explode. / Touch it, and it might explode.
(e/ explode-01
	:ARG1 (t/ thing
		:ref-number Singular)
	:condition (t2/ touch-01
		:ARG0 (p/ person)
		:ARG1 t
		:aspect Performance
		:modstr FullAff)
	:aspect Performance
	:modstr NeutAff)
```

### E22. Anterior :temporal before; FLAG unbalanced parentheses (lines 2430-2448)
```
I fed my dog before going to the office. / I fed my dog and went to the office.

(f/ feed-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG2 (d/ dog
		:poss p
		:ref-number Singular)
	:temporal (b/ before
		:op1 (g/ go-01
			:ARG1 p
			:ARG4 (o/ office
				:ref-number Singular)
			:aspect Performance
			:modstr FullAff)
	:aspect Performance
	:modstr FullAff)
```

### E23. Concessive relation (lines 2566-2581)
```
Even though he was broke, he bought a new guitar. / He was broke, but (still) bought a new guitar.
(b/ buy-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (g/ guitar
		:mod (n/ new)
		:ref-number Singular)
	:concession (h/ have-mod-91
		:ARG1 p
		:ARG2 (b2/ broke)
		:aspect State
		:modstr FullAff)
	:aspect Performance
	:modstr FullAff)
```

### E24. Concessive conditional (lines 2585-2600)
```
Even if you arrive only five minutes late, you will be fired.
(f/ fire-02
	:ARG1 (p/ person
		:ref-person 2nd
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff
	:concessive-condition (a/ arrive-01
		:ARG1 p
		:temporal (l/ late
			:extent (t/ temporal-quantity
				:quant 5
				:unit (m/ minute)))
		:aspect Performance
		:modstr FullAff))
```

### E25. Subtraction; FLAG child is a person, typos :refer-person, :MODSTR (lines 2608-2621)
```
People don't own tigers, except for Joe Exotic.
(o/ own-01
	:polarity -
	:ARG0 (p/ person
		:refer-person Plural)
	:ARG1 (t/ tiger
		:ref-number Plural)
	:subtraction (p2/ person
		:name (n/ name
			:op1 "Joe"
			:op2 "Exotic"))
	:Aspect State
	:MODSTR FullNeg)
```
