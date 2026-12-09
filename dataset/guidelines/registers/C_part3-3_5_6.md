# Rule register C: Part 3-3 (attributes), Part 5 (cheat sheet), Part 6 (integrated examples)

Source: umr_guidelines_0.9.md, lines 5238-6289 and 8027-8332. All line numbers refer to that file.
Legend: checkable F = graph only, T = needs sentence text, S = needs semantic judgement.
Global note: Part 6 (8101-8329) contains ONLY Arapaho (Crow Chief story) examples with English free translations; it has no English-language annotation. Its graphs are partly malformed (see section 3). All sentence-level aspect examples in 3-3 are English.

## 1. Rules

### 1a. Aspect (3-3-1)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| C-R1 | 5242-5244 | Give every event concept (as identified in Part 3-1-1) exactly one `:aspect` value. | attribute | F | "annotated for every event identified in Part 3-1-1" (5242) | incomplete: "event identification" lives in another part; which nodes count as events must be decidable from the graph (frame-id, predicate nominal, etc.) | adopt (define event = node with PropBank frame or abstract predicate `have-*-91`, `be-*-91`, etc.; verify against Part 3-1-1) |
| C-R2 | 5242-5249 | Select one value from the lattice; coarser values are allowed for languages/stages with less analysis. | scope | F | "languages at an earlier stage ... will tend to use more coarse-grained values" (5247) | ambiguous: no rule says which grain a given project must use; "optionally" is used for fine-grained distinctions (5803, 5964, 5636) | clarify: fix our grain (recommend: coarse set of 9 values: habitual, imperfective, process, atelic process, perfective, state, activity, endeavor, performance; fine values optional or forbidden) |
| C-R3 | 5262-5284 | Use only the 23 aspect values listed in the definition block (section 2). | vocabulary | F | "```habitual```: occurs/occurred usually or habitually" (5262) | contradicts: graphs capitalise the value and write multiword values with an unquoted space (5655 `:aspect Inherent State`) | modify: fix one spelling, e.g. lowercase with hyphen/underscore or a quoted string, so PENMAN parses a single token |
| C-R4 | 5293-5299 | Annotate an event expressed as a nominal inside a referring expression with `process`. | attribute | T | "`(m/ meet-01 :aspect Process)`" (5314-5315) | none | adopt |
| C-R5 | 5334-5336 | Treat underived nominals, nominalizations and gerunds used as referring expressions as event nominals, hence `process`. | attribute | T | "(b/ bark-01 :ARG0 d :aspect Process)" (5360-5362) | ambiguous: "referring expression" test is not operationalised (e.g. "his barking" yes; "stopped barking" no) | clarify: add a syntactic test (event word is head/modifier inside an NP / PP-object with a determiner or possessor) |
| C-R6 | 5367-5373 | Do NOT assign `process` to an `-ing` form that is not a referring expression; skip to the next decision step. | procedure | T | "The dog stopped **barking** for a few seconds." (5375-5376) | incomplete: no graph is given for (3); unclear what concept/aspect "stopped barking" gets, and whether `stop-01` is a node | clarify: add the full graph for this sentence |
| C-R7 | 5378-5384 | Do NOT apply the event-nominal rule to an event nominal in a predicate-nominal construction; treat it like other predicate nominals. | procedure | T | "It was **an earthquake**." (5384) | incomplete: no graph; 3-3-1-3 says all non-verbal clause predicates are `state`, so presumably `state` | clarify: give graph and value |
| C-R8 | 5390-5393 | Annotate an event presented as occurring usually or habitually with `habitual`. | attribute | S | "He bakes pies." -> `:aspect Habitual` (5400,5407) | ambiguous: only cue is tense; interaction with the state test is order-only (see section 3) | clarify |
| C-R9 | 5462-5464 | Treat English simple present as the signal for present habitual and `used to` for past habitual. | convention | T | "They used to vacation in Taos every winter." (5445) | ambiguous: simple present is also used for states ("My cat loves tuna", 5481, State) and for generic/ongoing readings | clarify: say that stative predicates in simple present are State, not Habitual; habitual only for non-stative verbs |
| C-R10 | 5464-5466 | Do not use `habitual` for ability modals (they are `state`). | attribute | T | "he can bake apple pie" (5465) | none | adopt |
| C-R11 | 5471-5474 | Mark every predicated state (copular/non-verbal clause predicates, stative verbs) with `state` (or a fine-grained state). | attribute | S | "(h/ have-mod-91 ... :aspect State" (5495-5499) | none | adopt |
| C-R12 | 5474 | Give `state` to all non-verbal clause predicates defined in Part 3-1-1-3 (have-mod-91, have-place-91, have-role-91, etc.). | attribute | F | "(h/ have-role-91 ... :aspect State" (5515-5520) | none | adopt (checkable: node name in abstract-predicate list implies State) |
| C-R13 | 5536-5538 | Annotate modal verbs (want, need, dread...) with `state`. | attribute | F | "(w/ want-01 ... :aspect State" (5545-5556) | ambiguous: "modal verbs" here includes want/need/dread (complement-taking), no closed list | clarify: list the predicates that count |
| C-R14 | 5536-5538, 5615-5622 | Annotate an event under the scope of an ability modal as `state`, with no `:modpred`. | attribute | T | "She is able to sing that aria." -> `:aspect State :modstr NeutAff` (5591,5599-5600) | ambiguous: lines 5617-5619 admit (3a) "may look more like event quantification" yet mandate state | adopt |
| C-R15 | 5624-5634 | Annotate "inactive actions" (posture, perception, sensation, mental-activity, operation verbs) as `state` in all constructions. | attribute | S | "*see/look at, watch, hear/listen to, feel*", "*work*" (5625-5629) | contradicts: `He is playing the violin` -> Activity (5763-5769) while "work/is working" -> State; the verb class list is open ("most frequent"); progressive is overtly allowed (5624) | clarify: closed list of lemmas |
| C-R16 | 5631-5634 | If unclear whether an event is `state` or `atelic process`, use `imperfective`. | attribute | S | "then the `imperfective` annotation value is used" (5633-5634) | none; no example | adopt |
| C-R17 | 5636-5639 | Optionally subtype `state` into inherent / reversible / irreversible / point state. | attribute | S | see C-R18-21 | ambiguous: "optionally" | clarify: decide in or out |
| C-R18 | 5691-5694 | Use `inherent state` for properties not acquired at any point and not changeable. | attribute | S | "My cat is black and white." (5645) -> Inherent State | ambiguous: shown with `have-mod-91`; cats' fur colour is arguably acquired | clarify |
| C-R19 | 5695-5699 | Use `reversible state` for acquired properties likely to revert. | attribute | S | "My cat is hungry." (5660) -> Reversible State | none | adopt |
| C-R20 | 5700-5703 | Use `irreversible state` for acquired, permanent properties. | attribute | S | "The wine glass is shattered." (5672) -> Irreversible State | none | adopt |
| C-R21 | 5703-5707 | Use `point state` for states that come into and out of existence at a single point in time. | attribute | S | "It is 2:30pm." (5682) -> Point State | ambiguous: "what is considered a point is open to construal" (5706) | clarify |
| C-R22 | 5709-5710 | An event not labelled as a state moves to the next decision step. | procedure | S | - | none | adopt |
| C-R23 | 5716-5718 | Annotate a process with no evidence that it has ended as `activity`. | attribute | S | "He is still writing his paper." (5724) | contradicts: definition `activity` = "process that does not end" (5272) vs rule "no evidence of end" and ambiguous cases (5751-5754) | modify: define as "not presented as ended" |
| C-R24 | 5751-5754 | Use `activity` both when the process is clearly ongoing at document creation time and when it is ambiguous whether it continues. | attribute | S | "He was writing his paper yesterday." -> Activity (5739-5747) | contradicts: 5800 "If an annotator is unsure about whether the text indicates that an event has ended or not, the `atelic process` label can be used"; also 5843 "Events that have ended prior to document creation time ... move on" | modify: pick one fallback for the ambiguous case |
| C-R25 | 5756-5759 | Annotate present-tense events (not already state/habitual) as `activity`. | attribute | T | "He is playing the violin." (5763) | ambiguous: "present tense" vs progressive; the example is present progressive; simple present of non-stative verbs is Habitual by C-R9; present perfect not covered | clarify |
| C-R26 | 5773-5774 | Inceptive and continuative marking (started, kept on) does not make the event ended; annotate as `activity`. | attribute | T | "He kept on playing the violin." (5791) | none | adopt |
| C-R27 | 5800-5801 | If unsure whether an event has ended, `atelic process` may be used. | attribute | S | "the `atelic process` label can be used" (5800) | contradicts: C-R24 | modify (see section 3, G5) |
| C-R28 | 5803-5809 | Optionally subtype `activity` as `directed activity` (gradual change along a qualitative scale) or `undirected activity` (no scale). | attribute | S | "The soup was cooling on the counter." (5814) / "The cat was meowing outside the door." (5824) | ambiguous: scale test is semantic; "optional" | clarify |
| C-R29 | 5843-5844 | Events ended before document creation time and not yet labelled go to the next step (endeavor/performance). | procedure | S | - | contradicts C-R24 (past progressive example labelled Activity) | modify |
| C-R30 | 5850-5856 | Treat endeavor and performance as the two perfective values; both entail the event ended; they differ by whether a distinct result state is reached. | attribute | S | - | none | adopt |
| C-R31 | 5860-5862 | Use `performance` as the default at this step; use `endeavor` only with explicit marking. | procedure | S | "The `performance` value can be seen as the 'default'" (5860) | none | adopt |
| C-R32 | 5864-5865 | If it is not clear whether an event is endeavor or performance, use `perfective`. | attribute | S | - | none | adopt |
| C-R33 | 5867-5870 | Recognise only three markers for `endeavor`: terminative aspect marking, durative adverbials, non-result paths. | procedure | T | "Mary stopped mowing the lawn." (5876) | none | adopt |
| C-R34 | 5940-5943 | Terminative marking (English `stop`) is the strongest endeavor evidence: annotate `endeavor`. | attribute | T | `:aspect Endeavor` for "stopped mowing" (5876-5882) | incomplete: the graph (5877-5882) has no node for `stop`; rule that terminative verbs are absorbed into the aspect value is not stated | clarify: state that `stop` is not a node |
| C-R35 | 5943-5947 | A durative adverbial ("for thirty minutes") is second-strongest evidence: annotate `endeavor` and attach it as `:duration (temporal-quantity :unit :quant)`. | attribute | T | "(m/ mow-01 ... :duration (t/ temporal-quantity :unit (m2/ minute) :quant 30) :aspect Endeavor" (5887-5894) | none | adopt |
| C-R36 | 5947-5949 | Durative adverbials cannot co-occur with completive marking in English (the combination is ungrammatical). | convention | T | "\*Mary <u>finished</u> **mowing** the lawn <u>for thirty minutes</u>." (5897) | none | adopt (could be a lint) |
| C-R37 | 5949-5953 | A non-result path ("along the river") is the weakest endeavor evidence: absent other indicators annotate `endeavor`. | attribute | T | "They walked along the river." (5902) | none | adopt |
| C-R38 | 5953-5957 | A completive marker ("finished") or a container adverbial ("in 3 hours") overrides a non-result path: annotate `performance`. | attribute | T | "They finished walking along the river." (5914) / "...in 3 hours." (5926) | incomplete: "container adverbial" is represented by the same `:duration` relation as "for 3 hours" (5891 vs 5933), so graph alone cannot distinguish; the `finish` node is again missing (5915-5922) | clarify |
| C-R39 | 5959-5961 | With no indicator, a perfective event is `performance`. | procedure | S | - | none | adopt |
| C-R40 | 5965-5968 | Optionally subtype endeavor as `undirected endeavor`, `directed endeavor`, `semelfactive`. | attribute | S | see C-R41 | ambiguous: optional | clarify |
| C-R41 | 5970-5976 | Use directed/undirected endeavor like activity but ended; use `semelfactive` for punctual single-occurrence events. | attribute | S | "The cat meowed (once)." (6020) | ambiguous: "once" only in parentheses; "The cat meowed for two hours" gives Undirected Endeavor (5982) | clarify |
| C-R42 | 6028-6033 | Optionally subtype `performance` as `directed achievement` (punctual) or `incremental accomplishment`/`nonincremental accomplishment` (durative). | attribute | S | - | ambiguous: optional; note the bare `directed achievement` is itself a value (5282) but only its two reversible/irreversible children appear in examples | clarify |
| C-R43 | 6042-6049 | Subtype `directed achievement` as `reversible directed achievement` (change can be undone) or `irreversible directed achievement`. | attribute | S | "The door opened." (6071) -> Reversible Directed Achievement; "The window shattered." (6080) -> Irreversible Directed Achievement | ambiguous: reversibility is world knowledge (a window can be repaired); compare `shatter` is Irreversible State at 5677 | clarify |
| C-R44 | 6054-6065 | Use `incremental accomplishment` when change proceeds stepwise toward the result; `nonincremental accomplishment` when it does not. | attribute | S | "I ate an apple pancake." (6089) / "Harry repaired the computer." (6102) | ambiguous: semantic | clarify |
| C-R45 | 5286-5287, 5291-6110 | Decide aspect in this fixed order: (1) event nominal -> process; (2) habitual; (3) state; (4) activity; (5) endeavor vs performance. | procedure | S | - | incomplete: the order is implicit; order is stated only as "next step" | adopt (write as explicit decision list) |

