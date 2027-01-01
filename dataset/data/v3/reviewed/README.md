# v3: the 200 reviewed documents with mechanical fixes (2026-12-13)

> **2026-12-31:** the folder has 350 documents: these 200 and 150 of the expansion (last section). The counts below are those of the 200.

> **2026-12-14:** the backups (`history/`, `*.before_*.jsonl`) and the work folders named below were moved out of the repository to `~/Desktop/SEMPROJ_archive/2026-12-14_v3/` (see its `MANIFEST.md`); this README keeps their names as the record of each step.

v3 = `../../v2` plus the fixes that need no judgement, found by the evaluation session with the
official UFAL validator (`comparison/results/2026-12-10/03_validator/findings_v2.json`, the findings
marked "confident (mechanical)"). Built by `dataset/code/v2/make_v3.py`; v2 is unchanged (frozen).

| fix | rule | sentences |
|---|---|---|
| a variable referred to before the subtree that defines it: the definition moved to the first use (meaning checked identical, triple by triple) | N1/N2 | 49 findings |
| `:timezone "UTC"` etc. written as a concept node, `(s32e / edt)`, as the data already does for `est`; aligned to its word | C27 | 6 |
| `:weekday friday` as a concept node | C27 | 1 |
| `:op2..` without `:op1` renumbered from `:op1`, order kept | C31 | 3 |
| d0053-s032 "8:40 p.m." was `:time "08:40"`, now `"20:40"` | C27 (24-hour) | 1 |

46 sentences changed (some had several findings); each has `v3_changes`. All 4,362 graphs pass the
v2 gate; the other sentences are byte-identical to v2. `documents.jsonl` (document level) and
`splits.json` are copies of v2. Provenance and decisions: `../../v2/provenance`, `../../v2/DECISIONS.md`.

**Not fixed yet (need a decision; listed in the findings file):** 61 real loops in meaning direction
(no guideline rule yet), 33 events with no `:aspect`, 28 repeated relations on one node, 15 numbered
roles with a bare value, 4 `:li` numbers (guideline and validator disagree), 6 possibly missing
dates/numbers. The 105 "cycles" that the validator reports through inverse `-of` relations are not
errors.

**Validator check (evaluation session, 2026-12-13):** the official UFAL validator on v3 gives 322
sentence-level messages (v2: 381): unknown-node-id 49 -> 0, skipped-op-relation 3 -> 0,
unexpected-value 26 -> 19; no new message. Files:
`comparison/results/2026-12-10/03_validator/validator_n0_v3.json` (its side label still says
"ours (v2)"; the data is v3).

## Polish (2026-12-13, guidelines v1.3)
109 more sentences changed (`dataset/code/v2/apply_polish.py`; backup `sentences.before_polish.jsonl`;
work files in `polish/`). Each has a `v3_changes` entry.
- **Loops (N1a, new rule):** all 62 loops in meaning direction broken. 49 by rule
  (`fix_loops.py`: keep the meaning relation and drop the argument that points back; with
  `:topic`/`:mod` keep the relative clause), 12 longer ones by a Sonnet agent with the same rule, two of
  them rewritten by hand (d0167-s016, d0210-s009), and d0294-s029 (a body part with both `:possessor`
  and `:part-of`; C-POSS keeps `:part-of`).
- **Validator findings that needed a decision** (Sonnet agents with the frame tool and the gate;
  every change read in this session): 45 sentences changed (repeated relations, bare numbers as
  nodes, `favorite` as a lexical `:mod`, the missing "In 2007" date). 29 left unchanged on purpose:
  nominals that are not events (C3), and adjectives/prepositions the validator counts as events but
  our gate does not (`available`, `between`, `below`...; a frame decision for later).
- **`:li` (N8 clarified):** "Repeat steps 6 & 7" are step numbers: `:ord (ordinal-entity :value 6)`.
- Gate change: `check_v2.py` now reads `:possessor-of` as the inverse of `:possessor` (it was rejected).
All 4,362 graphs pass the gate and none has a loop.

**Check after the polish (evaluation session):** official validator 322 -> 199 sentence-level
messages (124 removed, 1 added and then fixed: d0350-s023 `:op2` without `:op1` left by the loop fix).
The 169 remaining cycle messages are the validator's artefact (it reads `-of` relations as arrows); a
search in meaning direction finds 0 loops. TGF-core 0.898 [0.887, 0.907], unchanged; the step numbers
written as `:ord` (d0294) and the acronym event `abbreviate-01` (d0346-s001, as in d0036-s026) are
not counted by the metric, not regressions. Files: `comparison/results/2026-12-10/04_v3_polished/`.

