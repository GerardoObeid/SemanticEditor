# Rule register B: Part 3-2 "UMR relations" (lines 2633-5237 of umr_guidelines_0.9.md)

Coverage: read in full except (a) Stage 0 (2725-3750), read fully but filtered for English relevance, and (b) the Table 12 verb table (3957-4858), where only lines 3957-4002 and the tail (4835-4858) were read. Table 12 rows in between are NOT read (unverified). All line numbers refer to the official markdown file. "S0" = Stage 0, "S1" = Stage 1. Examples in the official text are full of typos; where a rule is derived from an example only, that is stated.

## 1. Rules

| id | lines | rule | kind | checkable | example | issue | suggestion |
|---|---|---|---|---|---|---|---|
| B-R1 | 2637-2639 | Every entity or event identified as a participant must be linked to the event it depends on by exactly one participant-role label. | structure | S | "annotated with a participant role label" (2638) | incomplete: "identified as a participant" not defined here (participant vs circumstantial vs modifier) | clarify: define participant vs non-participant by an explicit relation table |
| B-R2 | 2639-2657 | Use the PropBank frame inventory (S1) when a frame file exists for the language; use general roles (S0) only when it does not. English has PropBank, so English is S1. | scope | F | "Following AMR, UMR uses PropBank frame files" (2652) | none | adopt |
| B-R3 | 2652-2654 | Lexicalized participants take the numbered ARGn roles defined by the frame of the predicate. | vocabulary | F | ":ARG0 (p/ person" (3774) | none | adopt |
| B-R4 | 2659-2721 | Reflect semantic valency alternations (different real-world event) in the roles; do not reflect pragmatic ones (same event, different packaging). | convention | S | "pragmatic alternations are not reflected in the UMR" (2715) | ambiguous: no test given for "same real-world event"; only examples (reciprocal vs passive) | clarify: list the English alternations explicitly (passive, anticausative, dative shift = same; causative, reciprocal, reflexive = different) |
| B-R5 | 2715-2719 | Active and passive (and other pragmatic alternations) get the same role assignment: the underlying agent keeps the agent role, the patient keeps the patient role. | convention | T | "(3a) and (3b) would be the same" (2719) | none for English; only Balinese example | adopt |
| B-R6 | 2727-2732 | S0 uses the closed list of general non-lexicalized roles in Table 9 (23 labels incl. :other-role). Not for English S1 except as noted. | scope | F | Table 9 (2736-2760) | incomplete: text never says which Table 9 roles remain available in S1 | clarify: state per role whether it is allowed in S1 |
| B-R7 | 2765 | Annotate temporal circumstantials of events with :temporal; use :time only as a child of date-entity for clock hours and minutes. | vocabulary | F | "UMR uses :temporal ... while :time is only used as a daughter of date-entity" (2765) | contradicts: Table 9 defines :temporal as "event that has a temporal relation" (2758), while 2765 uses it for temporal circumstantials generally; Part 3-2-2-3 "Circumstantial temporals" (4989) never mentions :temporal | clarify: define the exact daughter types allowed under :temporal (events, date-entity, temporal-quantity) |
| B-R8 | 2765, 4870 | :time is restricted to date-entity parents. | structure | F | ":time 15:30" (4893) | none | adopt (machine-checkable) |
| B-R9 | 2813-2815 | Choose the central-event roles by the semantic class of the event (Table 10 middle column): state/change-of-state, motion/location, transfer, experiential. | procedure | S | Table 10 (2769-2807) | ambiguous: classes are not defined/enumerated, no decision procedure for events outside the 4 classes (e.g. communication is mentioned only as transfer) | clarify: map each class to frame-role patterns |
| B-R10 | 2816-2818 | :undergoer occurs only with change-of-state events (broadly: creation, contact); marks the entity that changes, is hit, or is created. | vocabulary | S | "The enemy sank the ship" (2840-2847) | ambiguous: "construed broadly to include creation and contact" is open-ended | S0 only; drop for English S1 (use ARG1) |
| B-R11 | 2822-2824 | :material occurs only with creation events and marks raw material. | vocabulary | S | "She built a house out of wood" (2852-2861) | contradicts: example 1a "The ice cube melted" uses :material (2833) with a non-creation event (melt) and as modifier of the undergoer, not of the event | S0 only; clarify |
| B-R12 | 2876-2881 | :experiencer / :stimulus occur only with experiential events; :experiencer is the mental-level entity attending to, reacting to or passively experiencing the :stimulus. | vocabulary | S | "The cat startled me" (2897-2905) | none | S0 only |
| B-R13 | 2907-2926 | :start, :goal, :source occur only with motion events; :place is static location (and also occurs with non-motion events); :theme is the entity that moves unless motion is volitional. | vocabulary | S | "She walked home from the store." (2932-2940) | ambiguous: "unless the motion is volitional" implies :actor then, but the actor/theme choice for volitional mover is not stated; 5a also uses :goal for "home" with an :actor mover | S0 only; clarify |
| B-R14 | 2993-2999 | In transfer (and metaphorical transfer such as communication) events, initiator = :actor, transferred = :theme, receiver = :recipient. | vocabulary | S | "He gave the cat some wet food" (3009) | none | S0 only |
| B-R15 | 3000-3003 | For transfer of possession, the original possessor is annotated :affectee. | vocabulary | S | "as in (6d)" (3003) | contradicts: example (6d) "She stole the information from a competitor" annotates the possessor as :source (3065); Table 9 gives "stole a watch from the CEO" as :affectee (2753) | S0 only; modify: choose one |
| B-R16 | 3071-3079 | :actor is the volitional single participant of an "active" one-participant event; :undergoer is the single participant of an "inactive" one. | vocabulary | S | "He winked" (3114) | ambiguous: activity ordering is cline-based (3963-3973) | S0 only |
| B-R17 | 3080-3082 | :actor also marks the animate initiator of a transitive action. | vocabulary | S | "The enemy sank the ship" (2840) | overlaps with :causer/:force/:cause definitions | S0 only |
| B-R18 | 3084-3094 | Annotate :companion only when the accompanying participant is expressed separately from the :actor; plural or conjoined actors are a single :actor. | structure | T | "Jane and Chris wrote the paper" with :actor (a/ and ...) (3149-3159) | ambiguous: with / and (comitative vs conjunction) decided only by "expressed separately"; for English S1 the corresponding ARG0 vs :companion is not shown | clarify: define for English "with"-phrases |
| B-R19 | 3096-3101 | :instrument marks an entity manipulated by an external cause role; the manipulator may be absent. | vocabulary | S | "The knife sliced through the bread" (3177-3184) | none | adopt |
| B-R20 | 3103-3105 | :force marks inanimate physical entities that initiate an action or cause a change. | vocabulary | S | "The storm damaged the power lines" (3188-3196) | overlaps with :cause (2754) | clarify: :force vs :cause |
| B-R21 | 3106-3107 | :causer marks the external initiator in some causative constructions. | vocabulary | S | "the mother made her child eat" (2743) | incomplete: "some" causatives; pointer to "4.1.2" (3107) outside range | clarify |
| B-R22 | 3198-3200 | :other-role is a placeholder to use when unsure of the participant role. | vocabulary | S | "other-role" (2760) | contradicts: 5234 says :other-role is for concepts with "no defined procedure of annotating it", not for role uncertainty | modify: pick one use; for machine checking restrict to a named fallback |
| B-R23 | 3202-3204 | At S0 implicit participants need not be annotated (may be if certain). | procedure | T | "They loaded the boxes" (3208) | none | S0 only; drop for English |
| B-R24 | 3223-3226 | Non-verbal clause predicates use their own lexicalized frames at every stage, including S0 and S1. | scope | F | Table 8 (3229-3317) | none | adopt |
| B-R25 | 3238-3317 | Non-verbal predicates and their roles are exactly Table 8: have-91 (possessor, possessum); belong-91 (possessum, possessor); exist-91 (location, theme); have-place-91 (theme, location); have-mod-91 (theme, property); have-role-91 (theme, reference point, object category arg1, arg2); have-org-role-92 (theme, organization, title of role, job description); have-rel-role-92 (theme, relative, theme's role, relative's role, relationship basis); identity-91 (theme, equated referent). | vocabulary | F | Table 8 | ambiguous: table says "Argument structure ... ARG1..ARG5" but examples skip numbers (have-role-91 uses ARG1 and ARG3, 3404-3406) | adopt as closed list with explicit ARGn mapping |
| B-R26 | 3323-3324 | In languages using predicativization, the predicativized argument is the highest-numbered argument role. | structure | S | "always the argument role with the highest number" (3323) | not applicable to English; unclear meaning | drop for English |
| B-R27 | 3349-3359 | Predicative possession "X is Y's" uses belong-91 with ARG1 possessum, ARG2 possessor. | structure | S | (b/ belong-91 :ARG1 (d/ dog) :ARG2 (p/ person :ARG0-of (t / teach-01)) (3351-3356) | ambiguous: how to choose have-91 vs belong-91 vs :poss for "John has a car" is not stated for English (have-91 example is Kukama, 3338) | clarify |
| B-R28 | 3362-3371 | Thetic location "On the rock was a symbol" uses exist-91 with ARG1 = location and ARG2 = theme. | structure | S | (e/ exist-91 :ARG1 (r/ rock) :ARG2 (s/ symbol)) (3364-3369) | ambiguous: "there is a X" vs "X is in Y" (have-place-91) decided only by topic structure (thetic vs predicative) | clarify: give a test |
| B-R29 | 3389-3395 | Property predication "The cat is black" uses have-mod-91 with ARG1 theme, ARG2 property. | structure | S | (h/ have-mod-91 :ARG1 (c/ cat) :ARG2 (b/ black)) (3390-3395) | ambiguous: relation to :mod and to adjective frames; no rule when property word has a frame | clarify |
| B-R30 | 3410-3421 | "She is the winner" is annotated identity-91 with ARG1 theme, ARG2 the equated referent. | structure | S | (i/ identity-91 ...) (3413-3420) | ambiguous: Table 8 also lists have-role-91 under Object Predication ("She is a teacher"); no criterion between have-role-91 and identity-91 (example label is "Object Equational", 3410) | clarify: definite vs indefinite predicate nominals |
| B-R31 | 3427-3428 | Pragmatic alternations (passive, anticausative, antipassive, valency-rearranging applicative) get the same roles as the basic construction. | convention | T | "agentless passives and anticausatives may have the same participant role annotation at Stage 0" (3427) | none | adopt |
| B-R32 | 3459-3468 | For causatives of transitives: causer = :causer, causee = :actor, remaining participants unchanged (S0). | structure | T | "nai ... :causer ... :actor (c/ churan)" (3475-3483) | not English: English analytic "make X eat" has no frame in the text | clarify for English: which frame/role |
| B-R33 | 3486-3488 | Transfer-type causatives (giving, sending, mental transfer incl. showing, communication) use :actor/:theme/:recipient, not :causer. | convention | S | "show" (3512-3520) | none | adopt |
| B-R34 | 3523-3525 | Causative of ditransitive: causer :causer, causee :actor, others unchanged. | structure | T | (3534-3552) | not English | S0 only |
| B-R35 | 3555-3558, 3597-3598 | Causative of inactive intransitive: causer :actor, the single participant keeps :undergoer; anticausative has one :undergoer, causative has :actor + :undergoer. | structure | S | "Thangte broke my shoelace" (3584-3594) | contradicts: Table 11 row says causatives of inactive intransitives get ":actor, :theme" (3740) | S0 only; clarify |
| B-R36 | 3600-3602 | Causative of active intransitive: causer :causer, causee keeps :actor. | structure | S | "Parte made Cinte laugh" (3622-3628) | none | S0 only |
| B-R37 | 3631-3694 | Valency-rearranging applicatives keep the same roles; benefactive is :affectee whether oblique or core. Valency-increasing applicatives: the added participant gets its appropriate role. | convention | S | "for the dog" :affectee (2753) | none | S0 only; for English use frame roles |
| B-R38 | 3697-3697, 3706-3725 | Reflexives and reciprocals: one participant node carrying both roles (reentrant variable). | structure | F | ":actor (p/ person ...) :undergoer p" (3707-3710) | incomplete: English S1 form not shown; which numbered roles to pair, how "each other" vs "himself" differ, not given. For S1 ARG0+ARG1 on same node is inferred only (unverified) | clarify |
| B-R39 | 3732-3745 | Table 11 summarizes valency treatment; every overt participant is annotated. | scope | S | Table 11 (3732-3744) | contradicts: "Step 1" (3728) vs "Stage 0"; row 3740 (see B-R35) | modify: fix table |
| B-R40 | 3753-3758 | In S1 each event predicate is linked to its frame file and participants get the frame's lexicalized roles. | structure | F | "predicate: tease-02 ... ARG0: teaser" (3761-3766) | incomplete: no procedure for choosing among senses (-01, -02) | clarify: sense selection rule |
| B-R41 | 3773-3782 | Participant roles for an event take the frame's ARGn labels; ARGn nodes can be re-entered (:poss b). | structure | F | (t/ tease-02 :ARG0 ... :ARG2 (h/ hat :poss b)) (3773-3782) | none | adopt |
| B-R42 | 3785-3787 | At S1 implicit participants must be annotated with their semantic role. | structure | T | "implicit participants are annotated for their semantic role at Stage 1" (3785) | incomplete: no rule for which implicit participants (all frame roles? only contextually clear ones? which concept: thing/person?) ; contradicts S0 optionality, so English must annotate | clarify: restrict to roles recoverable from the sentence; define default concepts |
| B-R43 | 3807, 3818-3820 | An unexpressed participant is created as a generic node, e.g. (s2t/ thing), and linked by coreference at document level. | structure | T | ":ARG1 (s2t/ thing)" (3807) | contradicts: prose calls the truck "the goal participant" (3818) but the example puts it at ARG1 and the box at ARG2 (3807-3808) | clarify (verify against frame load-01, unverified) |
| B-R44 | 3812-3815 | The multi-sentence example contains a sentence node `(s2/ sentence :temporal ... :modal ... :coref ...)` outside the sentence's event graph. | scope | F | "(s2/ sentence" (3812) | document-level content inside a sentence-level example | drop from sentence-level parser scope |
| B-R45 | 3827-3832 | Valency-changing predicates in S1 are handled like other predicates: match the frame, use numbered args. | convention | S | (3827-3832) | incomplete: what to do for English predicates with no frame is not stated | clarify |
| B-R46 | 3839-3840 | Use inverse participant roles (:ARGn-of) to embed an event under the participant it modifies (relative clauses, participles), keeping a single-rooted graph. | structure | F | ":ARG1-of (s2/ see-01" (3851) | none | adopt |
| B-R47 | 3839 | Participant nominalizations (runner) are annotated as `(p/ person :ARG0-of (r/ run-02))`, not as an ad-hoc concept `runner`. | convention | S | ":ARG0-of (r/ run-02)" (3887) | ambiguous: no list of which nouns decompose; "teacher" (3356) does, "French song" -> thing :ARG1-of sing-01 (4980) | clarify |
| B-R48 | 3839, 3864-3880 | Embedded interrogatives ("whether") use `truth-value` with :Polarity-of embedding the clause. | structure | S | ":ARG1 (t/ truth-value :Polarity-of (b/ buy-01 ..." (3869-3870) | ambiguous: capitalised :Polarity-of; relation absent from other lists; embedded clause gets :modstr NeutAff (3877); wh-questions not covered | clarify |
| B-R49 | 3839-3840 | An event node reached by an inverse role still takes its own full argument structure and attributes. | structure | F | ":aspect State :modstr FullAff" inside see-01 (3855-3856) | none | adopt |
| B-R50 | 3895 | S0 has inverse general roles for every Table 9 role (:Actor-of, :Undergoer-of, :Stimulus-of ...). | vocabulary | F | ":Stimulus-of (s2/ see-01" (3906) | ambiguous: capitalised (:Stimulus-of) vs lowercase base role (:stimulus) and :ARG1-of | S0 only; drop |
| B-R51 | 3917-3920 | Kinship and organizational-role noun phrases are a `(p/ person)` node with an inverse role to have-role-91 or its specialisations. | structure | S | ":ARG1-of (h/ have-rel-role-92" (3929) | ambiguous: general have-role-91 vs "more specific ... frequently encountered" (3919) has no criterion | clarify: criterion by noun type |
| B-R52 | 3929-3931, 3239-3307 | For have-rel-role-92: ARG1 = the person node (via inverse), ARG2 = the relative (reused variable), ARG3 = theme's role concept. | structure | F | ":ARG2 p :ARG3 (f/ father)" (3930-3931) | none | adopt |
| B-R53 | 3943-3951 | For have-org-role-92: ARG2 = organization, ARG3 = title (Table 8). | structure | F | ":ARG2 (a/ academic_organization" (3944) | contradicts: example uses :ARG2 twice, including for the title "president" (3951), against Table 8 (title = ARG3, 3298) and example also has an unclosed quote (3946) | modify: use :ARG3 for title |
| B-R54 | 3957-3973 | The single participant of a monovalent event is :actor if controlled, :undergoer otherwise; controlled activities, position events, inherent properties and controlled bodily actions (laugh) are :actor; the rest (cry, change of state, transitory property, uncontrolled activity) :undergoer. | convention | S | "Controlled activities (ex: run)" (3965) | ambiguous: cline; inherent properties listed as active though property predication uses have-mod-91 for English (3390) | S0 only |
| B-R55 | 3975, 3957 | Table 12 (ValPaL 89 verb meanings) is a reference, not a rule set. | scope | S | "Annotators may use Table 12 as a reference point" (3975) | unverified: rows 4003-4834 not read | drop for English (S0 roles) |
| B-R56 | 4864 | Non-participant relations (NP-internal relations, some predicate modifiers, computational relations) are mostly inherited from AMR. | scope | F | (4864) | incomplete: "some changes" not listed | clarify |
| B-R57 | 4870 | Canonical-form date/time entities use only these relations: :calendar, :century, :day, :dayperiod, :decade, :era, :month, :quarter, :season, :time, :timezone, :weekday, :year, :year2. | vocabulary | F | "(d/ date-entity :year 2021 :month 3 :day 23)" (4877-4880) | incomplete: value formats not given for :calendar, :dayperiod, :decade, :era, :quarter, :season, :year2; meaning of :year2 not stated | clarify: give value domain per relation |
| B-R58 | 4877-4894 | The parent of these relations is a `date-entity` concept; integers for year/month/day, a concept for weekday (Friday) and time zone (MST), a literal hh:mm (24-hour) for :time. | structure | F | ":time 15:30" (4893) | incomplete: mapping "Albuquerque time" -> MST is an inference (unverified) | clarify |
| B-R59 | 4900-4900 | Anchoring modifiers (ownership, part-whole) use :poss and :part with the possessum/part as parent and the possessor/whole as child. | structure | S | "(c/ car :poss (p/ person ..." (4908-4910) | ambiguous: guitar strings: part parent = string, whole = guitar (4916-4917) fine, but how to tell :part from :mod ("guitar strings" could be :mod) | clarify |
| B-R60 | 4900 | Kinship is annotated with have-rel-role-92 even when not predicated; not with :poss. | structure | S | (4900) | contradicts: S0 example uses :poss for a person-owner of shoelace (3571) (not kinship), no contradiction found; "my friend" (non-kin) is not covered | clarify: friend/colleague |
| B-R61 | 4900-4911 | :poss child of a car, shirt, etc. is a person node or named person; the parent keeps its own :ref-number. | structure | F | ":ref-number Singular" (4911) | incomplete: attribute rules in Part 3-3 (outside range) | clarify |
| B-R62 | 4920-4921 | :mod is the coarse relation for typifying modifiers (subcategorizing), also for demonstratives and property concepts without frame files. | vocabulary | S | "(m/ magazine :mod (w/ woman)" (4928-4930) | ambiguous: :mod vs :poss decided by "specific identifiable instance" vs "subclass" (4921); "inherits ... from UMR" is a typo for AMR | clarify |
| B-R63 | 4921 | Property concept modifiers use :mod only if they have no frame file; otherwise use the frame (not stated how). | vocabulary | S | "my quirky shirts :mod (q/ quirky)" (4949) | incomplete: what happens when an adjective has a frame (e.g. "broken") is not stated | clarify |
| B-R64 | 4921, 4939 | Demonstratives are a :mod child with a demonstrative concept (these). | vocabulary | F | ":mod (t/ these)" (4939) | incomplete: concept inventory (this/that/those?) and its relation to :ref-number not given | clarify |
| B-R65 | 4921-4959 | :age takes a temporal-quantity with :quant and :unit. | structure | F | ":age (t/ temporal-quantity :quant 30 :unit (y/ year))" (4956-4958) | none | adopt |
| B-R66 | 4921, 4966 | :group marks membership of a group; the parent is the group noun and the child the members. | structure | S | "(s/ swarm :group (b/ bee" (4966-4967) | ambiguous: direction (group as parent) | clarify |
| B-R67 | 4921, 4973 | :topic marks what a referent is about. | vocabulary | S | "(i/ information :topic (c/ case))" (4973-4974) | none | adopt |
| B-R68 | 4921, 4982 | :medium marks channels of communication such as languages. | vocabulary | S | ":medium (l/ language ...)" (4982) | none | adopt |
| B-R69 | 4991 | :direction annotates cardinal directions (child is the direction concept); :path annotates extended spatial paths. | vocabulary | S | ":direction (w/ west)" (5002); ":path (t/ tunnel)" (5013) | ambiguous: "through the tunnel" vs :place vs ARG roles of the motion frame; no test | clarify |
| B-R70 | 4991 | :duration and :frequency are optional extra information beyond :aspect; they may be omitted. | convention | S | "optionally used" (4991) | ambiguous: optional rules cannot be checked | modify: make mandatory when overt, or forbid |
| B-R71 | 5030-5032 | :duration takes a temporal-quantity with :quant and :unit. | structure | F | ":duration (t/ temporal-quantity :quant 1 :unit (w/ week))" (5030-5032) | none | adopt |
| B-R72 | 5049 | :frequency takes either an integer directly or a rate-entity-91. | structure | F | ":frequency 2" (5049) | incomplete: rate-entity-91 roles not described in this range (:ARG4 seen at 5067) | clarify |
| B-R73 | 5066-5068 | Habitual frequency ("every December") uses `(r/ rate-entity-91 :ARG4 (d/ date-entity ...))`. | structure | F | (5066-5068) | incomplete: ARG1-ARG3 semantics not given | clarify |
| B-R74 | 5077 | Every explicitly named entity gets a :name relation to a `(n/ name)` node. | structure | T | "(c/ city :name (n/ name" (5025) | none | adopt |
| B-R75 | 5077 | The name node has one :opN per orthographic word, N = 1,2,3,... in order, each child a quoted string. | structure | F | ":op1 "New" :op2 "York" :op3 "City"" (5026-5028) | ambiguous: hyphens, abbreviations, punctuation, "of" (3947 splits "of" as separate op) not specified; text says ":op1, :op1, and :op3" (5077), a typo | clarify |
| B-R76 | 5077 | Named entities can take :wiki with the Wikipedia title. | attribute | F | ":wiki "New_York_City"" (5029) | contradicts project decision: no :wiki; "can" makes it optional; text also lacks the null case | modify: drop :wiki |
| B-R77 | 5077-5093 | :opN is also used for abstract concepts that connect phrases or clauses (and). | structure | F | "(a/ and :op1 ... :op2 ...)" (5086-5090) | incomplete: closed list of such concepts (and, or, ...) not given in this range | clarify |
| B-R78 | 3149-3159, 5086 | Conjoined participants are one role slot whose child is a coordination concept with :opN. | structure | T | ":actor (a/ and :op1 (p/ person ..." (3151-3155) | none | adopt |
| B-R79 | 5099 | :ord always takes an `ordinal-entity`, which carries :value (the ordinal number); :range optionally gives the period. | structure | F | ":ord (o/ ordinal-entity :value 3)" (5115-5116) | none | adopt |
| B-R80 | 5099, 5132-5136 | :range under ordinal-entity takes a temporal-quantity. | structure | F | (5134-5136) | none | adopt |
| B-R81 | 5099 | :value also annotates percentages, phone numbers, e-mail addresses, URLs. | vocabulary | F | "(p/ percentage-entity :value 30)" (5143-5144) | incomplete: concept names for phone and e-mail not given; only percentage-entity and url-entity shown | clarify |
| B-R82 | 5149-5150 | URL values are quoted strings under url-entity. | structure | F | ":value "http://..."" (5150) | none | adopt |
| B-R83 | 5099, 5155-5157 | :quant takes a number for exact counts of countable objects. | structure | F | "(h/ house :quant 3)" (5155-5157) | none | adopt |
| B-R84 | 5099, 5162 | Approximate quantities use a concept (e.g. more-than) with :op1 as the :quant child. | structure | F | ":quant (m/ more-than :op1 3)" (5162) | incomplete: closed list of approximation concepts missing (less-than, about ...) | clarify |
| B-R85 | 5099, 5168-5169 | Non-countable substances: the thing is the head with :quant and :unit ("three cups of milk"). | structure | F | "(m/ milk :quant 3 :unit (c/ cup))" (5167-5170) | ambiguous: vs a quantity concept as head | clarify |
| B-R86 | 5099 | :unit takes a unit concept; used for standardised units and ad-hoc mensural constructions. | vocabulary | F | ":unit (y/ year)" (4958) | incomplete: no closed list of units | clarify |
| B-R87 | 5099, 5174-5176 | :scale is used where :quant 0 is not a real zero (Richter, decibel), together with a quantity concept (seismic-quantity). | structure | F | "(s/ seismic-quantity :quant 6.5 :scale (r/ richter))" (5174-5176) | incomplete: list of scales and *-quantity concepts missing | clarify |
| B-R88 | 5099 | Temporal durations and spatial distances are expressed with :quant/:unit on a quantity concept. | structure | F | temporal-quantity (5030) | incomplete: Table 9 :extent ("seven miles", 2759) not mentioned in 3-2-2; relation to :duration unclear | clarify |
| B-R89 | 5183 | :example attaches illustrative examples to a category node. | structure | S | "Countries like Germany and France" (5190-5197) | none | adopt |
| B-R90 | 5183 | :polite marks deference toward the addressee, value `+`. | attribute | T | ":polite +" (5209) | incomplete: only "+" shown; allowed values and polarity not stated; example is a question yet carries :mode Imperative (5208) | clarify |
| B-R91 | 5183 | :li marks list entries, value is the quoted bullet string. | attribute | T | ":li "(a)"" (5221) | incomplete: string vs concept; example malformed (see section 3) | clarify |
| B-R92 | 5232 | :condition and :concession are alternative forms of the have-condition-91 and have-concession-91 predicates (details in Part 4-3, outside this range). | vocabulary | F | (5232) | incomplete: when to use which form is not stated here (unverified) | clarify |
| B-R93 | 5234 | Use :other-role to attach any concept for which no annotation procedure exists, linked to the most appropriate node. | procedure | S | (5234) | contradicts B-R22; "table 5" (5234) is wrong, Table 9 is meant | modify |
| B-R94 | 3893, 3917 | Role names are lowercase for non-numbered relations (:actor) and uppercase ARGn (:ARG0, :ARG1-of); several examples capitalise others (:Actor-of, :Polarity-of, :Aspect, :Modstr). | convention | F | ":Aspect State :Modstr FullNeg" (3878-3879) | contradicts: same file writes :aspect/:modstr lowercase everywhere else | modify: fix a single case convention |
| B-R95 | 2769-2807 | Table 10 groups roles into External cause (actor, companion, instrument, force, causer, cause), Central event (change of state: material, undergoer; motion/location: theme, goal, start, source, place; transfer: theme, recipient; experiential: experiencer, stimulus), Circumstantial (affectee, place, manner, purpose, reason, temporal, extent). | vocabulary | F | Table 10 | ambiguous: :place and :theme appear twice | S0 only |
| B-R96 | 3197 | :purpose is used on a noun ("power lines") not only on events. | vocabulary | S | ":purpose (p/ power)" (3193) | contradicts: Table 9 defines :purpose as "intended event that results from the action" (2757) | clarify |
| B-R97 | 2754-2756, 2757 | :cause, :reason and :purpose are distinct: inanimate cause; motivation of the actor; intended resulting event. | vocabulary | S | "because of the fire" / "because they are in love" / "in order to fight the fires" (2754-2757) | ambiguous: boundaries with :force and with have-condition/concession | clarify |
| B-R98 | 4900 | Overall, possessor information is annotated as :poss, part-whole as :part, kinship as have-rel-role-92. | convention | S | (4900) | incomplete: no rule for noun-modifier compounds ("women magazine"), body parts, "of" phrases | clarify |
| B-R99 | whole range | Every event node in the examples carries :aspect and :modstr; many entity nodes carry :ref-number and :ref-person. | attribute | F | "(m/ melt-01 ... :aspect Performance :modstr FullAff)" (2831-2836) | incomplete: obligation defined in Part 3-3 (outside range); not all examples consistent (e.g. 4979-4985 has none; 4999 etc. fine) | clarify |
| B-R100 | 2748-2749 | Cross-checks: role definitions in Table 9 for :source ("entity from which the theme detaches") and :material. | vocabulary | S | (2748-2749) | see B-R11, B-R15 | S0 only |

## 2. Closed lists

### 2.1 Stage 0 general participant roles (Table 9, 2736-2760; NOT used by English S1 unless stated, see section 3 gap G1)
Exactly as given: actor (animate entity that initiates the action); undergoer (entity affected by the action); theme (entity that moves from one entity to another, spatially or metaphorically); recipient (animate entity that gains possession or temporary control); force (inanimate entity that initiates the action); causer (animate entity that acts on another animate entity to initiate the action); experiencer (animate entity that cognitively or sensorily experiences a stimulus); stimulus (entity experienced by an experiencer); instrument (inanimate entity manipulated by an external causer in order to initiate the action); companion (animate entity that acts with the actor); material (inanimate entity transformed into a new entity); source (entity from which the theme detaches); place (location at which the action takes place); start (location at which a motion event begins); goal (location at which the action ends / end point at which the theme arrives); affectee (animate entity positively or negatively influenced, beneficiary or maleficiary); cause (inanimate entity that causes the action to happen); manner (manner in which the action takes place); reason (motivation for the actor to initiate the action); purpose (intended event that results from the action); temporal (event that has a temporal relation with the action); extent (measurement phrase); other-role (when an annotator is unsure, 2760).
Inverse versions exist for each (3895): ":Actor-of", ":Undergoer-of", ":Stimulus-of" (3906) given as capitalised examples; full capitalisation convention unverified.

### 2.2 Table 10 groups (2769-2807)
External Cause: actor, companion, instrument, force, causer, cause. Central Event: (CHANGE OF) STATE: material, undergoer; MOTION/LOCATION: theme, goal, start, source, place; TRANSFER: theme, recipient; EXPERIENTIAL: experiencer, stimulus. Circumstantial: affectee, place, manner, purpose, reason, temporal, extent.

### 2.3 Non-verbal clause predicates (Table 8, 3229-3317), English-relevant
have-91 (ARG1 possessor, ARG2 possessum); belong-91 (ARG1 possessum, ARG2 possessor); exist-91 (ARG1 location, ARG2 theme); have-place-91 (ARG1 theme, ARG2 location); have-mod-91 (ARG1 theme, ARG2 property); have-role-91 (ARG1 theme, ARG2 reference point, ARG3 object category arg1, ARG4 object category arg2); have-org-role-92 (ARG1 theme, ARG2 organization, ARG3 title of role, ARG4 job description); have-rel-role-92 (ARG1 theme, ARG2 relative, ARG3 theme's role, ARG4 relative's role, ARG5 relationship basis); identity-91 (ARG1 theme, ARG2 equated referent). Clause types: Thetic Possession, Predicative Possession, Thetic Location, Predicative Location, Property Predication, Object Predication, Equational.

### 2.4 Monovalent event ordering (3965-3971) (S0)
Controlled activities (run); Position events (hang); Inherent properties (short); Bodily actions (cough); Change of state (become ill); Transitory properties (be ill); Uncontrolled activities (fall). Active (actor): first three and controlled bodily actions (laugh); others undergoer (3973).

### 2.5 Table 11 valency alternations (3732-3744)
Passives, Anticausatives, Valency-rearranging applicatives (same as basic); Causatives of transitives (:causer, :actor, others same); Transfer events expressed as causatives (:actor, :theme, :recipient); Causatives of ditransitives (:causer, :actor, :theme, :recipient); Causatives of inactive intransitives (:actor, :theme; contradicts text, B-R35); Causatives of active intransitives (:causer, :actor); Valency-increasing applicatives; Reflexives; Reciprocals.

### 2.6 Temporal relations (4870)
:calendar, :century, :day, :dayperiod, :decade, :era, :month, :quarter, :season, :time, :timezone, :weekday, :year, :year2. (Concept date-entity; values seen: integers, Friday, MST, 15:30.)

### 2.7 Modifiers (4900-4921)
:poss (possessum parent, possessor child); :part (part parent, whole child); :mod (coarse typifying modifier; demonstratives; property concepts without frame files); subtypes of :mod: :age, :group, :topic, :medium. Kinship via have-rel-role-92 (not a relation).

### 2.8 Circumstantial (4991)
:direction (cardinal directions), :path (extended spatial paths), :duration, :frequency.

### 2.9 Named entities (5077)
:name (child `name` node), :wiki (project drops), :op1 ... :opN.

### 2.10 Quantification (5099)
:ord (child ordinal-entity), :quant, :range, :scale, :unit, :value.

### 2.11 Other (5183-5234)
:example, :polite, :li, :condition, :concession (= have-condition-91 / have-concession-91, Part 4-3), :other-role.

### 2.12 Concepts used in the range, NOT given as a closed list (all from examples; entity types and quantity types are not enumerated in this range)
person, thing, name, and, truth-value, date-entity, temporal-quantity, ordinal-entity, percentage-entity, url-entity, seismic-quantity, rate-entity-91, more-than, sentence (3812), city, country, language, academic_organization (underscore, 3944), richter, west, year, month, week, cup. Value-concepts seen: Friday, MST. Language-specific / not-in-list relations: Table 9 roles at S0 only (2727-2732); :Stimulus-of etc. S0; "applicatives, antipassives" non-English; :wiki present in text.

### 2.13 Non-English-only material skipped
Torau, Balinese, Berber, Kukama, Yabem, Bezhta, Shipibo, Falam Chin, Sanapana, Supyire examples (2674-3725): no English rule extracted from them except where stated in the table.

## 3. Contradictions, ambiguities and gaps

- C1 (:affectee vs :source): 2753 "she stole a watch from **the CEO**" -> :affectee; 3002-3003 "the original possessor is annotated as `:affectee`, as in (6d)"; but (6d) 3065 `:source (c/ competitor` .
- C2 (:material): 2822-2823 ":material role only occurs with creation events"; 2830-2834 "The ice cube melted" `:material (i/ ice)` (and as a modifier of the undergoer cube).
- C3 (Table 11 vs prose): 3556-3557 "the causer is annotated as :actor and the single participant retains its :undergoer"; Table 11 row (3740) "Causatives of inactive intransitives ... :actor, :theme". Also "Step 1" (3728) vs "Stage 0".
- C4 (:other-role): 2760 and 3199 "when annotators are unsure of which participant role"; 5234 "no defined procedure of annotating it ... add it to the graph using this :other-role". Also 5234 points to "table 5" but it is Table 9.
- C5 (:temporal): 2765 "UMR uses :temporal to annotate temporal circumstantials of events"; Table 9 (2758) ":temporal: event that has a temporal relation"; Part 3-2-2-3 "Circumstantial temporals" (4989-4991) lists only :direction, :path, :duration, :frequency; :temporal appears only in S0 (3544) and sentence-level docs (3813). Where :temporal sits in English S1 is never stated.
- C6 (:purpose): 2757 "intended event that results from the action" vs 3193 `:purpose (p/ power)` attached to the noun `line`.
- C7 (have-org-role-92 example): Table 8 (3298) title of role = ARG3; example (3944, 3951) uses `:ARG2` twice; the quote on 3946 is unclosed.
- C8 (load example, S1): 3818-3820 "the truck is the goal participant ... implicit 'thing' participant is identified for the :ARG1 role"; graph (3807-3808) puts `thing` at ARG1 and `box` at ARG2. Mixed terminology (goal) and role numbering; frame not shown (unverified).
- C9 (:wiki): text defines :wiki (5077) and uses it in examples (3950, 4983, 5029, 5114, 5194); project decision is to omit :wiki. Also `:op1, :op1, :op3` typo (5077) and wrong back-reference "3-2-2-3 (1e)" for the New York City name (the name is in 1c).
- C10 (case): "(3878-3879) `:Aspect State :Modstr FullNeg`", "`:Polarity-of`" (3870), ":Stimulus-of" (3906) vs lowercase `:aspect` everywhere else; ":Actor-of" (3895).
- C11 (list example 3-2-2-6 (1c), 5215-5230): variable `b` is used for both `buy-01` and `bean`; the `(and` at 5219 has no variable; parentheses are unbalanced (the and node is never closed before :aspect).
- C12 (typos that can mislead a parser): "buy-0101" (3846); `:op2 "Chris"` for the second name (3129 under :op1 as `:op2` at 3129; 3647 `:op2 "Thangte"`); `"Chris)))` unclosed quote (3155); `ref-number Singular)` without colon (2936); `:aspect: Performance` (2963); variable `p` used twice (2955 `(p/ put-01` and 2957 `(p/ person`); ":ARG0-of (t / teach-01)" with a space (3356); `(p/ person` 3rd-person pronoun in 3138-3141 has no :ref-person while others do.
- C13 (:ref-person / :ref-number / :aspect / :modstr): defined outside the range (Part 3-3). Their obligation is unverified here; examples always include :aspect and :modstr on events.
- C14 (S0 vs S1 overlap): Table 9 roles (:place, :temporal, :manner, :purpose, :reason, :cause, :instrument, :companion, :affectee, :extent) are never stated to be allowed or forbidden in English S1. 3198 ("See Table 9 above for examples of the circumstantial roles") only suggests it.
- G1 (PropBank ArgM): the text never maps PropBank ARGM-LOC/TMP/MNR/PRP/CAU/DIR... to UMR relations. An annotator must decide which relation to use for location, time, manner, purpose, reason adjuncts.
- G2 (possessors): :poss (ownership, 4900), :part (whole), have-rel-role-92 (kinship), have-91 / belong-91 (predicative) are listed; no rule for "X of Y" compounds, body parts, "my friend", "the teacher's dog" (as noun phrase, only predicative "The dog is the teacher's" given).
- G3 (copular clauses): have-mod-91 (property), have-role-91 (object predication), identity-91 (equational), exist-91, have-place-91 are listed; the text gives no criterion between have-role-91 and identity-91 for "She is a teacher / the winner" (3410, 3398).
- G4 (reasons / purposes): :reason, :cause, :purpose, :manner defined only at S0 by one example sentence; no rule for adverbial clauses ("because ...", "in order to ...") in English; only :condition/:concession forwarded to Part 4-3 (5232).
- G5 (lists / coordination): "and" with :opN (5086), lists with :li (5183); no closed list of coordination concepts, no rule for coordination of events vs participants, no rule for implicit "and" lists with commas.
- G6 (implicit participants): required at S1 (3785) but no definition of which roles, nor which default concept (thing / person / unspecified).
- G7 (sense choice / missing frames): no procedure for choosing frame senses (give-01 vs give-02), none for predicates without frame file in an S1 language.
- G8 (agentless passive at S1): S0 allows omission (3427); S1 says implicit participants are annotated (3785) but passives are not discussed there; unknown whether to add an implicit ARG0.
- G9 (entity types): no closed list of named-entity types or quantity concept types (temporal-quantity, seismic-quantity ... only appear in examples); naming inconsistent (academic_organization vs date-entity).
- G10 (units, scales, tokenisation of names): no list of units, scales; no rule for multiword and punctuated names, abbreviations, hyphens.
- G11 (:duration vs :extent): "ran seven miles" :extent (2759) vs durations/distances via :quant/:unit (5099); no rule distinguishing them in English S1.
- G12 (:mod disambiguation): "women's magazine" :mod vs "that woman's magazine" :poss (4921); decided by semantic judgement only; adjectives with frames vs :mod (4921).
- G13 (sentence nodes): the S1 two-sentence example (3812-3815) puts document-level relations in the same graph.
- G14 (reentrancy for reflexive): S0 reflexive/reciprocal uses reentrant variables (3710); English S1 form (ARG0 and ARG1 on same variable) is inferred, unverified.

## 4. Worked examples (English; copied exactly, tabs kept)

Ex1 (2830, flagged C2: :material on non-creation event)
```
The ice cube melted.  
(m/ melt-01  
	:undergoer (c/ cube
		:material (i/ ice)
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff)
```

Ex2 (3163, instrument + actor + undergoer, S0)
```
She sliced the bread with a knife.
(s/ slice-01
	:actor (p/ person
		:ref-person 3rd
		:ref-number Singular) 
	:instrument (k/ knife
		:ref-number Singular) 
	:undergoer (b/ bread
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff)
```

Ex3 (3059, flagged C1: :source vs :affectee)
```
She stole the information from a competitor.
(s/ steal-01
	:actor (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:theme (i/ information) 
	:source (c/ competitor
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff) 
```

Ex4 (3009, transfer, S0)
```
He gave the cat some wet food.
(g/ give-01  
	:actor (p/ person
		:ref-person 3rd
		:ref-number Singular)  
	:theme (f/ food
		:mod (w/ wet)
		:quant (s/ some))  
	:recipient (c/ cat
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff)
```

Ex5 (3149, conjoined participants, one role; the official text has a missing closing quote after Chris)
```
Jane and Chris wrote the paper.
(w/ write-01
	:actor (a/ and
		:op1 (p/ person
			:name (n/ name :op1 "Jane"))
		:op2 (p2/ person
			:name (n2/ name :op1 "Chris)))
	:undergoer (p3/ paper
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff)  
```

Ex6 (3771, S1 numbered roles, re-entrant :poss)
```
He teased the boy about his hat.

(t/ tease-02
	:ARG0 (p/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (b/ boy
		:ref-number Singular)
	:ARG2 (h/ hat
		:poss b)
	:aspect Endeavor
	:modstr FullAff)
```

Ex7 (3793, S1 implicit participant and document-level node; flagged C8, G13)
```
She parked the truck in the driveway. They loaded the boxes.

(s1p/ park-01
	:ARG0 (s1p2/ person
		:ref-person 3rd
		:ref-number Singular)
	:ARG1 (s1t/ truck
		:ref-number Singular)
	:ARG2 (s1d/ driveway)
	:aspect Performance
	:modstr FullAff) 

(s2l/ load-01
	:ARG0 (s2p/ person
		:ref-person 3rd
		:ref-number Plural)
	:ARG1 (s2t/ thing)  
	:ARG2 (s2b/ box
		:ref-number Plural)
	:aspect Performance
	:modstr FullAff)
(s2/ sentence
	:temporal (DCT :before s2l)
	:modal (AUTH :FullAff s2l)
	:coref (s1t :same-entity s2t))
```

Ex8 (3845, inverse role for relative clause; "buy-0101" is as in the text)
```
I bought the sweater that you saw.
(b/ buy-0101
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (s/ sweater
		:ARG1-of (s2/ see-01
			:ARG0 (p2/ person
				:ref-person 2nd
				:ref-number Singular)
			:aspect State
			:modstr FullAff)
		:ref-number Singular)
	:aspect Performance
	:modstr FullAff)
```

Ex9 (3864, embedded interrogative; flagged B-R48)
```
I didn't see whether he bought the sweater.
(s/ see-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (t/ truth-value
		:Polarity-of (b/ buy-01
			:ARG0 (p2/ person
				:ref-person 3rd
				:ref-number Singular)
			:ARG1 (s2/ sweater
				:ref-number Singular)
			:aspect Performance
			:modstr NeutAff))
	:Aspect State
	:Modstr FullNeg)
```

Ex10 (3884, participant nominalization)
```
The runner was wearing a sweater.
(w/ wear-01
	:ARG0 (p/ person
		:ARG0-of (r/ run-02)
		:ref-number Singular)
	:ARG1 (s/ sweater
		:ref-number Singular)
	:aspect State
	:modstr FullAff)
```

Ex11 (3923, kinship)
```
I met my father.
(m/ meet-03
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (p2/ person
		:ARG1-of (h/ have-rel-role-92
			:ARG2 p
			:ARG3 (f/ father)))
	:aspect Performance
	:modstr FullAff)
```

Ex12 (3937, org role; flagged C7 and :wiki)
```
I met the President of the University of New Mexico.
(m/ meet-03
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (p2/ person
		:ARG1-of (h/ have-org-role-92
			:ARG2 (a/ academic_organization
				:name (n/ name
					:op1 "University
					:op2 "of"
					:op3 "New"
					:op4 "Mexico")
				:wiki "University_of_New_Mexico")
			:ARG2 (p3/ president)))
	:aspect Performance
	:modstr FullAff)
```

Ex13 (3349, predicative possession)
```
The dog is the teacher's.  
  
(b/ belong-91
	:ARG1 (d/ dog
		:ref-number Singular) 
	:ARG2 (p/ person
		:ref-number Singular
		:ARG0-of (t / teach-01))
	:aspect State
	:modstr FullAff) 
```

Ex14 (3362, thetic location)
```
On the rock was a symbol.  
  
(e/ exist-91
	:ARG1 (r/ rock
		:ref-number Singular)
	:ARG2 (s/ symbol
		:ref-number Singular)
	:aspect State
	:modstr FullAff)  
```

Ex15 (3410, equational)
```
She is the winner.  
(i/ identity-91
	:ARG1 (p/ person
		:ref-person 3rd
		:ref-number Singular) 
	:ARG2 (p2/ person
		:ARG0-of (w/ win-01))
	:aspect State
	:modstr FullAff)
```

Ex16 (4876, date)
```
March 23rd, 2021
(d/ date-entity
	:year 2021
	:month 3
	:day 23)
```

Ex17 (4907, possessor)
```
John's car
(c/ car
	:poss (p/ person
		:name (n/ name	:op1 "John"))
	:ref-number Singular)
```

Ex18 (4934, demonstrative as :mod plus :poss)
```
These shirts of mine
(s/ shirt
	:poss (p/ person
		:ref-person 1st
		:ref-number Singular)
	:mod (t/ these)
	:ref-number Plural)
```

Ex19 (4978, :medium; has :wiki)
```
a French song
(t/ thing
	:ARG1-of (s/ sing-01)
	:medium (l/ language
		:wiki "French_language"
		:name (n/ name :op1 "French")))
```

Ex20 (4954, :age)
```
The thirty year-old man
(m/ man
	:age (t/ temporal-quantity
		:quant 30
		:unit (y/ year))
	:ref-number Singular)
```

Ex21 (5019, :duration; has :wiki)
```
I visited New York City for a week.
(v/ visit-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (c/ city
		:name (n/ name
			:op1 "New"
			:op2 "York"
			:op3 "City")
		:wiki "New_York_City")
	:duration (t/ temporal-quantity
		:quant 1
		:unit (w/ week))
	:aspect Endeavor
	:modstr FullAff)
```

Ex22 (5055, habitual frequency)
```
I visit New York City every December.
(v/ visit-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (c/ city
		:name (n/ name
			:op1 "New"
			:op2 "York"
			:op3 "City")
		:wiki "New_York_City")
	:frequency (r/ rate-entity-91
		:ARG4 (d/ date-entity
			:month 12))
	:aspect Habitual
	:modstr FullAff)
```

Ex23 (5122, ordinal with range)
```
I visited New York for the third time in six months.
(v/ visit-01
	:ARG0 (p/ person
		:ref-person 1st
		:ref-number Singular)
	:ARG1 (c/ city
		:name (n/ name
			:op1 "New"
			:op2 "York")
		:wiki "New_York_City")
	:ord (o/ ordinal-entity
		:value 3
		:range (t/ temporal-quantity
			:quant 6
			:unit (m/ month)))
	:aspect Performance
	:modstr FullAff)
```

Ex24 (5166, mensural :quant/:unit) and Ex24b (5160, approximate quantity)
```
Three cups of milk
(m/ milk
	:quant 3
	:unit (c/ cup))
```
```
More than three houses
(h/ house
	:quant (m/ more-than :op1 3))
```

Ex25 (5201, :polite; example is a question carrying :mode Imperative, no :modstr; unverified whether intended)
```
Could you close the window?
(c/ close-01
	:ARG0 (p/ person
		:ref-person 2nd
		:ref-number Singular)
	:ARG1 (w/ window)
	:aspect Performance
	:mode Imperative
	:polite +)
```