### 1b. Mode, polarity, quant, ref, degree (3-3-2 .. 3-3-6)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| C-R46 | 6115 | Use `:mode` as an attribute on the clause head with one of `expressive`, `imperative`, `interrogative`. | attribute | F | `:mode imperative` (6152) | contradicts: Part 6 writes `:mode Imperative` (8136) | modify: fix lowercase |
| C-R47 | 6117 | Use `expressive` for exclamation words (hmm, wow, yup) that express emotion without clearly referring to events/objects/properties. | attribute | T | "Yup , a couple of hundred dollars is going to save the day !" (6127) | contradicts: the example is a full predicate `save-02` marked expressive, and the interjection "Yup" has no node; definition says words that "don't clearly refer to events" | modify: restrict or fix the example |
| C-R48 | 6117 | Do not use `expressive` for mere emphasis or exclamation marks. | convention | T | "This value is not used for mere emphasis, or for exclamation marks." (6117) | none | adopt |
| C-R49 | 6119 | Use `imperative` for commands. | attribute | T | "Chalk another good one up to the wife ." (6141) | ambiguous: example is hardly a command (hortatory); ARG0 is `person :ref-person 2nd` | clarify |
| C-R50 | 6121 | Use `interrogative` for both polar and content questions. | attribute | T | "Did you see that?" (6157) | none | adopt |
| C-R51 | 8086 | For interrogative, imperative or expressive clauses put `:mode` on the main verb. | procedure | F | - | none | adopt |
| C-R52 | 8087, 6166 | Give verbs of polar questions a `:polarity` attribute. | attribute | F | "`:polarity umr-unknown`" (6166) | incomplete: value `umr-unknown` is not defined in 3-3-3 (which shows only `-`); content questions not mentioned | clarify: define `polarity` value set; say whether content questions get it |
| C-R53 | 6172 | Use `:polarity` only to flag morphosyntactic indicators of negation in the clause; do not use it to encode semantic propositional negation (that belongs to document-level modal dependency, i.e. FullNeg). | convention | T | "These do not necessarily signal semantic negation." (6172) | ambiguous: relation to `:modstr FullNeg` in sentence graphs (8177, 8215, 6251) is unexplained; examples with FullNeg (8177) have no `:polarity -` although their clause is negated | clarify |
| C-R54 | 6178-6183 | Mark morphosyntactically negated constituent (including derivational negation like un-) with `:polarity -`. | attribute | T | "(h/ healthy :polarity -)" (6182-6183) | ambiguous: unhealthy -> `:mod (h/ healthy :polarity -)`, so negation applied to an adjective inside `:mod`; `thing :ARG1-of eat-01` for "food" is unexplained | clarify |
| C-R55 | 6188-6203 | Express quantity with `:quant` and a numeric constant. | attribute | F | "`:quant 5000000`" (6196) | incomplete: section has no text and one example; value forms (digits only? "5 million"? words, ranges) unspecified; `Part 3-1-5`/`3-2-2` referenced (8076) | clarify: define quant value type (number constant) |
| C-R56 | 6203 | (Example only) Attribute names are written in lowercase. | convention | F | ":Aspect Performance" (6203) | contradicts: capital `:Aspect` in the only quant example; `modstr` also absent from that graph | modify: lowercase only |
| C-R57 | 6208-6210 | Annotate person with `:ref-person` and number with `:ref-number`; they may apply to any entity concept. | attribute | F | "(b/ bird :mod (r/ rare) :ref-number Plural)" (6219-6221) | ambiguous: "any entity concept" vs cheat sheet "person nodes ... but not those corresponding to named entities" (8080) | clarify: scope of nodes |
| C-R58 | 6209-6210 | Give a node with overt plural or dual marking the matching `:ref-number` value. | attribute | T | "Bill saw rare birds today." (6216) | ambiguous: text says only "marked for plural or dual", yet English singular is annotated `Singular` on common nouns in most examples (5357, 5487, 5598) and omitted in others (5405 pie is Plural; 5417 bike none; 5563 cat none; 5984 cat none; 6106 computer Singular but 6105 Harry none) | modify: fix a rule: always Singular/Plural on common-noun entity nodes, or Plural only |
| C-R59 | 6237-6238 | For implicit/verb-indexed arguments, create a typed concept (`person`, `thing`) and attach `:ref-person`/`:ref-number`. | structure | S | "(e/ entoma-00 'eat' :actor (p/ person :ref-person 3rd :ref-number Plural) :undergoer (t/ thing)" (6245-6249) | ambiguous: guideline gives `thing` without ref attributes (6249) while `person` gets them; gives no rule for `thing` | clarify |
| C-R60 | 6254 | Take `:ref-person` values from the person lattice: 1st, 2nd, 3rd default; also `exclusive`, `inclusive`. | vocabulary | F | "`1st`, `2nd`, and `3rd`" (6254) | contradicts: attribute is named `:refer-person` here (6254) and `:refer-number` (6258) vs `:ref-person` / `:ref-number` everywhere else; full person lattice only in an image (6256) | modify: fix `ref-` |
| C-R61 | 6258-6260 | Take `:ref-number` values from the number lattice: `singular`, `non-singular` at default level; finer: `dual`, `trial`, `paucal`, `greater plural`. | vocabulary | F | "`singular` vs. `non-singular`" (6258) | contradicts: all graphs use `Singular`, `Plural`, `Dual` (capitalised); `Plural` is not in the text's value list; `plural` position in lattice only in image | modify: define closed list and case |
| C-R62 | 8079 | Give participants with overt number marking a `:ref-number` value. | procedure | T | - | see C-R58 | clarify |
| C-R63 | 8080 | Give `person` nodes from pronouns, verbal indexation or implicit participants (not named entities) a `:ref-person`. | procedure | F | "(p/ person :ref-person 3rd :ref-number Singular)" (5308-5310) | ambiguous: named persons ("Mary", 5878-5879) carry no ref-person/number (consistent); but `p2/ person` from nominalization (8124-8129) carries `:ref-number` only | clarify |
| C-R64 | 6265 | Use `:degree` as an attribute with values `intensifier`, `downtoner`, `equal`. | attribute | F | "`:degree Intensifier`" (6275) | contradicts: graph capitalises; the English example is `:degree (v/ very)` (6282), a concept node, not an attribute value | modify |
| C-R65 | 6265-6266 | For English, the lexicon entry of "very"/"somewhat" should map to the degree value, so English gets the attribute form. | convention | T | "Lexicon: Very - Intensifier" (6285) | contradicts: the displayed English graph keeps `(v/ very)` as a node (6282); cheat sheet (8088) says to give the concept a `:degree` attribute | modify: say that `very` is NOT a node, becomes `:degree intensifier` |
| C-R66 | 8088 | Give concepts modified by a downtoner or intensifier a `:degree` attribute. | procedure | T | - | incomplete: no rule for `equal`; no English mapping list (very -> intensifier, somewhat -> downtoner, as ... as -> equal?) | clarify |