## Detector audit (2026-12-13)
The detectors of `dataset/code/v2/detectors.py` plus the TGF-core missing lists gave 751 alerts on
617 v3 sentences (`audit/`). Eight Sonnet agents judged each alert (default: no change); every
proposed change was read in this session. 20 sentences changed (backup `sentences.before_audit.jsonl`):
- aspect by A5 (habitual first; progressive = activity): practicing regularly, typically, often
  signify, can not always be found, are we sacrificing, were planning;
- `:time 1854` written as "18:54" (4 values, C27); "1954-55" gets `:year2 1955`;
- missing content: "English born" (`bear-02`), "also known as Ershad / Farsi" (`know-02`), "in one study";
- wrong concept: misinterpret-01 -> misunderstand-01, warn-01 -> beware-01 ("be wary"), fly-01 ->
  depart-01; `:quant (five)` -> `:quant 5`; an event under `likely-01` -> neutral-affirmative (as
  the other 5 cases);
- two alignments ("fire" was aligned to "firefighters").
Rejected: d0112-s005 ("males often have": a generic state, not habitual) and d0345-s041 (the proposal
used `amr-unknown`; the gate now rejects it too, which also found d0141-s011 with `:cause amr-unknown`, now written as d0090-s005 does). About 97% of the alerts were false alarms on gold.
Check after the audit (evaluation session): official validator 198 -> 198 sentence-level messages
(0 removed, 0 added); TGF-core 0.898 [0.887, 0.907], unchanged. Seven sentences match more anchors;
three score lower only because of metric rules (clock times as "18:54" strings, `:year2`), not data
errors. Files: `comparison/results/2026-12-10/04_v3_audit/`.

## Conventions of guideline v1.4 (2026-12-13)
The five conventions decided with the user for the whole dataset (`OUR_GUIDELINES.md`, amendment
v1.4) were checked on every v3 sentence they touch (85: seem-01, involve-01, "instead of", "fail to",
"-free", "can't help but") by 3 Sonnet agents (`../expansion/work/conventions/v3_*`), applied with
`dataset/code/v2/apply_v3_conventions.py` (same checks as before: decodes, no loop, no new gate
issue). 27 sentences changed, each with a line in `v3_changes`: involve-01 whole/part swapped (10),
negation without a negator word (15: "instead of" moved to `:other-role` and/or set `full-negative`,
fail-to events `full-negative`, a `:polarity -` that only "instead of" justified removed), help-02
`full-negative` (2). seem-01 needed no change. No
document link pointed to a removed node. Gate 0 failures, 0 loops. Backup `sentences.before_conventions.jsonl`.

## Blind-sample fixes (2026-12-13)
9 v3 sentences judged in the blind sample (person + Gemini, adjudicated against the guidelines,
`../blind_sample/adjudication/`) were corrected, each with a line in `v3_changes` (d0181-s017,
d0459-s005, d0309-s011, d0158-s059, d0373-s002, d0007-s018, d0089-s005, d0455-s059; d0158-s059's
document links moved from resemble-01 to similar-01, d0455-s059's link to the removed rebel-01
dropped). Gate 0, loops 0. Backups `sentences.before_blind.jsonl`, `documents.before_blind.jsonl`.


## lemma-00 review (2026-12-14)
71 sentences changed by `dataset/code/v2/apply_lemma00.py` (backup `sentences.before_lemma00.jsonl`): a
`lemma-00` concept replaced by a roleset of the inventory, with its numbered roles renamed by a role map,
decided once per lemma by Sonnet agents (`../expansion/work/lemma00/`, candidates from the PropBank alias map
and the FAISS index of the frames). A change is kept only if the graph gains no gate issue. lemma-00 in
v3: 240 -> 164. Each changed sentence has a `v3_changes` note. Left for review (structure changes, roles
with no counterpart): `../expansion/work/lemma00/REVIEW_LISTS.json`.

Second step (sentence by sentence): 24 more sentences where the node was not an event or a role had no
counterpart, fixed by agents (`../expansion/work/lemma00_sent/`) and merged by `dataset/code/v2/apply_lemma00_sent.py`
(same checks; document links of removed or no-longer-event nodes dropped, lost temporal anchors re-anchored
by DL2; backups `*.before_lemma00_sent.jsonl`). lemma-00 in v3: 164 -> 140.

check: after the 10 missing PropBank rolesets were added (`propbank/README.md`), the 12 `check-00` nodes got
their sense (`dataset/code/v2/apply_check_frames.py`, backup `sentences.before_check.jsonl`). lemma-00 in v3: 140 -> 128.

