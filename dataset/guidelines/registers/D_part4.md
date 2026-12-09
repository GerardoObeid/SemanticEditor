# D_part4: rule register for Part 4 (Document-Level Representation), lines 6290-8026 of umr_guidelines_0.9.md

Conventions: "L" = line number in the official file. "implicit" = not stated as a rule, but every example in the text follows it (so it is an observed convention, flagged as such). "unverified" = I could not confirm it from the lines I was allowed to read (Part 3 and the figures are outside my range). Tuple notation used by the text for document-level relations is `(PARENT :relation CHILD)` inside `:temporal`, `:modal`, `:coref` lists of a `(sN/ sentence ...)` node; the text never states this syntax explicitly (see G-section).

Checkable: F = graph alone; T = needs sentence text; S = needs semantic judgement.

## 1. Rules

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| D-R1 | 6294-6300 | Treat pronouns as the anaphoric expressions that document-level coreference annotation targets. [Derivable: candidate pronoun nodes are visible as person nodes with :ref-person/:ref-number (L6338); which pronoun links to what is not derivable] | scope | T | "For UMR annotation, we focus on pronouns." (L6300) | contradicts: examples also link events (L6406-6609) and identity-91 names, and bare pronoun-like nodes only; scope sentence is narrower than practice | clarify: state scope = entity mentions that are pronoun-derived person/thing nodes + event mentions |
| D-R2 | 6300 | Mark an identity relation between two entity mentions (same referent) with the document-level relation `:same-entity`. [Derivable: no; antecedent choice needs coreference resolution] | vocabulary | S | `:coref(s2p :same-entity s3p))` (L6354) | contradicts: same line says "we label such relations as *same*" but the relation used is `:same-entity` | clarify: closed name is `:same-entity` |
| D-R3 | 6354, 6399, 6474, 6552, 6609 | Put coreference tuples in a `:coref` slot of the `sentence` node of the document-level annotation, one tuple `(NODE :relation NODE)` per link. | structure | F | `:coref (p :subset-of p2))` (L6399) | incomplete: slot placement (which sentence's node holds a cross-sentence link) is never stated; examples put it in the LATER sentence; single tuples are sometimes unparenthesised (L6354, L6609) | modify: always a list of parenthesised tuples, stored in the later sentence |
| D-R4 | 6354, 6474, 6552 | Write the earlier mention first and the later mention second in `:same-entity` and `:same-event` tuples. [implicit] | convention | F | `(s1c :same-event s2c)` (L6474) | incomplete: order not stated; and `:subset-of` examples use the opposite order (later first, L6608-6609) | modify: fix one order explicitly for each relation |
| D-R5 | 6357-6358 | Mark a mention of one member of a set of entities with `:subset-of` pointing to the mention of the whole set (member :subset-of set). | vocabulary | S | "`p2` is annotated with a `:subset-of` relation to the `p3` node" (L6357) | contradicts: text names the nodes p2 (he) and p3 (we) but the example annotates `(p :subset-of p2)` (L6399) with he=p, we=p2 | clarify: member first, set second; fix example ids |
| D-R6 | 6406 | Mark two event mentions that refer to the same event with `:same-event`. | vocabulary | S | `(s1c :same-event s2c)` (L6474) | none | adopt |
| D-R7 | 6476-6477 | Count two event mentions as the same event even when they use very different words (introduced/provide). | scope | S | `(s1i :same-event s2p)` (L6552) | ambiguous: no criteria for "same underlying event" | clarify: give criteria (same participants, time, place) |
| D-R8 | 6554-6555 | Mark an event mention that denotes a subset of another event mention (e.g. two arrests within the arrests) with `:subset-of`. | vocabulary | S | "both the `s1a2` node and the `s1a3` node are annotated with a `:subset-of` relation to `s2a`" (L6554) | contradicts: text says s1a2 :subset-of s2a, example writes `(s2a :subset-of s1a2)` (L6608), reversed | modify: fix example or direction text |
| D-R9 | 6612-6620 | (Commented-out text) do not annotate subevent or script relations in coreference; they go under temporal relations. | scope | S | "For now UMR does not annotate cases where one event is a subevent of another" (L6615) | ambiguous: inside an HTML comment, so status (rule or note) is unclear | clarify: decide; if kept, say subevent -> :contained (see D-R48) |
| D-R10 | 6354, 6391, 6474 | Refer to sentence-level nodes in the document-level graph with an id made of sentence number + original variable (s3p, s1h2). [implicit] | convention | F | `(s3d :before s3d2)` (L6349-6350) | incomplete: naming never stated; examples also use bare `s`, `s1` for the sentence node (L6390, L6438) | modify: define the id scheme; require it match a node of the numbered sentence graph |
| D-R11 | 6626-6627 | Annotate a time expression that modifies a predicate at the sentence level with `:temporal`, not at the document level. | structure | F | `:temporal (d/ date-entity :year 1998 :month 4)` (L6654) | none | adopt |
| D-R12 | 6627 | Annotate the event-DCT relation at the sentence level as `:temporal (b2/before :op (n/now))` when the relation to DCT is defined. [Derivable: partly from tense; T] | attribute | T | `:temporal (b2/before :op (n/now))` (L6627, L6655) | contradicts: every document-level example instead uses (DCT :before X) or (PAST_REF :contained X) tuples (L6349, L6822) and no example other than L6655 has `before now`; the text never says one is converted into the other | modify: choose one place for event-DCT (document level) and say sentence level omits it; or state the conversion |
| D-R13 | 6627-6628 | Annotate the relation between an event and a time expression whenever a time expression is present in the sentence. | structure | T | - | ambiguous: overlaps with D-R30/D-R33 (which restrict it) | clarify: refer to procedure steps 1-2 |
| D-R14 | 6627-6628 | Annotate the event-DCT relation only when it is clearly defined in context (signed: yes; fight: no). | convention | S | "the temporal relation between *fight* and the DCT is not" (L6627) | ambiguous: no test for "clearly defined"; also clashes with D-R29 ("All events need at least one temporal annotation") | clarify |
| D-R15 | 6659-6661 | Annotate at document level only event-event and time-time relations; annotate time-time only when a relative time depends on another time expression. | scope | S | - | none | adopt |
| D-R16 | 6663 | Annotate event-event relations only when supported by morpho-syntactic clues or when a clear temporal sequence can be inferred. | scope | S | - | contradicts: L6771 "All events need to receive at least one temporal annotation" | modify: say the fallback is the tense metanode (step 5) |
| D-R17 | 6665-6667 | Annotate temporal dependency in two passes: first the superstructure (metanodes + time expressions), then events. | procedure | F | - | none | adopt |
| D-R18 | 6673 | Use `:depends-on` as the relation linking all nodes of the temporal superstructure. | vocabulary | F | - | incomplete: no example shows a `:depends-on` tuple; tuple syntax and what the time-time relation (before/after?) is are not given | clarify: add examples; state whether `:depends-on` replaces or accompanies :before/:after |
| D-R19 | 6679-6681 | Include exactly four predefined metanodes, PAST_REF, PRESENT_REF, FUTURE_REF, DCT, as direct children of ROOT in every temporal structure; they do not correspond to text. | structure | F | - | contradicts: spelled `Future_Ref` in L6548; `ROOT` itself is also a node (L6679) so the node set is 5 | adopt with fixed spelling |
| D-R20 | 6688 | Identify all time expressions in the document and add them to the superstructure before annotating events. | procedure | T | - | none | adopt |
| D-R21 | 6727-6731 | Do not represent unlocatable time expressions (duration "for three hours", quantification "every day") in the temporal dependency; they only affect aspect. [Derivable: partly F: temporal-quantity/:duration/:quant-every nodes; some need T] | scope | T | "every month" (L6722) | none | adopt |
| D-R22 | 6735-6739 | Attach a vague locatable time expression (nowadays, in the old days) as a child of PRESENT_REF, PAST_REF or FUTURE_REF. | structure | S | "Vague ... nowadays ... Present/Past/Future_Ref" (L6716-6718) | ambiguous: no test for vague vs concrete | clarify |
| D-R23 | 6741-6744 | Attach a relative concrete time expression to DCT (yesterday) or to the concrete time it depends on (the week before). | structure | T | "DCT, another Concrete" (L6713) | none | adopt |
| D-R24 | 6744-6746 | Attach an absolute concrete time expression (in 2019) to ROOT. [Derivable: F if a date-entity has an explicit :year] | structure | F | "May 2015 ... ROOT" (L6708) | none | adopt |
| D-R25 | 6755-6759 | Make each event a child of a time expression in the superstructure, or another event, or both. | structure | S | - | none | adopt |
| D-R26 | 6757-6759 | Read each temporal relation label as the relation of the CHILD to the PARENT. | convention | F | "the labels characterize the relation from child to parent" (L6757) | incomplete: tuple order `(PARENT :rel CHILD)` is never stated; examples obey it but plain reading of the tuples gives the reverse (see G-section) | modify: state tuple order explicitly |
| D-R27 | 6760 | Use `:contained` when the child is entirely within the parent (parent starts before and ends after the child). | vocabulary | S | `(PAST_REF :contained s15g)` (L6822) | contradicts: the examples at L6439, L6504, L6548 use `:includes` (the Zhang and Xue 2018 name); note says `:contained` = "Includes" there | modify: forbid :includes |
| D-R28 | 6762 | Use `:after` when the child is after the parent. | vocabulary | S | `(s15g :after s16d)` (L6841) | none | adopt |
| D-R29 | 6764 | Use `:before` when the child is before the parent. | vocabulary | S | `(s16d :overlap s17h)` pattern, `(DCT :before s3d)` (L6349) | none | adopt |
| D-R30 | 6766 | Use `:overlap` when child and parent overlap partly or fully. | vocabulary | S | `(DCT :overlap s1p)` (L6391) | none | adopt |
| D-R31 | 6768-6771 | Give each event the most precise temporal location and omit annotations that follow logically from others; every event gets at least one temporal annotation and at most two (one time expression, one event). | procedure | S | - | contradicts: L6663 (see D-R16); "at most two" is implied by "may receive two" only | clarify |
| D-R32 | 6773-6774 | Step 1: link the event to a time expression in the same line; if linked go to step 4, else step 2. | procedure | T | - | ambiguous: "line" undefined (sentence? clause? Pear Story line = clause, L6807) | clarify: define "line" |
| D-R33 | 6775-6784 | Omit the event-time relation when event A is :contained in event B and B is :contained in the time expression (it follows logically). | procedure | F | - | none | adopt (checkable by transitive reduction) |
| D-R34 | 6786 | Step 2: look at time expressions in other lines and annotate only a `:contained` relation if one holds; then go to step 4 if annotated, else step 3. | procedure | S | - | ambiguous: why only :contained (not :after/:before) is not explained | clarify |
| D-R35 | 6788 | Step 3: otherwise link the event to a good parent event, scanning backwards from the immediately preceding event; if none, go to step 5. | procedure | S | - | none | adopt |
| D-R36 | 6790 | A good parent event must be a Process (or finer subtype) in the aspect annotation. [Derivable: F from :aspect on the parent] | attribute | F | "its aspect annotation is a type of Process" (L6880) | incomplete: which aspect values count as "Process or finer" is in Part 3 (unverified); the text treats Performance as Process (L6880) and also lists `:aspect Process` as a value (L6598) | clarify: list the values |
| D-R37 | 6791-6794 | A good parent event must have a compatible modal annotation: same modal parent and same edge value as the child, or a `:FullAff` edge from AUTH. [Derivable: F from the modal tuples] | attribute | F | - | none | adopt |
| D-R38 | 6796 | A good parent event must have a clear temporal relation to the child. | procedure | S | - | ambiguous: undefined | clarify |
| D-R39 | 6798 | Step 4: when an event already has a time-expression link, add a second event-event link only to order it within a set of events contained in the same time expression. | procedure | S | - | none | adopt |
| D-R40 | 6800 | Step 5: if the event cannot be linked to a time expression or event, link it to the appropriate tense metanode. [Derivable: tense metanode from tense T] | procedure | T | `(PAST_REF :contained s15g)` (L6822) | contradicts in practice: which relation and which metanode (or DCT) is used varies; see G-section on tense linking | modify: give a table tense -> (node, relation) |
| D-R41 | 6886 | Relate events that are related in the modal dependency also in the temporal dependency; time-expression relations are annotated in addition. | convention | F | - | none | adopt (checkable: every :modpred/:quot/:purpose pair has a temporal link) |
| D-R42 | 6892-6893 | Link an event with `:modpred` to its complement-taking predicate (CTP) in the temporal dependency, the complement being the child. [Derivable: pairs F; relation type S] | structure | F | `(s1s :overlap s1k)` (L6916) | none | adopt |
| D-R43 | 6892, 6916, 6937, 6963 | Choose the CTP-complement relation by meaning: overlap for see, after for want, before for wish (past complement). | convention | S | `(s1w :after s1c)` (L6937) | incomplete: no list mapping predicates to relations (the Part 4-3 lexicon gives modstr only) | modify: add the temporal relation to the predicate lexicon |
| D-R44 | 6966 | When a CTP has several ordered complements, link only the one closest in time to the CTP and link the others to other complements. | procedure | S | - | incomplete: example (4) L6968-6988 shows only one complement (`go`) and uses `s1c` = city; `visit` is not annotated | modify: replace example |
| D-R45 | 6990 | Give the CTP itself a parent by the general procedure (D-R32 to D-R40). | procedure | S | - | none | adopt |
| D-R46 | 6995-6996 | Link reported events to the reporting predicate, at least one of them; the others may link to each other or to the predicate. | procedure | S | `(s1s :before s1e) (s1e :before s1a) (s1s :after s1m)` (L7036-7038) | ambiguous vs D-R44 (complements: remaining ones MUST link to complements; reports: either); example uses `s1a` (node `and`) where `s1a2` is meant | clarify |
| D-R47 | 7045 | Link the event in a `:purpose` clause to the main-clause event, always with `:after`. [Derivable: F, complete: for each :purpose edge add (main :after purposeEvent)] | structure | F | `(s1g :after s1w)` (L7067) | none | adopt |
| D-R48 | 7073-7081 | Use `:overlap` (not :contained) for perfectly simultaneous events; use `:contained` when one event lies within the duration of the other (subevents, purely temporal relations). | convention | S | - | ambiguous: "perfectly simultaneous" is rarely decidable | clarify: give default |
| D-R49 | 7085-7096 | Annotate causal relations between events as `:after` (effect child of cause) even when they overlap; an explicitly predicated cause is its own event: (open :after prompt) and (prompt :after meow). | convention | S | "(open :after prompt)" (L7095) | ambiguous: read literally `(rain :after grow)` (L7089) says rain after grow, the reverse of what is meant (it reads correctly only with D-R26 order) | clarify: add tuple-order statement |
| D-R50 | 7111-7115 | Represent modality as a dependency graph whose nodes are events and conceivers and whose edges are modal strength/polarity values; it can be built automatically from modstr annotation plus participant roles. | structure | F | - | none | adopt |
| D-R51 | 7117-7118 | Annotate modal strength only, not modal type (epistemic, deontic, ...). | scope | F | - | none | adopt |
| D-R52 | 7146-7151 | Give each event a `:modstr` and use `:quot` to mark a reported event; derive the conceiver of a reported event from the participant roles (the ARG0 of the reporting event). [Derivable: F] | procedure | F | `(AUTH :FullAff s1p) (s1p :PrtAff s1a)` (L7141-7143) | incomplete: "participant role" used for conceiver selection is named only by example (ARG0) | clarify |
| D-R53 | 7153 | Do Stage 0 (modstr, :modpred, :quot) first; Stage 1 builds on it. | procedure | F | - | incomplete: Stage 1 content is not specified in this part | clarify |
| D-R54 | 7159-7165 | Stage 0 has two annotation types: `:modstr` (one value) and a dependency relation, `:modpred` (modal event -> modalized event) or `:quot` (reporting event -> reported event). | structure | F | - | none | adopt |
| D-R55 | 7165-7166 | Derive the modal dependency of purpose clauses and conditionals from the sentence-level `:purpose` and `:condition` (or have-condition-91 ARG1/ARG2); annotators do not repeat it at document level. | procedure | F | "without annotators needing to indicate it a second time" (L7166) | contradicts: examples spell these out in the document-level `:modal` list with extra nodes `purpose` and `have-condition` (L7764, L7828); and L7166 says the protasis is embedded under the apodosis while the examples use a new parent node | modify: state the exact conversion output (see G-section) |
| D-R56 | 7167-7168 | Annotate `:modstr` on all events except those under the scope of a modal that is its own event. | attribute | F | - | contradicts: parenthesis says "(i.e., events with `:mod` relations)", elsewhere the marker is `:modpred` (L7174, L7452) | modify: say `:modpred` |
| D-R57 | 7172-7176 | Annotate events under modals with `:modpred` to the CTP only; events under reporting events with `:modstr` and `:quot`; all others with `:modstr`. | structure | F | "Events under the scope of modals: `:modpred` relation to CPT" (L7174) | contradicts: example 4-2-2-1-1 (1) shows `:aspect Performance :modpred s1s` for knock and no modstr (L6909-6910) but 4-3-1-1-2 (1a) shows see + modstr FullAff on the complement and no :modpred (L7355-7356); Table 14 never says which verbs make a "modal event" | clarify: closed list of modal-event predicates |
| D-R58 | 7186 | Use three base strength levels: Full, Partial, Neutral. | vocabulary | S | "The cat <u>probably</u> already **ate** breakfast." Partial (L7195) | none | adopt |
| D-R59 | 7205-7208 | Use the base level of the lattice by default; coarser or finer values only if the language conventionalises them. | convention | S | - | incomplete: finer-grained values are only in images (L7210, L7212); not enumerated | modify: English = base level only (project decision) |
| D-R60 | 7217 | Use `Non-neutral` when unclear whether Full or Partial; `Non-full` when unclear whether Partial or Neutral. | vocabulary | S | - | incomplete: exact spellings of the negative counterparts and full compound labels are not given | modify: drop for English or give compound labels |
| D-R61 | 7219-7233 | Combine strength with polarity into six `:modstr` values: FullAff, PrtAff, NeutAff, NeutNeg, PrtNeg, FullNeg. | vocabulary | F | `:modstr PrtNeg` (L7320) | contradicts: table row spelled `NeutAFf` (L7228) vs `NeutAff` (L7239) | adopt with spelling NeutAff |
| D-R62 | 7237-7242 | Interpret FullAff as certainty that the event occurs, PrtAff strong but not definitive, NeutAff/NeutNeg 50/50 with positive/negative expression, PrtNeg strong certainty it does not occur, FullNeg certainty it does not occur. | vocabulary | S | "(CT+)" ... "(CT-)" (L7237-7242) | ambiguous: NeutAff vs NeutNeg is defined by "event is expressed positively/negation expressed" (surface polarity) | clarify |
| D-R63 | 7244-7249 | Use the same values for epistemic, evidential and deontic readings; do not record which reading it is. | convention | S | - | none | adopt |
| D-R64 | 7255-7260 | For non-future events: fact -> FullAff, categorical denial -> FullNeg, leaning -> PrtAff/PrtNeg, neutral -> NeutAff/NeutNeg by linguistic polarity. | attribute | T | `The dog probably didn't bark last night.` PrtNeg (L7313-7320) | none | adopt |
| D-R65 | 7337-7372 | Conflate evidence and certainty: direct perception -> Aff full; inferred/hearsay -> Prt (must have fed -> PrtAff). | attribute | T | "Mary must have fed the cat." PrtAff (L7362-7369) | none | adopt |
| D-R66 | 7378-7386 | For future events: predictive future FullAff/FullNeg; intention and command PrtAff/PrtNeg; desire and permission NeutAff/NeutNeg. | attribute | T | `You can go to Santa Fe.` NeutAff (L7426-7437) | none | adopt |
| D-R67 | 7386-7387 | Give no `:modstr` to events under the scope of a modal that is its own event; the strength guideline above applies only to grammaticalised modals that are not own events. | attribute | S | - | incomplete: no criterion for "own event" vs "grammaticalised modal" (must, can, will are treated as grammaticalised by example L7409, L7426) | modify: closed list |
| D-R68 | 7421 | Mark imperative-mood commands with `:mode Imperative` in addition to `:modstr PrtAff`. | attribute | T | `:modstr PrtAff :mode Imperative` (L7420-7421) | incomplete: `:mode` is not defined in this part (Part 3? unverified) | clarify |
| D-R69 | 7452-7454 | Annotate an event under a modal event with `:modpred` to that modal only (no :modstr). | structure | F | `:modpred w` (L7470) | none | adopt |
| D-R70 | 7550-7553 | Give the modal event itself a `:modstr` unless it is under another modal; the strength the modal imparts on its complement is NOT annotated at Stage 0 (stays `:Unsp`) and is filled in later from the lexicon. | procedure | F | `(s1w :Unsp s1v)` (L7479) | contradicts: `:Unsp` is not in the closed value list (D-R61) | modify: add :Unsp as a document-level placeholder value |
| D-R71 | 7559-7563 | Annotate an event under a reporting or speech predicate with both `:quot` to the predicate and its own `:modstr`. | structure | F | `:modstr FullAff :quot s` (L7581-7582) | none | adopt |
| D-R72 | 7725-7735 | The reporting predicate's modstr is the author's certainty that the report happened; the reported event's modstr is the reporter's certainty. | attribute | S | "the author is certain about the saying event, so it is annotated with `Aff`" (L7732-7734) | contradicts: examples (1d),(1e) tuple `(AUTH :FullNeg s1s)` (L7695, L7721) while sentence-level say-01 has `:modstr FullAff` (L7691, L7717) | modify: fix examples |
| D-R73 | 7741-7742 | Give an event in a purpose clause `:purpose` to the main event at sentence level and its own `:modstr` at document level. | structure | F | `:purpose (f/ fight-01 ... :modstr FullAff)` (L7752-7756) | none | adopt |
| D-R74 | 7791-7795 | In a purpose clause, record only negation or modals inside the clause in `:modstr`, not the non-full stance of the purpose itself. | attribute | S | "He walked quickly in order to not arrive late." FullNeg (L7769-7779) | none | adopt |
| D-R75 | 7801-7804 | Annotate the protasis with `:condition` to the apodosis at sentence level, and give both events their own `:modstr`. | structure | F | `:condition (h/ hunger-01 ... :modstr FullAff)` (L7819-7822) | ambiguous: direction and meaning when have-condition-91 is used (L7166) are not stated | clarify |
| D-R76 | 7879-7884 | In a conditional, record only negation or modals inside the clause in `:modstr`; the conditional uncertainty is carried by `:condition`. | attribute | S | `:modstr FullNeg` for "she isn't hungry" (L7869) | none | adopt |
| D-R77 | 7890-7908 | Store the modstr that a modal predicate imparts on its complement in the predicate's frame file as `:modstr of complement: <value>` (e.g. want.01: NeutAff). | structure | F | `:modstr of complement: NeutAff` (L7907) | incomplete: project's frames.jsonl has no such field | modify: add field; derivable by a lookup table |
| D-R78 | 7910-7924 | Read a modal's complement strength as the belief of the modal event's `:experiencer`, which may differ from the author. | convention | S | "Mary wants to visit France next month, but I don't think that's possible." (L7919-7920) | incomplete: frame shows Arg0 "wanter", not :experiencer (L7899-7905) | clarify |
| D-R79 | 7926-7939 | Factive predicates (manage to) impart FullAff; strong epistemic (expect that, deduce) and strong deontic intention/obligation (plan to, decide to, need, demand) PrtAff; weak deontic desire/permission (want, allow) NeutAff; negating modals (doubt, forbid, wish) NeutNeg, PrtNeg, FullNeg. | vocabulary | T | - | none (matches lexicon) | adopt |
| D-R80 | 7945-7950 | The lexicon value labels the link between the modal predicate node and its complement event node. | convention | F | "want is in the NeutAff list" (L7948-7949) | none | adopt |
| D-R81 | 7952-7960 | Lexicon FullAff: simple declaratives; certainty words; predictive future will and non-intentional be going to; factual predicates (manage to, finished). | vocabulary | T | - | ambiguous: "declarative sentences" is a default, and non-intentional vs intentional be going to is S | clarify |
| D-R82 | 7962-7979 | Lexicon PrtAff: strong epistemic modals, probably/likely, intention, obligation, imperatives, purpose clauses. | vocabulary | T | - | ambiguous: must/have to appear as both epistemic and deontic (same value) | adopt |
| D-R83 | 7981-7996 | Lexicon NeutAff: may, might, could have, maybe/possibly, conditionals, hope/fear/worry/dread, desire, permission. | vocabulary | T | - | ambiguous: "could" alone, "can", "would", "shall" absent | modify: extend lexicon |
| D-R84 | 7998-8003 | Lexicon NeutNeg: doubt predicates; some NeutAff items with negation. | vocabulary | T | - | incomplete: "some" unspecified | modify: list |
| D-R85 | 8005-8011 | Lexicon PrtNeg: forbid, ban, disallow; negative imperatives; some PrtAff items with negation. | vocabulary | T | - | incomplete: "some" unspecified | modify: list |
| D-R86 | 8013-8023 | Lexicon FullNeg: not/never/no NP; entailing negative CTPs (deny, prevent, prohibit, block, cease, avoid, it is impossible that); counterfactuals; wish. | vocabulary | T | - | incomplete: no form test for counterfactuals | clarify |
| D-R87 | 7988 | Convert conditionals automatically in the sentence-to-document conversion; do not annotate by hand. | procedure | F | "Conditionals (done automatically in the conversion ...)" (L7988) | see G-section (structure of the output) | clarify |
| D-R88 | 7141-7143, 7588-7590, 7644-7646, 7669-7671 | For a reported event the modal tuples are: (AUTH V_reporter reportingEvent), (AUTH V_reporter conceiver), (conceiver V_reported reportedEvent). [implicit pattern; Derivable: F from :modstr and :quot] | structure | F | `(AUTH :NeutAff s1s) (AUTH :NeutAff s1p) (s1p :FullAff s1g)` (L7644-7646) | incomplete: pattern never stated; 4-3 (1) lists the conceiver edge before the event edge (L7141-7142); examples (1c),(1d),(1e) break it (G-section) | modify: state and check |
| D-R89 | 7477-7479, 7498-7500, 7520-7522 | For a modal CTP the modal tuples are: (AUTH V conceiver), (conceiver V CTP), (CTP :Unsp complement). [implicit; Derivable: F] | structure | F | `(AUTH :FullAff s1p) (s1p :FullAff s1w) (s1w :Unsp s1v)` (L7477-7479) | contradicts: no (AUTH :V CTP) edge here, whereas reports have one; example (1c) uses PrtAff on AUTH->conceiver but FullAff conceiver->CTP | clarify |
| D-R90 | 7762-7765, 7785-7788 | For a purpose clause: tuples (AUTH V main), (AUTH V person), (person :PrtAff purpose), (purpose V_clause purposeEvent), with a pseudo-node `purpose`. [implicit; Derivable: F] | structure | F | `(s1p :PrtAff purpose) (purpose :FullAff s1f)` (L7764-7765) | contradicts: L7166 says purpose events are daughters of the main event but the edge starts at the participant s1p | modify: parent should be main event node |
| D-R91 | 7828-7830, 7851-7853, 7875-7877 | For a conditional: tuples (AUTH :NeutAff have-condition), (have-condition V_protasis protasis), (have-condition V_apodosis apodosis), with a pseudo-node `have-condition`. [implicit; Derivable: F] | structure | F | `(AUTH :NeutAff have-condition)` (L7828) | contradicts: L7166 offers `:condition` embedding or have-condition-91, not a pseudo-node `have-condition`; example (1c) writes s1c where the node is s1w | modify |
| D-R92 | 7138-7141, 6819-6821 | Make the default modal tuple `(AUTH :modstr event)` for an ordinary event; `ROOT :MODAL AUTH` appears only in the Pear Story fragment. [implicit] | structure | F | `(ROOT :MODAL AUTH) (AUTH :FullAff s15g)` (L6820-6821) | incomplete: ROOT/MODAL tuple is not required by any other example | clarify |
| D-R93 | 6443-6445 | Use the node `NULL_BELIEVER` as conceiver for agentless "is believed" events (AUTH :FullAff NULL_BELIEVER), (NULL_BELIEVER :FullAff believeEvent...). [implicit] | structure | S | `(AUTH :FullAff NULL_BELIEVER)` (L6443) | incomplete: NULL_BELIEVER never defined | clarify |

Derivability summary (my reading): derivable from the sentence graph (F) are the default (AUTH :modstr e) edges, :quot/:modpred reporter-conceiver edges (D-R88, D-R89), purpose :after links (D-R47), purpose/condition modal subtrees (D-R55, D-R90, D-R91), lexicon-based complement strength (D-R77 by lookup, if the predicate is known), absolute timex -> ROOT (D-R24). Derivable only with the sentence text: tense metanode choice (D-R40), event-time-expression links (D-R32), relative vs absolute timex (D-R23), unlocatable timex (D-R21). Needs judgement: all coreference (D-R2 to D-R8), all event-event relations except purpose (D-R35 to D-R49), contained vs overlap, which items are "modal events", counterfactuals, intentional vs non-intentional be going to.

Sentence-document relation (collected): (a) `:modstr` and `:aspect` stay on sentence-level nodes (L7146, L7164-7168); (b) the modal graph is "built up behind the scenes" from `:modstr`, `:quot`, `:modpred` and participant roles (L7113-7115, L7149-7151); (c) purpose and condition modal structure is extrapolated from `:purpose`/`:condition` (L7165-7166, L7988); (d) time expressions modifying a predicate stay sentence-level (L6626-6627, L6654); (e) event-DCT relation is said to be sentence-level (L6627) but examples place it at document level; (f) the strength a modal imparts on its complement is "automatically replaced" from the lexicon (L7553), the Unsp placeholder is the only mention of conversion output; (g) no sentence-level annotation is declared redundant by the text; the only "logically falls out" statements are for temporal links (L6775-6784, L7095-7099 ff.).

## 2. Closed lists

### Coreference relations (document level, in `:coref`)
- `:same-entity` (L6300, 6354)
- `:same-event` (L6406, 6474, 6552)
- `:subset-of` (L6357, 6399, 6554, 6608)
- (prose name "same" L6300, no separate relation)

### Temporal relations (child relative to parent, L6757-6766)
- `:contained` (L6760; = "Includes" in Zhang and Xue 2018)
- `:after` (L6762)
- `:before` (L6764)
- `:overlap` (L6766)
- also seen in examples, not defined: `:includes` (L6439, 6504, 6548)
- superstructure link: `:depends-on` (L6673, 6680)
- sentence-level temporal: `:temporal` with `before`/`now` (L6627, 6655)

### Temporal metanodes (L6679)
- `ROOT` (top node), `PAST_REF`, `PRESENT_REF`, `FUTURE_REF`, `DCT` (document creation time). Variant spelling in example: `Future_Ref` (L6548). Table 13 spells "Present/Past/Future_Ref" (L6718).

### Time expression taxonomy (Table 13, L6694-6724; text L6727-6746)
Time expressions -> Locatable (Concrete: Absolute -> ROOT; Relative -> DCT or another Concrete; Vague -> Present/Past/Future_Ref) | Unlocatable (not represented).

### Modal strength values (L7226-7242, exact spellings)
`FullAff`, `PrtAff`, `NeutAff` (table typo `NeutAFf` L7228), `NeutNeg`, `PrtNeg`, `FullNeg`. Strength levels: `Full`, `Partial`, `Neutral` (L7186); coarse/flexible: `Non-neutral`, `Non-full` (L7217); polarity: `Affirmative`, `Negative` (L7220). Prose shorthand `Aff`, `Neut`, `Prt` (L7372, 7733-7735). Placeholder seen in examples but not defined: `:Unsp` (L6445, 7479, 7500, 7522). Finer-grained lattice values: only in figures (L7210, 7212), not in text.

### Modal relations and sentence-level markers
- `:modstr` (L7163), `:modpred` (L7163, 7452), `:quot` (L7165, 7559; spelled `:QUOT` L7014, `quot:` L7135), `:purpose` (L7166, 7741), `:condition` (L7166, 7801), `have-condition-91` ARG1/ARG2 (L7166), `:mode Imperative` (L7421, used but undefined here), `:experiencer` (L7913, 7923).

### Modal document-level nodes
`AUTH` (L6351 etc.), `ROOT` with `:MODAL` (L6820), `NULL_BELIEVER` (L6443), pseudo-nodes `purpose` (L7764) and `have-condition` (L7828). Conceivers = participant (person/organisation) node ids, e.g. `s1p`, `s1n` (L7141, 7621).

### Document-level container
`(sN/ sentence :temporal (...) :modal (...) :coref (...))` (L6348-6354, L6390-6399).

### English modals lexicon (Part 4-3-2, L7943-8023)

| Value | Category (as given) | Items (as given) | L |
|---|---|---|---|
| FullAff | Simple assertions | declarative sentences | 7954 |
| FullAff | Certainty | certainly, be sure, definitely, necessarily | 7956 |
| FullAff | Predictive future | will, non-intentional be going to | 7958 |
| FullAff | Factual predicates | manage to, finished | 7960 |
| PrtAff | Strong epistemic modals | must/must have, have to, expect that, deduce | 7964 |
| PrtAff | Strong epistemic adverbs/adjectives | probably/be probable that, likely/be likely that | 7967 |
| PrtAff | Strong deontic: Intention | intend, plan, intentional be going to, decide, be slated to | 7972 |
| PrtAff | Strong deontic: Obligation | imperative, deontic must, have to, should, ought to, be required to, need; order to, tell to, demand | 7975 |
| PrtAff | Strong deontic: Purpose clauses / purposive event nominals | (in order) to VERB, for EVENT.NOM | 7978 |
| NeutAff | Weak epistemic modals | may, might/might have, could have | 7983 |
| NeutAff | Weak epistemic adverbs/adjectives | maybe, possibly/be possible that | 7985 |
| NeutAff | Conditionals | done automatically in the conversion from sentence-level to document-level structure | 7988 |
| NeutAff | Hope/Fear | hope, fear, worry, dread | 7990 |
| NeutAff | Weak deontic: Desire | want, prefer, would like to | 7994 |
| NeutAff | Weak deontic: Permission | let, permit, allow | 7996 |
| NeutNeg | Doubt | doubt, call into question, be dubious that, be skeptical that | 8000 |
| NeutNeg | Negation combination | combination of (some) NeutAff lexical items with negation | 8003 |
| PrtNeg | Strong negative deontics | forbid, ban, disallow | 8007 |
| PrtNeg | Negative imperatives | (none listed) | 8009 |
| PrtNeg | Negation combination | combination of (some) PrtAff lexical items with negation | 8011 |
| FullNeg | Negation | not, never, no + noun phrase | 8015 |
| FullNeg | Negative CTPs entailing non-occurrence | deny, prevent, prohibit, block, cease, it is impossible that, avoid | 8018 |
| FullNeg | Counterfactuals | (none listed) | 8021 |
| FullNeg | Wishes | wish | 8023 |

Lexicon preamble (L7945-7950): "certaintly not an exhaustive list"; "the modal strength value characterizes the dependency link between the modal predicate node and its child event".

## 3. Contradictions, ambiguities and gaps

G1. Name of identity relation. L6300 "we label such relations as *same*" and the very same paragraph "`:same-entity` relation". Resolve: `:same-entity`.

G2. `:subset-of` direction (entities). L6357 "`p2` is annotated with a `:subset-of` relation to the `p3` node" (he -> we) but example L6399 `(p :subset-of p2)` with he = p, we = p2; id numbering differs; variable `p` is reused for two nodes (L6364, L6365).

G3. `:subset-of` direction (events). L6554 "both the `s1a2` node and the `s1a3` node are annotated with a `:subset-of` relation to `s2a`" vs L6608-6609 `(s2a :subset-of s1a2) (s2a :subset-of s1a3)`. Also in 4-1-2 (3a) the doc-level temporal says `(DCT :before a2)` using sentence-level ids without sentence prefix (L6580) and L6606 `(s2p :PrtAff s2a)` refers to s2p, which is not a node of the shown graph (the sentence has no agent).

G4. :contained vs :includes. L6760 defines `:contained` ("called 'Includes' in Zhang and Xue 2018") but L6439 `(PAST_REF :includes s1c)`, L6504, L6548 `(Future_Ref :includes s2u)` use `:includes`.

G5. Tuple order never stated. L6757 "labels characterize the relation from child to parent". All examples read `(PARENT :rel CHILD)`: e.g. L6916 `(s1s :overlap s1k)`, `want ... cook` L6937 `(s1w :after s1c)` (cook after want), L7089 `(rain :after grow)`. A literal reading of `(rain :after grow)` is the reverse of the intended causal order. Needs explicit statement. Same issue for modal tuples (L7141).

G6. Event-event only-when-clear vs every event gets one. L6663 "Event-event relations are annotated only when the temporal relations are clearly supported by morpho-syntactic clues or when there is a clear temporal sequence can be inferred" vs L6771 "All events need to receive at least one temporal annotation".

G7. Where event-DCT is annotated. L6627 sentence level `:temporal (b2/before :op (n/now))` (shown at L6655) vs all document-level examples with DCT/tense-metanode tuples (L6349, L6391, L6822, L7139). Never said whether the sentence-level form is converted, dropped or duplicated.

G8. Tense linking is underdetermined; examples disagree for the same tense:
- past: `(PAST_REF :contained s1s)` L7035, L7139, L7518, L7586; `(PAST_REF :includes s1c)` L6439; `(DCT :before s3d)` L6349; `(DCT :before a2)` L6580.
- present: `(DCT :overlap s1p)` L6391, L6441, L7475, L7496, L7543; `(PRESENT_REF :contained s1W)` L6936, L6962, L6986.
- future: `(DCT :after s1f)` L7827, L7850, L7874; `(Future_Ref :includes s2u)` L6548; no future metanode example otherwise.
Step 5 (L6800) says "the appropriate tense metanode" and step 1-3 never mention DCT as a parent for events, although Table 13 (L6713) lets only time expressions depend on DCT.

G9. Broken node references in examples (cannot be used as tests unmodified): `(s1m :contained s1l)` where s1m is a Monday node inside date-entity (L7519); `(s1a :contained s1v)` L7618 (afternoon) and `(AUTH :FullAff s1n)` (newspaper); `(s1e :before s1a)` L7037 (should be s1a2); `s1c` for want-cook (L6937, L6963) vs node s1r (read) in wish; `s1c` in L7877 where node is s1w; `s1W` capital L6936; `(s1d :after :s1f)` colon L7761; `(PAST_REF :contained s1d)` ok. Whether timex node ids are the date-entity or its inner node is not defined.

G10. Purpose modal edge. L7166 "events in purpose clauses are daughters of events in the main clause" vs examples `(s1p :PrtAff purpose)` where s1p is the participant "They" (L7764, L7787) and a pseudo-node `purpose` not in the sentence graph. Lexicon (L7978) gives PrtAff to purpose clauses; L7791-7795 says modstr does not capture the purpose stance; the edge carrying it is the PrtAff before `purpose`.

G11. Conditionals: three descriptions. L7166: protasis embedded under apodosis with `:condition`, OR both as ARG1/ARG2 of `have-condition-91`. L7988: conditionals are NeutAff, converted automatically. Examples L7828-7830: pseudo-node `have-condition` with (AUTH :NeutAff have-condition) and children carrying their own modstr, apodosis modstr included (:NeutAff for "maybe I'll cook", L7853). Which of ARG1/ARG2 is the protasis is not stated. Example (1c) L7877 `(have-condition :FullAff s1c)` for node w while the sentence-level apodosis is `watch-01` with FullAff.

G12. "Events under modals have no :modstr": L7167-7168 says events with `:mod` relations; L7174 says `:modpred`; L7386 mentions "modals identified as their own event"; no criterion is given for "own event" vs grammaticalised modal. Example see+knock (L6903-6910, `:modpred s1s`, no modstr on knock) vs I saw Mary feed (L7346-7356, modstr FullAff on feed, no :modpred). Both are perception-verb complements.

G13. Reporting examples with doc-level contradictions: (1d) L7695 `(AUTH :FullNeg s1s)` and (1e) L7721 `(AUTH :FullNeg s1s)` while sentence-level say-01 has `:modstr FullAff` (L7691, L7717) and text L7732-7733 says author is certain, `Aff`. (1c) L7669-7670 `(AUTH :FullNeg s1p)` gives the conceiver a negative edge, the pattern of (1b) (L7645). The sentence-level graphs in (1)-(1e) also have `:modstr FullAff` on go/say in places that disagree with the quantifier: (1b) L7637 go FullAff, say NeutAff (consistent with doc level L7644-7646).

G14. Two different modal patterns for CTP vs report: report examples have (AUTH :V CTPevent) AND (AUTH :V conceiver) (L7588-7589); modal-CTP examples have only (AUTH :V conceiver) and (conceiver :V CTP) (L7477-7478) and no AUTH->CTP edge; 4-3 (1) (L7141-7143) lists (AUTH s1p), (AUTH s1s), (s1p :PrtAff s1a) like reports.

G15. `:Unsp` is used (L6445, 7479, 7500, 7522) and explained only by L7553 ("unspecified link ... will then automatically replace") but not in the value list (L7226-7242). Lexicon values for complements (want NeutAff L7907) conflict with the Stage-0 examples only if the examples are meant to be final; example (1c) decide/Unsp vs lexicon decide PrtAff (L7972).

G16. Lexicon gaps. Absent: can, could (alone), would, shall, think, believe, say, see (perception), believe (example L6426-6445 uses it with `:Unsp`), questions/interrogatives, hypothetical/subjunctive non-counterfactual, "some" items in the negation combinations (L8003, L8011), "should" as epistemic. Same item in two classes: must/have to (PrtAff in both, no conflict in value), be going to (FullAff non-intentional L7958 vs PrtAff intentional L7972: S).

G17. Perception/evidence: L7337 says direct evidence = Full, hearsay/inferred = Partial; the lexicon (L7952-8023) does not list evidentials (apparently, seems, reportedly). Gap.

G18. Part-of coreference scope. L6300 pronouns only; relation set is 3 relations; not covered: non-pronoun noun phrase coreference, bridging/part-whole, generic reference, cataphora, split antecedents beyond :subset-of, relation of event mentions to the identity-91 graphs (L6306 `identity-91`, "Pope is ..." is an identity at sentence level and also coref across sentences).

G19. Syntax of document-level graph is nowhere specified: single tuple unparenthesised (L6354, L6609, L6506, L6604), unbalanced parentheses (L6349-6353, L7478-7480), `:coref(`/`:temporal(` without space, `(s1/ sentence` vs `(s/ sentence`, `quot: s` and `modstr: Aff` (L7135-7137) in old syntax, `:QUOT` (L7014), a sentence-level `:wiki` field (project drops :wiki), duplicate variables (L6525 `g`, L6364 `p`), misplaced closing parentheses (L6575-6577, L6655-6656). Examples are therefore not machine-valid as they stand.

G20. "line" undefined for steps 1-2 (L6773-6786); also "good parent" criterion c "clear temporal relation" (L6796) is undefined; "Process or finer-grained" depends on Part 3 (unverified).

G21. Temporal relation between a CTP and its complement is given only by example (see: overlap; want: after; wish: before); no predicate-to-relation list; modal lexicon (L7952-8023) lists strength only.

G22. Time-time relation. L6660-6661 say time-time relations are annotated but the only relation named is the generic `:depends-on` (L6673, L6680). No example of a superstructure node (timex node id, `(DCT :depends-on X)`), nor what the doc-level ID of a time expression is.

G23. Complement ordering vs reporting ordering. L6966 "The remaining complement(s) are then linked to other complements" vs L6995-6996 "Other reported events may be linked to each other or to the reporting predicate". Example 4-2-2-1-1 (4) shows one complement only (L6976-6987) and wrongly uses `s1c` (city).

G24. "Done automatically in the conversion": the text mentions conversion only in four places (L7113-7115, L7149-7151 conceiver, L7166 purpose/condition, L7553 and L7988 lexicon/conditional). There is no complete list of what the conversion produces, no statement that sentence-level `:modstr` is redundant with `(AUTH :modstr e)` tuples (examples still write the tuples), and no statement about temporal conversion at all.

G25. Epistemic strength definitions mix surface polarity and truth: NeutAff "event expressed positively" vs NeutNeg "negation of event expressed" (L7239-7240) while both describe 50/50 certainty; only form distinguishes them.

G26. Lattice: negative lattice and finer-grained values are only images (L7210-7212). The 6-value table typo `NeutAFf` (L7228). Spelling of coarse values with hyphen (`Non-neutral`, `Non-full`) vs camel-style labels.

G27. Variable id convention `s<N><var>` and which sentence's node holds which tuple: not stated (see D-R3, D-R10). The first Pear Story fragment uses `snt15` etc. (L6807) with ids s15g; numbering is per document.

G28. Frame-file field `:modstr of complement` (L7907) and `:experiencer` (L7913) need frame resources; PropBank frames have neither (L7899-7905 shows Arg0 "wanter"). Not derivable until a lexicon is built.

## 4. Worked examples

Note: I copy the document-level annotation EXACTLY from the cited lines (tabs shown as spaces; defects included, flagged under "defect"). Sentence-level graphs are at the cited lines. These examples contain errors (see G9, G13, G19); mark them as tests only after fixing.

E1. L6335 "He denied any wrongdoing." Same-entity. Cited sentence-level graph L6336-6346.
```
(s3/ sentence
    :temporal((DCT :before s3d)
              (s3d :before s3d2))
    :modal((AUTH :FullAff s3p))
           (s3p :FullAff s3d)
           (s3d :Unsp s3d2))
  :coref(s2p :same-entity s3p))
```
(defect: parentheses unbalanced.)

E2. L6361 "He is very possessive and controlling but he has no right to be as we are not together." Subset-of entity (L6390-6399).
```
(s/ sentence
  :temporal ((DCT :overlap s1p)
  	     (s1p :overlap s1h)
	     (s1h :overlap s1r)
	     (s1r :overlap s1h2))
  :modal ((AUTH :FullAff s1p)
  	  (AUTH :FullAff s1h)
	  (AUTH :FullNeg s1r)
	  (AUTH :FullNeg s1h2))
  :coref (p :subset-of p2))
```
(defect: ids lack sentence prefix; cf. G2.)

E3. L6449 "Abdel-Maksoud stated the confiscation will affect the Brotherhood's financial bases." Same-event with the confiscate in L6412 (L6467-6474).
```
(s2/ sentence
  :temporal ((s1c :after s2s)
  	     (s2s :after s2a))
  :modal ((AUTH :FullAff s2s)
  	  (AUTH :FullAff s2p)
	  (s2p :FullAff s2c)
	  (s2p :FullAff s2a))
  :coref (s1c :same-event s2c))
```

E4. L6482 / L6510 introduced / provided: different expressions, same event (L6546-6552).
```
(s2/ sentence
   :temporal ((DCT :overlap s2i)
   	      (Future_Ref :includes s2u))
   :modal ((AUTH :FullAff s2i)
   	   (AUTH :FullAff s2p)
	   (AUTH :FullAff s2u))
   :coref (s1i :same-event s2p))
```

E5. L6560 "1 arrest took place in the Netherlands and another in Germany." / L6587 "The arrests were ordered by anti-terrorism judge fragnoli." Subset-of events (L6603-6609).
```
 (s2/ sentence
 	:temporal (s2a :before s2o)
	:modal ((AUTH :FullAff s2o)
		(AUTH :FullAff s2p)
		(s2p :PrtAff s2a))
  	:coref ((s2a :subset-of s1a2)
		(s2a :subset-of s1a3)))
```
(defect: direction contradicts text L6554, G3.)

E6. L6412 "El-Shater and Malek's property was confiscated and is believed to be worth millions of dollars." Agentless believe (L6438-6445).
```
(s1/ sentence
  :temporal ((PAST_REF :includes s1c)
  	     (DCT :overlap s1b)
	     (s1b :overlap s1w))
  :modal ((AUTH :FullAff s1c)
  	  (AUTH :FullAff NULL_BELIEVER)
	  (NULL_BELIEVER :FullAff s1b)
	  (s1b :Unsp s1w)))
```

E7. L6807-6874 Pear Story narrative, temporal chain; first event to tense metanode, then parent by procedure. The doc-level parts:
```
snt15  (s15s0 / sentence
  :modal ((ROOT :MODAL AUTH)
         (AUTH :FullAff s15g))
  :temporal ((PAST_REF :contained s15g)))
snt16  (s16s0 / sentence
  :modal ((ROOT :MODAL AUTH)
          (AUTH :FullAff s16d))
  :temporal ((s15g :after s16d)))
snt17  (s17s0 / sentence
  :modal ((ROOT :MODAL AUTH)
          (AUTH :FullAff s17h))
  :temporal ((s16d :overlap s17h)))
snt18  (s18s0 / sentence
  :modal ((ROOT :MODAL AUTH)
         (AUTH :FullAff s18d))
  :temporal ((s16d :after s18d)))
```
(L6819-6874; the "snt" prefixes are mine to mark each block; original has the sentence text there. snt18 skips the State s17h; text L6880.)

E8. L6898 "I saw him knock on the door." CTP, overlap (L6914-6916).
```
(s/ sentence
	:temporal ((PAST_REF :contained s1s)
		 (s1s :overlap s1k)))
```

E9. L6922 "I want to cook dinner." CTP, after (L6935-6937).
```
(s/ sentence
	:temporal ((PRESENT_REF :contained s1W)
		 (s1w :after s1c)))
```
(defect: s1W / s1c.)

E10. L6945 "I wish she had read the book." CTP, before (L6961-6963).
```
(s/ sentence
	:temporal ((PRESENT_REF :contained s1W)
		 (s1w :before s1c)))
```
(defect: complement node is s1r.)

E11. L7004 "Magdalena said she arrived home, ate dinner, and will meet us at the theater." Ordered reported events (L7034-7038).
```
(s/ sentence
	:temporal ((PAST_REF :contained s1s)
		 (s1s :before s1e)
		 (s1e :before s1a)
		(s1s :after s1m)))
```
(defect: s1a should be s1a2.)

E12. L7051 "He went home (in order) to wash the dishes." Purpose is :after (L7065-7067).
```
(s/ sentence
	:temporal ((PAST_REF :contained s1g)
		 (s1g :after s1w)))
```

E13. L7128 "Martin said that the package has probably already arrived." (L7138-7143).
```
(s/ sentence
	:temporal ((PAST_REF :contained s1s)
		   (s1s :before s1a))
	:modal ((AUTH :FullAff s1p)
		(AUTH :FullAff s1s)
		(s1p :PrtAff s1a)))
```

E14. L7269-7331 modstr values (sentence-level only): "The dog barked last night." FullAff; "The dog probably barked last night." PrtAff; "The dog may have barked last night." NeutAff; "The dog may not have barked last night." NeutNeg; "The dog probably didn't bark last night." PrtNeg; "The dog didn't bark last night." FullNeg (each `:aspect Endeavor`, L7270-7331).

E15. L7345 "(I saw) Mary feed the cat." feed FullAff (L7356); L7362 "Mary must have fed the cat." feed PrtAff (L7369).

E16. L7394 "I will go to Santa Fe." FullAff (L7405); L7409 "You must go to Santa Fe." PrtAff + `:mode Imperative` (L7420-7421); L7426 "You can go to Santa Fe." NeutAff (L7437).

E17. L7460 "Mary wants to visit France." (L7474-7479).
```
(s/ sentence
	:temporal ((DCT :overlap s1w)
		   (s1w :after s1v))
	:modal ((AUTH :FullAff s1p)
		(s1p :FullAff s1w)
		(s1w :Unsp s1v))
```

E18. L7483 "Rob thinks the dog escaped through the fence." (L7495-7500).
```
(s/ sentence
	:temporal ((DCT :overlap s1t)
		   (s1t :before s1e))
	:modal ((AUTH :FullAff s1p)
		(s1p :FullAff s1t)
		(s1t :Unsp s1e)))
```

E19. L7504 "They probably decided to leave on Monday." (L7517-7522).
```
(s/ sentence
	:temporal ((PAST_REF :contained s1d)
		   (s1m :contained s1l))
	:modal ((AUTH :PrtAff s1p)
		(s1p :FullAff s1d)
		(s1d :Unsp s1l)))
```

E20. L7526 "His parents forbid him from smoking." (L7542-7547).
```
(s/ sentence
	:temporal ((DCT :overlap s1f)
		   (s1f :overlap s1s))
	:modal ((AUTH :FullAff s1p)
		(s1p :FullAff s1f)
		(s1f :Unsp s1s)))
```

E21. Report family, "Mary said that she went to Santa Fe." (L7585-7590); "Mary might have said that she went to Santa Fe." (L7641-7646); "Mary didn't say that she went to Santa Fe." (L7666-7671):
```
(s/ sentence
	:temporal ((PAST_REF :contained s1s)
		   (s1s :before s1g))
	:modal ((AUTH :FullAff s1s)
		(AUTH :FullAff s1p)
		(s1p :FullAff s1g)))
```
```
	:modal ((AUTH :NeutAff s1s)
		(AUTH :NeutAff s1p)
		(s1p :FullAff s1g))) 
```
```
	:modal ((AUTH :FullNeg s1s)
		(AUTH :FullNeg s1p)
		(s1p :FullAff s1g))) 
```

E22. L7675 "Mary said that John might have gone to Santa Fe." (L7692-7697) and L7701 "Mary said that John probably didn't go to Santa Fe." (L7718-7723):
```
	:modal ((AUTH :FullNeg s1s)
		(AUTH :NeutAff s1p)
		(s1p :NeutAff s1g))) 
```
```
	:modal ((AUTH :FullNeg s1s)
		(AUTH :PrtNeg s1p)
		(s1p :PrtNeg s1g)))  
```
(defect: AUTH :FullNeg s1s contradicts sentence-level FullAff and L7732; G13.)

E23. L7745 "They dropped water in order to fight the fire." (L7759-7765) and L7769 "He walked quickly in order to not arrive late." (L7782-7788):
```
(s/ sentence
	:temporal ((PAST_REF :contained s1d)
		   (s1d :after :s1f))
	:modal ((AUTH :FullAff s1d)
		(AUTH :FullAff s1p)
		(s1p :PrtAff purpose)
		(purpose :FullAff s1f)))
```
```
(s/ sentence
	:temporal ((PAST_REF :contained s1w)
		   (s1w :after s1a))
	:modal ((AUTH :FullAff s1w)
		(AUTH :FullAff s1p)
		(s1p :PrtAff purpose)
		(purpose :FullNeg s1a)))
```

E24. L7810 "If she's hungry, I'll feed her dinner." (L7825-7830); L7834 "If she's hungry, maybe I'll cook pasta." (L7848-7853); L7857 "If she isn't hungry, we'll just watch a movie." (L7872-7877):
```
(s/ sentence
	:temporal ((DCT :overlap s1h)
		   (DCT :after s1f))
	:modal ((AUTH :NeutAff have-condition)
		(have-condition :FullAff s1h)
		(have-condition :FullAff s1f)))
```
```
	:modal ((AUTH :NeutAff have-condition)
		(have-condition :FullAff s1h)
		(have-condition :NeutAff s1c)))
```
```
	:modal ((AUTH :NeutAff have-condition)
		(have-condition :FullNeg s1h)
		(have-condition :FullAff s1c))) 
```
(defect: last tuple uses s1c, node is s1w.)

E25. Causal chain, text only: "the crops grew well because it rained enough" -> `(rain :after grow)` (L7088-7090); "the opening of the food can prompted my cat to meow" -> `(open :after prompt)` and `(prompt :after meow)` (L7094-7096). Shorthand with event words, not node ids.