### 1c. Part 5 cheat sheet (sentence-level)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| C-R67 | 8030-8031 | If the sentence has one main event, make it the top node. | structure | S | - | ambiguous: "one main event" decided by Parts 3-1-1/3-1-3 | clarify |
| C-R68 | 8032-8034 | Pick the event word's citation form (lemma) from the lexicon; if absent, create a lexical entry. | convention | T | - | scope: GUI instructions ("Lexicalized Concept" button) are tool-specific | drop (keep: concept = lemma with sense id) |
| C-R69 | 8035 | If the main event is a non-verbal clause, make the non-verbal clause predicate the top node. | structure | F | "(h/ have-mod-91 ..." (5495) | none | adopt |
| C-R70 | 8037 | If one event is an argument of another, choose the main (governing) event as top. | structure | S | "He wants to travel" -> `want-01` top (5545) | none | adopt |
| C-R71 | 8038 | If one event is a circumstantial/adverbial participant of another, choose the main event as top. | structure | S | "After the game, she went home." -> `go-01` top (5322-5323) | none | adopt |
| C-R72 | 8039 | If two events are coordinated and a lowest-lattice discourse relation (Part 3-1-6) can be identified, choose the main event as top. | structure | S | - | incomplete: relies on Part 3-1-6 lattice; not in this range | clarify (cross-ref) |
| C-R73 | 8040 | If coordinated and no lowest-level relation can be identified, make the coordinator concept (`and`, `contrast-91`...) the top node. | structure | S | - | none in range | adopt |
| C-R74 | 8043 | Annotate the participants of the top node, whether entities or events. | procedure | S | - | none | adopt |
| C-R75 | 8045 | If the top node is an abstract predicate, use numbered ARGs or :opX roles. | structure | F | `have-role-91 :ARG1 ... :ARG3` (5516-5519) | none | adopt |
| C-R76 | 8046 | If the top node is a sense-disambiguated lexical concept with a frame file, use its numbered ARGs. | structure | F | "(l/ love-01 :ARG0 :ARG1" (5482-5488) | none | adopt |
| C-R77 | 8047 | If the top node is a lexical event concept without a frame file, use general participant roles. | structure | F | "(d/ dread :ARG0 ..." (5574-5575) | contradicts: `dread` has no `-01` suffix (5574) yet takes ARG0/ARG1; cheat sheet says no-frame concepts take general roles | modify: add the sense or specify |
| C-R78 | 8048 | Use general participant roles for circumstantial participants (temporal, spatial, condition...). | structure | F | ":temporal (y/ yesterday)", ":place (m/ meet-01" (5314-5316) | none | adopt |
| C-R79 | 8050-8052 | Participant overtly expressed as a nominal: add the nominal word as concept. | structure | T | - | none | adopt |
| C-R80 | 8053-8056 | Participant overtly expressed as a verb (complement clause, adverbial): add the verbal lemma. | structure | T | - | none | adopt |
| C-R81 | 8057 | Pronominal, impersonal, proper-noun and non-overt participants get a named-entity-type concept label (`person`, `thing`, `river`...). | structure | T | "(p/ person :ref-person 3rd ...)" (5308) | ambiguous: "impersonal" undefined; non-overt `thing` | clarify |
| C-R82 | 8058-8062 | Overt named entity: choose its type, add the name tokens; non-overt: choose or type an abstract concept. | structure | T | `(p/ person :name (n/ name :op1 "Mary"))` (5878-5879) | none | adopt |
| C-R83 | 8063 | A participant already in the graph is re-used (reentrancy) via its variable. | structure | F | "`:ARG0 p`" (5313, 5409) | none | adopt |
| C-R84 | 8064-8066 | A participant nominalization may be (a) the word itself or (b) a typed concept with an inverse argument role to the event. | structure | S | `(t/ thing :ARG1-of (e/ eat-01))` (6180-6181) | ambiguous: "either of the following" gives two valid annotations for the same input | modify: pick one (the second) to keep one input -> one output |
| C-R85 | 8067 | Repeat the participant steps for every event node added. | procedure | F | - | none | adopt |
| C-R86 | 8069-8071 | A property-concept modifier is attached either via `:ARG1-of (have-mod-91 ...)` or via `:mod`. | structure | S | "`:mod (r/ rare)`" (6220) | ambiguous: two options without criterion | modify: pick one rule |
| C-R87 | 8072 | An event-concept modifier (relative clause) is attached with an inverse numbered or general role, and its argument structure completed. | structure | F | "`:ARG1-of (r/ research-01 :ARG0 p2)`" (5312-5313) | none | adopt |
| C-R88 | 8074 | A typifying object modifier uses `:mod` or a sub-relation. | structure | S | "`:mod (a/ apple)`" (6095) | none | adopt |
| C-R89 | 8075 | An anchoring object modifier uses `:poss`, `:part` or `:ARG0-of (have-rel-role-92)`. | structure | S | "`:poss p`" (5418, 5730) | ambiguous: typifying vs anchoring distinction is semantic | clarify |
| C-R90 | 8076 | A quantified participant takes `:quant` (or Part 3-1-5 scope rules). | structure | F | "`:quant 5000000`" (6196) | incomplete: see C-R55 | clarify |
| C-R91 | 8077 | Put `:name` and `:wiki` on named-entity concept nodes. | structure | F | "`:wiki "Taos_New_Mexico"`" (5434) | contradicts: project decision "no :wiki"; also inconsistent values: `:wiki "Taos_New_Mexico"` vs `:wiki "Albuquerque"` (5553) vs `:wiki "StubHub"` (6199) | modify: drop `:wiki` (project decision) |
| C-R92 | 8081 | Give every event concept an `:aspect` value. | attribute | F | - | restates C-R1 | adopt |
| C-R93 | 8083 | Give events under the scope of a modal event (e.g. wanting) `:modpred` with the modal predicate as target. | attribute | F | "`:modpred w`" (5555), "`:modpred n`" (5567) | incomplete: modal part is Part 4-3, out of our range; direction wording "relation with the ... predicate as the parent" is inverted vs graph (the target variable is the modal predicate, which is the parent in tree terms) | clarify |
| C-R94 | 8084 | Give events under a reporting event a `:quot` relation with the reporting verb as parent plus `:modstr`. | attribute | F | "`:quot e`" (8178) | contradicts: the only graph example puts `:quot e` inside the node `n/ neh'-01` pointing to variable `e` (the root `event`), not to a reporting verb, and the graph is malformed (8160-8162); "strenght" typo (8084) | clarify |
| C-R95 | 8085 | Give all other events a `:modstr` with the relevant strength. | attribute | F | `:modstr FullAff` (5318) | ambiguous: strength values are in Part 4-3 (not in range); values seen: `FullAff`, `NeutAff`, `PrtAff`, `FullNeg` | clarify |
| C-R96 | 8086 | For interrogative/imperative/expressive clauses give the main verb `:mode`. | attribute | F | `:mode interrogative` (6165) | see C-R51 | adopt |
| C-R97 | 8087 | Give morphosyntactically negated constituents `:polarity` with the relevant value. | attribute | T | "(h/ healthy :polarity -)" (6182) | incomplete: only `-` ever shown for negation | clarify |
| C-R98 | 8090-8097 | Document-level steps (coreference, modal dependency, temporal dependency) follow; they are not sentence-level. | scope | S | - | none | adopt as scope: out of sentence-level scope |
| C-R99 | 8096 | Replace `:Unsp` modal links produced by `:modpred` with a specific strength where possible. | procedure | S | "(s7p :Unsp s7e)" (8326) | none | adopt as scope: document-level |
| C-R100 | 8031-8097 | Cheat sheet order of work: top node -> participants -> modifiers -> attributes. | procedure | S | - | none | adopt |