Alias round: nodes whose word PropBank lists as an alias of a roleset (angry -> anger-01, beneficial ->
benefit-01, dangerous -> endanger-01), one agent (`../expansion/work/lemma00_alias/`), merged with
`apply_lemma00_sent.py --dir=lemma00_alias` (backups `*.before_lemma00_alias.jsonl`): 20 sentences.
lemma-00 in v3: 128 -> 108; every one left has no PropBank entry (lemma or alias).

## have-03 and recognize-01 (2026-12-17)
10 sentences (11 nodes), read one by one, `dataset/code/v2/apply_have_recognize.py`: possession `have-03` -> `have-91`
with ARG0/ARG1 -> ARG1/ARG2 (rule C23; 6 nodes), "unable to have children" -> `have-05` (2), and `recognize-01`
(applaud) -> `recognize-02` (acknowledge as true/familiar; 3). No `have-03` is left. Gate 0, loops 0.
Backup: `~/Desktop/SEMPROJ_archive/2026-12-17_have_recognize/`.

d0218-s023 (2026-12-17): `but-91` had an `:ARG0` and `:op` roles; now `:ARG1`/`:ARG2` (`dataset/code/v2/fix_abstract_arg0.py`).

Modal links (2026-12-17, `dataset/code/v2/fix_modal_links.py`, in place): 14 links took the strength of their sentence graph (DL6) and
2 events without links (d0059 s1b, d0346 s1a) got their modal and temporal link. Backup outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_modal_links/`.

Temporal links (2026-12-17, `dataset/code/v2/fix_temporal_links.py`): 12 links moved to the anchor of DL2 with a new relation and 2 missing
links added (d0455; `doclevel.temporal_added`). The document validator reports 0 problems. Backup: `~/Desktop/SEMPROJ_archive/2026-12-17_temporal_links/`.

arXiv sentences (2026-12-17): the 44 sentences from arXiv abstracts reviewed by a Sonnet repairer and an independent judge; 7 graphs
corrected with `dataset/code/v2/merge_review.py` (one more was refused: it made a loop). Backup outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_review_lite/`.

## Verbs with a particle, and promote (2026-12-17)
36 graphs of v3 (25 reviewed, 11 promote).
The merge script used to drop same-event chains that join an event and a noun (intrude-01, incident); the 7 lost in v3 were restored and the script fixed.
Reviewer: 9 Sonnet agents (334 sentences: 316 with a phrasal verb written with the simple verb's sense, and the graphs with a major error in
the third blind sample; about 850k tokens); 4 proposals dropped and 3 corrected by hand; merged with `dataset/code/v2/merge_review.py`.
**promote** (30 graphs, by rule): `promote-01` only for a rise in rank, `promote-02` for the rest ("promote growth, peace, a product"); the AMR
parser agrees in almost all of them. Gate 0, loops 0, document validator 0. Packets, decisions and backups outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_phrasal_promote/`.

## Conventions made uniform, and derived fields (2026-12-17)
10 graphs: decades as `:decade` (not `:year 1980` or `:century 1930`), eras as "BC"/"AD", *please* as `:polite +` on what is asked,
a named girl, boy, man, woman or child as `person :name ... :mod girl`, list markers as "(i)". Then `dataset/code/v2/tidy_records.py`: the alignment has exactly the
variables of the graph (31 sentences had missing or extra ones). Gate 0, loops 0, document validator 0. Backup outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_consistency/`. Package for others: `dataset/code/v2/export_package.py OUT_FOLDER`.

## AMR as a second opinion: roles and particles (2026-12-17)
115 graphs of v3 (3 in test_frozen, 1 in test_extra, 5 in dev, 106 in train). An AMR parser (amrlib parse_xfm_bart_large) parsed 19,908 sentences; alerts where its numbered role, or its roleset with a
particle, differs from ours. 1,459 alerts (v3 and the unreviewed expansion) judged blind by Sonnet agents; a role changes only when two agents
agree (a pilot of 100 found AMR right in about 1 of 5 role alerts and 18 of 25 particle alerts). In both parts together: 389 roles, 125 verbs with a
particle, 451 graphs. 31 alerts where the new role was taken were remapped by hand; the unclear ones were left as they were. No person
reviewed it. Gate 0, loops 0, document validator 0. Alerts, answers and backups outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_amr_check/`.

## Major errors of the fourth blind sample, and include-91 (2026-12-17)
5 graphs of v3 (all in train): 4 of the sample and 1 `include-91`. Written by hand by the assistant from the judges' notes. `include-91` had its arguments inverted (ARG1 is the subset, ARG2 the
superset, guidelines 3.5) in 11 sentences; 3 of them had been inverted by the duplicate pass of the same day. Gate 0, loops 0, document validator 0.
No person reviewed it. Backup: `~/Desktop/SEMPROJ_archive/2026-12-17_blind_sample4/fix/`.

## arXiv: names, numbers and negations the metric did not find (2026-12-18)
1 graph of v3 (`d0281-s004`, train). The TGF misses of the 3,356 arXiv sentences were listed and read; most are limits of the metric (not only ... but also, acronyms,
generic subjects). Real omissions written by hand by the assistant: a 21-author citation list, continents as common nouns, missing names
(Standard Model, MPII, Intelligent Court), a missing negation and missing numbers, "et al." inside names. Gate 0, loops 0, document validator 0.
No person reviewed it. List and backup: `~/Desktop/SEMPROJ_archive/2026-12-18_arxiv/`.

## Percentages, numbers written as names, "et al." (2026-12-18, by program)
2 graphs of v3 (d0151, train). A regex over every sentence: a percentage of the text written as a bare number under `range`, `approximately`, `at-least`,
`at-most`, `more-than`, `less-than`, or as `:value` of `percentage`/`accuracy`/`rate-entity-91`, now inside `percentage-entity`;
`percent-entity` renamed; section and point numbers written as names became numbers; "et al." inside a name dropped. Gate 0, loops 0,
document validator 0. Script and backup: `~/Desktop/SEMPROJ_archive/2026-12-18_patterns/`.

## Guidelines 1.5: numbered references and percentage ranges made uniform (2026-12-18, by program)
1 graph of v3 (d0010-s006): a numbered reference (section, subsection, figure) as `:ord (ordinal-entity :value N)`, a range of percentages as `range` of
`percentage-entity` nodes. Now 0 graphs with the other forms. Gate 0, loops 0, document validator 0. Backup: `~/Desktop/SEMPROJ_archive/2026-12-18_conventions/`.

## Guidelines 1.5: entity types (synonyms only) and A10 (2026-12-18, by program)
155 graphs of v3 (149 train, 1 dev, 5 test_extra, 0 test_frozen). A named node lost `:refer-number`/`:refer-person` (A10; 229 in both parts), and a type that is a synonym of a type of the C21 list
took the list type (531 nodes; map in `~/Desktop/SEMPROJ_archive/2026-12-18_types/mapping.json`). Types that say more than any list type
(horse, court, algorithm...) were kept on purpose. Gate 0, loops 0, document validator 0. Backup in the same folder.

## A10 refined: plural and addressee kept on names (2026-12-18, by program)
27 graphs of v3. The A10 pass of the same day removed every `:refer-number`/`:refer-person` from names; 179 of them carried meaning and were put
back from its backup (`plural` on a model, product, title or group spoken of in the plural; `2nd`/`1st` on the person spoken to), and 16 cited
groups "X et al." were marked `plural`. Only the 50 marks on single named individuals stay removed. Gate 0, loops 0, document validator 0.
Backup: `~/Desktop/SEMPROJ_archive/2026-12-18_refer/`.

## Guidelines 1.5: entity types (synonyms only) and A10 (2026-12-18, by program)
155 graphs of v3 (149 train, 1 dev, 5 test_extra, 0 test_frozen). A named node lost `:refer-number`/`:refer-person` (A10; 229 in both parts), and a type that is a synonym of a type of the C21 list
took the list type (531 nodes; map in `~/Desktop/SEMPROJ_archive/2026-12-18_types/mapping.json`). Types that say more than any list type
(horse, court, algorithm...) were kept on purpose. Gate 0, loops 0, document validator 0. Backup in the same folder.

## Open suspects, two annotators and a blind judge (2026-12-25, by models, not reviewed by a person)
38 graphs of v3. 254 open suspects in 229 sentences of both parts (doubtful roles, missing senses, earlier judge notes, missing numbers) went to
two model annotators working independently; a fix was merged only when both saw the error and a judge that did not know which graph was the
original chose the fix. In both parts: 122 sentences fixed, 46 left as they were because both annotators found them right, 61 left for a person.
Merged with `dataset/code/v2/merge_review.py` (34 documents; 17 temporal and 6 modal links added or moved). Gate 0, loops 0, document validator 0.
Backup: `~/Desktop/SEMPROJ_archive/2026-12-25_before_suspect_fixes/`.

## Full gold review (2026-12-25, by models, not reviewed by a person)
Every one of the 4,362 sentences was read by one model reviewer (packets of 40 to 80 sentences in document order, with the rolesets); each of the
1,699 proposed changes went to a judge that did not know which graph was the original. 1,635 were merged (train 1,179, dev 141, test 239,
test_extra 49, test_frozen 27) and 64 held for a person. The judge called the original error major in 934. Merged with
`dataset/code/v2/merge_review.py`: gate 0, loops 0, document validator 0. 383 temporal and 384 modal links were added and 307 temporal links
moved by program; their relations have not been read by anyone. Scores computed on the test sentences before this date are not comparable.
On the changed sentences TGF (rules 4.1) goes from 0.928 to 0.936. Blind sample: `../blind_sample/README.md`, fifth sample.
Packets, verdicts and tools: `~/Desktop/SEMPROJ_archive/2026-12-25_gold_review/`; backup: `~/Desktop/SEMPROJ_archive/2026-12-25_before_gold_review/`.

## Document-level review (2026-12-30, by models, not reviewed by a person)
Two model readers read the links of the 200 documents independently; 1,569 changes were proposed by both and 1,311 went to a judge that did not know which
option was in the data. Changed in 199 documents: 1,022 temporal relations, 28 temporal anchors, 258 modal sources; coreference chains 1,501 -> 1,831
(mentions 7,282 -> 8,375), same-event chains 334 -> 650 (mentions 892 -> 1,691), cross-sentence relations 175 -> 181. Sentence graphs, strengths and
sentences did not change; document validator 0. Each changed document has a `doclevel_reviews` note; `temporal_added` says "review" where a link
set by program got a new relation here. A pronoun or "these words" is chained with its antecedent also when that is a kind; a repeated generic noun is not.
Judge controls: 129 of 130 right; on links nobody had questioned it kept 91 of 100 temporal and 61 of 66 modal ones against a false option.
Measured on 20 other documents (328 sentences), old and new version read by different agents that did not know the version; errors named by both judges:

| | temporal relation | temporal anchor | modal | coreference | same event | all |
|---|---|---|---|---|---|---|
| before | 34 | 1 | 8 | 18 | 9 | 70 |
| after | 0 | 1 | 0 | 1 | 2 | 4 |

Errors named by at least one judge: 144 -> 47. The judges are the same two models as the readers, so errors that these models do not see are not counted.
Document-level scores computed before this date are not comparable, and `trainsets/doclevel` has to be rebuilt.
Tools and answers: `~/Desktop/SEMPROJ_archive/2026-12-30_doclevel_review/`; backup: `~/Desktop/SEMPROJ_archive/2026-12-30_before_doclevel_review/`.

## 150 documents from the expansion (2026-12-31, reviewed by models, not by a person)
150 documents (3,237 sentences) moved here from `../expansion/model_output`: those of the silver train part among the 200 that were reviewed at both
levels (method and measurement: `../expansion/model_output/README.md`, last section; 8% of 150 sentences with a major error, 95% CI 5-13, judged by models).
They have `set` = `expansion_reviewed_2026_12`; `status` in `documents.jsonl` and `graph_source` in `sentences.jsonl` say how they were made.
Graphs, words, alignments and links are the same as before the move. Their alignments come from the alignment head and the review (`alignment_source`).
All 150 are in the gold train part of `../splits.json` (3,056 -> 6,293 sentences); validation (436) and test (870) did not change, so scores on them
stay comparable. `splits.json` in this folder is the older record of v2 and does not list them.
To train or measure only with the first 200 documents, leave out the rows with that `set`.

## Review of the alignments of the 350 documents (2027-01-01, by models, not by a person)
Read: all 3,237 sentences of the 150 new documents (their alignments came from the alignment head), the 1,965 sentences of the first 200 whose graph or
alignment had changed since the review of 2026-12-11, and 263 more where a program found a possible broken rule. One model reader, then a blind judge of every
change (2,226 of 2,315 questions accepted; 110 of 110 controls right). AL6 was then applied by program to all. 2,717 spans changed in 1,545 sentences;
`alignment_source` is `rule+review` (the first 200) or `head+review` (the 150). Graphs, tokens and texts did not change.

| 80 + 80 sentences, blind, before and after | nodes with a wrong span | sentences with an error |
|---|---|---|
| first 200 documents | 26 -> 3 of 967 | 13 -> 3 |
| the 150 documents | 48 -> 3 of 1,005 | 27 -> 3 |

The judges are models like the reviewers, so errors that they do not see are not counted. Document level: 32 corrections that both blind judges of the two
earlier samples (2026-12-30 and 31) had named were applied, in 10 documents here and 2 of the expansion; validator 0.
Tools, answers and samples: `~/Desktop/SEMPROJ_archive/2027-01-01_alignment_review/`; backup: `~/Desktop/SEMPROJ_archive/2027-01-01_before_alignment_review/`.