### 1d. Part 6 structure conventions (observed, not stated)

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| C-R101 | 8120-8138 | A sentence-level graph is a single rooted PENMAN tree with attributes after the relations. | structure | F | "(h/ hee3-01 ... :aspect Performance :modstr FullAff)" (8120-8138) | none | adopt |
| C-R102 | 8139-8146 | The document-level block follows the sentence graph as `(sN/ sentence :temporal ... :modal ... :coref ...)`, with sentence-index prefixes on variables (s1h = variable h of sentence 1). | structure | F | "(s1p :PrtAff s1n2)" (8146) | incomplete: prefix naming rule is never stated | adopt as scope: document level |
| C-R103 | 8140-8146 | Document-level graph uses special anchors `PAST_REF`, `AUTH`. | vocabulary | F | "(PAST_REF :contained s1h)" (8140), "(AUTH :FullAff s1h)" (8143) | incomplete | scope: out |
| C-R104 | 8133 | Non-English relations (`:actor`, `:undergoer`, `:other-role`) appear in Part 6; they are language-specific stage-0 roles. | vocabulary | F | ":other-role (w/ wohei)" (8133) | incomplete: `:other-role` never defined in range | scope: not for English |
| C-R105 | 8160 | A root concept `event` can be used when no top predicate is determined. | structure | F | "(e/ event" (8160, 8200, 8318) | ambiguous: conflicts with cheat sheet that says choose a top node from the actual events | clarify |

## 2. Closed lists

### Aspect values (definition block, lines 5262-5284; exactly as spelled, lowercase, spaces inside)
habitual (5262), imperfective (5263), process (5264), atelic process (5265), perfective (5266), state (5267), reversible state (5268), irreversible state (5269), inherent state (5270), point state (5271), activity (5272), undirected activity (5273), directed activity (5274), endeavor (5275), semelfactive (5276), undirected endeavor (5277), directed endeavor (5278), performance (5279), incremental accomplishment (5280), nonincremental accomplishment (5281), directed achievement (5282), reversible directed achievement (5283), irreversible directed achievement (5284). That is 23 values.

Coarse set (derived by the text's own "optionally ... finer" statements; hierarchy is in an image at 5258, so unverified): habitual, imperfective, process, atelic process, perfective, state, activity, endeavor, performance. Fine-grained optional: state -> {inherent, reversible, irreversible, point} (5636-5639); activity -> {directed, undirected} (5803-5809); endeavor -> {undirected endeavor, directed endeavor, semelfactive} (5965-5968); performance -> {directed achievement (-> reversible / irreversible), incremental accomplishment, nonincremental accomplishment} (6028-6049). Not stated in the text which node sits above `activity`/`endeavor` (presumably `atelic process`/`perfective`); unverified.

Spelling variants of aspect values inside the graphs:
- Capitalised: `Process` (5315), `Performance` (5317), `Habitual` (5407), `State` (5489), `Activity` (5733), `Endeavor` (5881), `Semelfactive` (6024).
- Multiword capitalised and unquoted: `Inherent State` (5655), `Reversible State` (5667), `Irreversible State` (5677), `Point State` (5687), `Directed Activity` (5818), `Undirected Activity` (5830), `Undirected Endeavor` (5995), `Directed Endeavor` (6014), `Reversible Directed Achievement` (6075), `Irreversible Directed Achievement` (6084), `Incremental Accomplishment` (6097), `Nonincremental Accomplishment` (6108).
- Attribute name: `:aspect` everywhere except `:Aspect` (6203).
- Values `atelic process`, `imperfective`, `perfective`, `directed achievement` (bare) and the capitalised `Atelic Process` never occur in any graph example.

### Mode (3-3-2, 6115-6121): `expressive`, `imperative`, `interrogative` (lowercase; graphs: `expressive` 6137, `imperative` 6152, `interrogative` 6165; Part 6: `Imperative` 8136).

### Polarity (3-3-3, 6172-6183): attribute `:polarity`; only value shown in 3-3-3 is `-` (6183). Another value in 3-3-2: `umr-unknown` (6166). No other values defined (no `+`).

### Quant (3-3-4): attribute `:quant`; value shown: integer constant `5000000` (6196); also `:quant 100`, `30`, `3`, `1`, `2`, `7` in other graphs (6131, 5893, 5935, 5987, 5005, 8296). `:quant 1` appears on `another` (6148).

### Ref (3-3-5, 6209-6260)
- Attributes: `:ref-person`, `:ref-number` (6209); text also writes `:refer-person` (6254) and `:refer-number` (6258).
- Person values: `1st`, `2nd`, `3rd` (default level, 6254); `exclusive`, `inclusive` (first person non-singular, 6254). Coarser levels (merging 1st/2nd or 2nd/3rd) are only in the lattice image (6256). In graphs: `1st` (5485), `2nd` (5529), `3rd` (5309).
- Number values: `singular`, `non-singular` (default level, 6258); `dual`, `trial`, `paucal`, `greater plural` (6258). In graphs: `Singular` (5310), `Plural` (5306), `Dual` (6234). `Plural` is not named in the text's list; its lattice position is in an image (6260): unverified.

### Degree (3-3-6, 6265): `intensifier`, `downtoner`, `equal`; graph writes `Intensifier` (6275); lexicon note `Very - Intensifier` (6285).

### Modal attributes appearing in graphs (defined elsewhere, Part 4-3): `:modstr` values `FullAff`, `NeutAff`, `PrtAff`, `FullNeg`; `:modpred`; `:quot`. Document-level modal strengths in Part 6: `FullAff`, `FullNeg`, `PrtAff`, `NeutAff`, `Unsp`.

### Relations seen in these ranges: `:ARG0 :ARG1 :ARG2 :ARG3 :ARG4 :ARG` (5432 `:ARG`, unnumbered) `:ARG0-of :ARG1-of :mod :poss :ord :value :quant :unit :duration :temporal :place :goal :location :manner :frequency :purpose :condition :name :wiki :op1 :op2 :time :degree :aspect :modstr :modpred :quot :mode :polarity :ref-person :ref-number`.
Abstract predicates seen: `have-mod-91`, `have-place-91`, `have-role-91`, `be-temporally-at-91`, `rate-entity-91`, `temporal-quantity`, `monetary-quantity`, `speed-quantity`, `ordinal-entity`, `date-entity`.

## 3. Contradictions, ambiguities and gaps

G1. Aspect value spelling. Definition list lowercase, e.g. "```inherent state```" (5270), but graphs "`:aspect Inherent State`" (5655), unquoted space. In PENMAN `Inherent State` would parse as a value plus junk. Also `State`/`state`.
G2. Attribute-name case: `:aspect` vs `:Aspect` (6203); `:ref-person` vs `:refer-person` (6254) and `:ref-number` vs `:refer-number` (6258); mode `imperative` (6152) vs `Imperative` (8136); degree `intensifier` (6265) vs `Intensifier` (6275); number `non-singular`/`singular` (6258) vs `Singular`/`Plural` (everywhere).
G3. `activity` definition: "process that does not end" (5272) vs rule applying it to cases where "it is ambiguous whether or not the process continues" (5753) and to past progressive "He was writing his paper yesterday" (5739-5747).
G4. Order problem: "Events in the present tense ... are annotated as activity" (5758-5759) vs habitual (5462) also in simple present, vs state (5481, simple present love). Only order of steps resolves it, and order is not stated explicitly as precedence.
G5. Ambiguous-ended fallback: 5753-5754 (activity) vs 5800-5801 ("the `atelic process` label can be used").
G6. 5843-5844 "Events that have ended prior to document creation time ... move on" vs past progressive Activity (5747) and "He started playing the violin" Activity (5780-5786), a past event.
G7. Terminative/completive markers (`stop`, `finish`, `start`, `keep on`, `used to`) are absent as nodes in every aspect example (5877, 5915, 5781, 5792, 5446). The text never states whether they are dropped or become concepts; the same applies to `able` (5591, `be able to`) and `can` (5605).
G8. `-ing` outside referring expressions: no aspect "at this point" (5371-5373) but no graph given; not specified what to assign for "stopped barking" (5375-5376).
G9. Predicate nominal event nominal ("It was an earthquake", 5384): "not annotated at this point" (5379-5380), no graph, unclear value.
G10. Inactive actions: "annotated as `state` ... in all constructions" (5630-5631) vs `He is playing the violin` Activity (5769) and `work` ("works/is working") listed as state; open lists "most frequent" (5624-5628).
G11. Expressive: definition excludes things that refer to events (6117) but the only example is `save-02` with `:mode expressive` (6128-6137); "Yup" has no node. Also variable `d/` used twice in that graph (6132 `d/ dollar`, 6133 `d/ day`) and "chalk ... up" tagged `imperative` with ARG0 person 2nd (6143-6145) though it is not a command.
G12. Polarity gaps: value `-` only (6183), but `umr-unknown` (6166) undefined; relation between `:polarity -` and `:modstr FullNeg` (8177, 8215, 6251; "He does not kill me" has no `:polarity -` while FullNeg) never explained; "Unhealthy food" gets `:polarity -` as property-level but this is "not necessarily semantic negation" (6172); content questions' polarity not addressed.
G13. Quant: no definition of allowed values, spelling of numbers, ranges, `a couple of hundred` -> `couple :op1 (monetary-quantity :quant 100 ...)` (6129-6132) is an unexplained treatment.
G14. Ref: singular marking inconsistent. Text: "If an explicit nominal is marked for plural or dual number" (6209); graphs mark `Singular` on `d/ dog` (5357), `c/ cat` (5487), `a/ aria` (5598), `d/ door` (6074) but not on `t/ tuna` (5488), `b/ bike` (5417), `c/ cat` (5563, 5984), `s/ soup` (5816), `l/ lawn` (5880). `ref-person` on `p2/ person` repeated as `:ref-person Plural` (5580-5581, a typo for `:ref-number`).
G15. Named persons (`p/ person :name (n/ name :op1 "Mary")`, 5878) have neither ref-person nor ref-number (consistent with 8080) but 3-3-5 says "any entity concept" (6209).
G16. `:ref-number` for implicit `thing`: shown without attributes (6249) while `person` gets both (6246-6248).
G17. Degree: English example shows `(v/ very)` as a concept (6282) although the text says English can be treated through the lexicon (6265-6266, 6285). Which representation applies to English is not decided.
G18. Cheat sheet: property modifier "either" `:ARG1-of have-mod-91` or `:mod` (8069-8071) and participant nominalization "either" option (8064-8066): two outputs for one input, no criterion.
G19. Cheat sheet says `:name` and `:wiki` "(8077)"; project excludes `:wiki`. Moreover wiki values in examples are inconsistent (`"Taos_New_Mexico"` 5434, 5452; `"Albuquerque"` 5553; `"StubHub"` 6199).
G20. Cheat sheet "give :ref-person to person nodes ... but not those corresponding to named entities" (8080) vs 3-3-5 "can apply to any entity concept" (6209). Also `ref-number` gets `thing`/other concepts.
G21. Cheat sheet is partly GUI procedure (buttons "Lexicalized Concept", "add to Lexicon", "Named Entity Types", 8032-8066); these are tool instructions, not annotation rules.
G22. Cheat sheet 8083 "relation with the ... predicate as the parent": `:modpred w` has the modal predicate as its VALUE; the event is the child. Direction wording is misleading. Also `:quot` described as relation with reporting verb "as the parent" (8084) but Part 6 uses `:quot e` with `e` the generic root (8178) and an unclosed `:actor (p/ person` (8161).
G23. Cheat sheet 8031: the top node of the sentence is the main verb; but `:modpred` events and ability-modal events (5592) place the ability event on top without a modal node. No rule says ability modals (`can`, `be able to`) create no node.
G24. Cheat sheet 8085 "Give all other events a `:modstr`" vs examples with events under `:modpred` having none (5549-5555) and ability events with `NeutAff` (5600); rule for which events get modstr is stated only by exclusion.
G25. Typos/malformations inside the official graphs (they must be excluded from tests or repaired): 5580-5581 `:ref-person 3rd :ref-person Plural`; 5574 `dread` without `-01`; 5432 `:ARG` unnumbered; 5654-5656 missing `)` closing `a/ and` before `:aspect` (the graph is unbalanced); 5661-5666 `hunger-01` graph has misplaced `)` so `:ref-number Singular` and `:aspect Reversible State` hang outside; 5815 `cool` without sense; 6201-6203 `:Aspect`; 8160-8162 unbalanced; 8318-8319 `(e/ event :mod h)` (a variable as `:mod` of event); 8084 "strenght".
G26. 6217-6218: "Bill saw rare birds today." annotated `see-01` with `:aspect State` (6222) contradicting the inactive-actions rule only if it were Performance; but `today` is missing (no `:temporal`); the example omits a time expression. Unverified whether intentional.
G27. 5428-5441 vs 5446-5459: `vacation-01` has `:ARG (c/ city ...)` (5432) in 1c but `:ARG1` in 1d (5450): internal inconsistency.
G28. 5317-5318 vs 5681-5688: "now" in `be-temporally-at-91` takes ARG1 now, ARG2 date-entity (5684-5686): predicate frame ARG numbering not described in range.
G29. Lattice figure and person/number lattices are images (5258, 6256, 6260): exact structure not recoverable from text. Unverified.
G30. Part 6 is entirely non-English and ends mid-structure (8329); it uses `:actor`, `:undergoer`, `:other-role` (8133), `event` as root (8160), `:duration` for "on and on" (8251). It cannot serve as English test material. Sentences 097/098 differ only in polarity placement: 097 `FullNeg` on `neh'-01`, 098 `FullNeg` on `bii'in-01`, `:quot e` in both.
G31. Cheat sheet 8031-8034 says highlight/lexicon steps; the concept inventory for non-verbal and event concept words without frames (lexical event concepts without frame files, 8047) is defined only in another part.
G32. Aspect granularity: "most fine-grained aspect distinctions are very difficult to judge in annotation" (5254-5256) for English, yet examples all use fine values (Inherent State, Reversible Directed Achievement...). The text does not tell the annotator which to use.

## 4. Worked examples

Sentence, then graph copied from the source (tabs preserved), then line number. Entries marked MALFORMED contain errors in the official text (G25).

E1. Part 6 (Arapaho, English translation "Wohei, the Crow Chief said to the ones sitting there, 'dig for them, dig for them!'") line 8111; graph at 8120-8138:
```
(h/ hee3-01 'say s.t. to s.o.'
   :ARG0 (p/ person
	   :ref-person 3rd
	   :ref-number Singular)
   :ARG1 (p2/ person
	   :ARG0-of (x/ 3ii'oku 'sit'
		   :aspect State
		   :modstr FullAff)
	   :mod (n/ nuhu' 'this')
	   :ref-number Plural) 
   :ARG2 (n2/ nooxoh-01 'dig for s.t. with a tool'
	   :ARG0 p2
	   :ARG1 (t/ thing)
	   :other-role (w/ wohei)
	   :aspect Performance
	   :modstr PrtAff
	   :mode Imperative)
   :aspect Performance
   :modstr FullAff)
```
E2. Part 6, "If you find [the bullets], he does not kill me." (8153), graph 8160-8178. MALFORMED (unclosed `:actor (p/ person`, root `event`, `:quot e`):
```
(e/ event
	:actor (p/ person
	:theme (n/ neh'-01 'kill s.o.'
		:ARG0 (p2/ person
			:ref-person 3rd
			:ref-number Singular)
		:ARG1 (p3/ person
			:ref-person 1st
			:ref-number Singular)
		:condition (b/ bii'in-01 'find s.t.'
			:ARG0 (p4/ person
				:ref-person 2nd
				:ref-number Plural)
			:ARG1 (t/ thing)
			:aspect Performance
			:modstr FullAff)
		:aspect Performance
		:modstr FullNeg
		:quot e))
```
E3. Part 6, "If you don't find them, then he kills me." (8198), graph 8200-8218 (same shape as E2 with the FullNeg/FullAff moved): `bii'in-01` has `:modstr FullNeg` (8215), `neh'-01` has `:modstr FullAff` (8217). MALFORMED likewise.
E4. Part 6, "On and on they were digging (for them)." (8240), graph 8246-8253:
```
(n/ nooxohei-01 'dig for s.t. unspecified'
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Plural)
	:ARG1 (t/ thing)
	:duration (w/ wo'oe'onoun 'on and on')
	:aspect Activity
	:modstr FullAff)
```
E5. Part 6, "The ground had a white mark/streak in it." (8266), graph 8270-8274:
```
(h/ have-mod-91
       :ARG1 (t /thing)
       :ARG2 (n/ nooko'wuutee 'have.white.streak')
       :aspect State
       :modstr FullAff)
```
E6. Part 6, "For seven days they are digging (for them)." (8284), graph 8289-8298:
```
(n/ nooxohei-01 'dig for s.t. unspecified'
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Plural)
	:ARG1 (t/ thing)
	:duration (t2/ temporal-quantity
		:unit (u/ uuus 'day')
		:quant 7)
	:aspect Activity
	:modstr FullAff)
```
E7. Part 6, "They failed to find them;" (8310), graph 8314-8321. MALFORMED (`:mod h` on `event`):
```
(h/ hoo3ontii 'fail to do s.t.'
       :ARG0 (p/ person
	       :ref-person 3rd
	       :ref-number Plural)
	   :ARG1 (e/ event
		   :mod h)
       :aspect Performance
       :modstr FullAff)
```
E8. 3-3-1-1 (1a), "He presented his research at the meeting yesterday." (5306), 5307-5318:
```
(p/ present-01
	:ARG0 (p2/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (t/ thing
		:ARG1-of (r/ research-01
			:ARG0 p2))
	:place (m/ meet-01
		:aspect Process)
	:temporal (y/ yesterday)
	:aspect Performance
	:modstr FullAff)
```
E9. 3-3-1-1 (1b), "After the game, she went home." (5322), 5323-5332:
```
(g/ go-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG4 (h/ home)
	:temporal (a/ after
		:op1 (g2/ game
			:aspect Process))
	:aspect Performance
	:modstr FullAff)
```
E10. 3-3-1-1 (2a), "The second training was cancelled yesterday." (5342), 5343-5350:
```
(c/ cancel-01
	:ARG1 (t/ train-01
		:ord (o/ ordinal-entity
			:value 2)
		:aspect Process)
	:temporal (y/ yesterday)
	:aspect Performance
	:modstr FullAff) 
```
E11. 3-3-1-1 (2b), "The dog interrupted the meeting with his barking." (5354), 5355-5364:
```
(i/ interrupt-01
	:ARG0 (d/ dog
		:ref-number Singular)
	:ARG1 (m/ meet-01
		:aspect Process)
	:manner (b/ bark-01
		:ARG0 d
		:aspect Process)
	:aspect Performance
	:modstr FullAff) 
```
E12. 3-3-1-2 (1a), "He bakes pies." (5400), 5401-5408:
```
(b/ bake-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (p2/ pie
		:ref-number Plural)
	:aspect Habitual
	:modstr FullAff) 
```
E13. 3-3-1-2 (1b), "She rides her bike to work." (5412), 5413-5423:
```
(r/ ride-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (b/ bike
		:poss p)
	:goal (w/ work-01
		:ARG0 p
		:aspect Process)
	:aspect Habitual
	:modstr FullAff)
```
E14. 3-3-1-2 (1d), "They used to vacation in Taos every winter." (5445), 5446-5459 (contains `:wiki`, see C-R91):
```
(v/ vacation-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Plural)
	:ARG1 (c/ city
		:name (n/ name :op1 "Taos")
		:wiki "Taos_New_Mexico")
	:frequency (r/ rate-entity-91
		:ARG3 (t/ temporal-quantity
			:quant 1
			:unit (y/ year))
		:ARG4 (w/ winter))
	:aspect Habitual
	:modstr FullAff)
```
E15. 3-3-1-3 (1a), "My cat loves tuna." (5481), 5482-5490:
```
(l/ love-01
	:ARG0 (c/ cat
		:poss (p/ person
			:ref-person 1st
			:ref-number Singular)
		:ref-number Singular)
	:ARG1 (t/ tuna)
	:aspect State
	:modstr FullAff)
```
E16. 3-3-1-3 (1b), "The doctor is tall." (5494), 5495-5500:
```
(h/ have-mod-91
	:ARG1 (d/ doctor
		:ref-number Singular)
	:ARG2 (t/ tall)
	:aspect State
	:modstr FullAff)
```
E17. 3-3-1-3 (1c), "The book is on the table." (5504), 5505-5510:
```
(h/ have-place-91
	:ARG1 (b/ book
		:ref-number Singular)
	:ARG2 (t/ table)
	:aspect State
	:modstr FullAff)
```
E18. 3-3-1-3 (1d), "She is an architect." (5514), 5515-5521:
```
(h/ have-role-91
	:ARG1 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG3 (a/ architect)
	:aspect State
	:modstr FullAff) 
```
E19. 3-3-1-3 (1e), "Your glass is in the kitchen." (5525), 5526-5533:
```
(h/ have-place-91 
	:ARG1 (g/ glass
		:poss (p/ person
			:ref-person 2nd
			:ref-number Singular))
	:ARG2 (k/ kitchen)
	:aspect State
	:modstr FullAff)
```
E20. 3-3-1-3 (2a), "He wants to travel to Albuquerque." (5544), 5545-5557 (`:wiki` present):
```
(w/ want-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (t/ travel-01
		:ARG0 p
		:ARG4 (c/ city
			:name (n/ name :op1 "Albuquerque")
			:wiki "Albuquerque")
		:aspect Performance
		:modpred w)
	:aspect State
	:modstr FullAff)
```
E21. 3-3-1-3 (2b), "The cat needs to be fed." (5561), 5562-5569 (note `:ARG c`, unnumbered):
```
(n/ need-01
	:ARG0 (c/ cat)
	:ARG1 (f/ feed-01
		:ARG c
		:aspect Performance
		:modpred n)
	:aspect State
	:modstr FullAff)
```
E22. 3-3-1-3 (2c), "He's dreading their decision." (5573), 5574-5585. MALFORMED (`dread` no sense, `:ref-person Plural`):
```
(d/ dread  
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (d2/ decide-01
		:ARG0 (p2/ person
			:ref-person 3rd
			:ref-person Plural)
		:aspect Process
		:modpred d)
	:aspect State
	:modstr FullAff)
```
E23. 3-3-1-3 (3a), "She is able to sing that aria." (5591), 5592-5600:
```
(s/ sing-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (a/ aria
		:mod (t/ that)
		:ref-number Singular)
	:aspect State
	:modstr NeutAff)
```
E24. 3-3-1-3 (3b), "This car can go up to 150 mph." (5604), 5605-5613:
```
(g/ go-01
	:ARG0 (c/ car
		:mod (t/ this)
		:ref-number Singular)
	:manner (s/ speed-quantity
		:quant 150
		:unit (m/ miles-per-hour))
	:aspect State
	:modstr NeutAff)
```
E25. 3-3-1-3 (4a), "My cat is black and white." (5645), 5646-5656. MALFORMED (`a/ and` is not closed; `Inherent State`):
```
(h/ have-mod-91
	:ARG1 (c/ cat
		:poss (p/ person
			:ref-person 1st
			:ref-number Singular)
		:ref-number Singular)
	:ARG2 (a/ and
		:op1 (b/ black)
		:op2 (w/ white)
	:aspect Inherent State
	:modstr FullAff)
```
E26. 3-3-1-3 (4d), "It is 2:30pm." (5682), 5683-5688:
```
(b/ be-temporally-at-91
	:ARG1 (n/ now)
	:ARG2 (d/ date-entity
		:time 14:30)
	:aspect Point State
	:modstr FullAff)
```
E27. 3-3-1-4 (1a), "He is still writing his paper." (5724), 5725-5734:
```
(w/ write-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (p2/ paper
		:poss p
		:ref-number Singular)
	:mod (s/ still)
	:aspect Activity
	:modstr FullAff)
```
E28. 3-3-1-4 (2), "He is playing the violin." (5763), 5764-5770:
```
(p/ play-01
	:ARG0 (p2/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG2 (v/ violin)
	:aspect Activity
	:modstr FullAff)
```
E29. 3-3-1-4 (3a), "He started playing the violin." (5780): same graph as E28 (5781-5787). "He kept on playing the violin." (5791): same graph (5792-5798).
E30. 3-3-1-4 (4), "The soup was cooling on the counter." (5814), 5815-5819:
```
(c/ cool
	:ARG1 (s/ soup)
	:place (c2/ counter)
	:aspect Directed Activity
	:modstr FullAff)
```
E31. 3-3-1-4 (5), "The cat was meowing outside the door." (5824), 5825-5831:
```
(m/ meow-01
	:ARG0 (c/ cat
		:ref-number Singular)
	:place (o/ outside
		:op1 (d/ door))
	:aspect Undirected Activity
	:modstr FullAff)
```
E32. 3-3-1-5 (1a), "Mary stopped mowing the lawn." (5876), 5877-5882:
```
(m/ mow-01
	:ARG0 (p/ person
		:name (n/ name :op1 "Mary"))
	:ARG1 (l/ lawn)
	:aspect Endeavor
	:modstr FullAff)
```
E33. 3-3-1-5 (1b), "Mary mowed the lawn for thirty minutes." (5886), 5887-5895:
```
(m/ mow-01
	:ARG0 (p/ person
		:name (n/ name :op1 "Mary"))
	:ARG1 (l/ lawn)
	:duration (t/ temporal-quantity
		:unit (m2/ minute)
		:quant 30)
	:aspect Endeavor
	:modstr FullAff)
```
E34. 3-3-1-5 (1d), "They walked along the river." (5903), 5904-5910:
```
(w/ walk-01
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Plural)
	:ARG2 (a/ along
		:op1 (r/ river))
	:aspect Endeavor
	:modstr FullAff)
```
E35. 3-3-1-5 (1e), "They finished walking along the river." (5914), 5915-5922: same as E34 with `:aspect Performance`. E36. 3-3-1-5 (1f), "They walked along the river in 3 hours." (5926), 5927-5937: E34 plus `:duration (t/ temporal-quantity :unit (h/ hour) :quant 3)` and `:aspect Performance`.
E37. 3-3-1-5 (2c), "The cat meowed (once)." (6020), 6021-6025:
```
(m/ meow-01
	:ARG0 (c/ cat
		:ref-number Singular)
	:aspect Semelfactive
	:modstr FullAff)
```
E38. 3-3-1-5 (3a), "The door opened." (6071), 6072-6076:
```
(o/ open-01
	:ARG1 (d/ door
		:ref-number Singular)
	:aspect Reversible Directed Achievement
	:modstr FullAff)
```
E39. 3-3-1-5 (3c), "I ate an apple pancake." (6089), 6090-6098:
```
(e/ eat-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (p2/ pancake
		:mod (a/ apple)
		:ref-number Singular)
	:aspect Incremental Accomplishment
	:modstr FullAff)
```
E40. 3-3-2 (1c) "Did you see that?" (6157), 6158-6166; 3-3-3 (1a) "Unhealthy food." (6178), 6180-6183 (`(t/ thing :ARG1-of (e/ eat-01) :mod (h/ healthy :polarity -))`); 3-3-6 (1) "The tree is very large." English graph 6279-6285:
```
(s/ see-01
      :ARG0 (p/ person
      	:ref-person 2nd
	:ref-number Singular)
      :ARG1 (t/ that)
      :aspect State
      :modstr NeutAff
      :mode interrogative
      :polarity umr-unknown)
```
```
(h/ have-mod-91
	:ARG1 (t/ tree)
	:ARG2 (l/ large
		:degree (v/ very))
	:aspect State
	:modstr FullAff)
Lexicon: Very - Intensifier
```
Also usable: 3-3-4 "As of now , five million tickets have been sold on the StubHub website ." (6193), graph 6194-6203 (has `:Aspect`, `:wiki`, no `:modstr`).
