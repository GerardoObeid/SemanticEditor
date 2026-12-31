# Model output for the 719 expansion documents: NOT REVIEWED BY A PERSON

> **2026-12-31:** 200 documents were reviewed by models at both levels (last section). The 150 of them in train moved to `../../reviewed/`; the 50 in validation and test are here (`status` in `documents.jsonl`). The other 519 are as described below, and the counts below are those of the 719.

> **2026-12-14:** the backups (`history/`, `*.before_*.jsonl`) and the work folders named below were moved out of the repository to `~/Desktop/SEMPROJ_archive/2026-12-14_v3/` (see its `MANIFEST.md`); this README keeps their names as the record of each step.

Produced on 2026-12-13 by the whole pipeline on Kaggle (2x T4, one shard per GPU), job
`training/kaggle/jobs/expansion_pipeline` (kernel version 16; the 114 documents whose
sentence splitting was fixed were parsed again in a second run started from the Kaggle page): vLLM 0.10.2 with the v2 sentence
adapter and the v2 document-level adapter, the alignment head for word alignments, and the current
Hugging Face decoder as fallback for sentences vLLM could not parse. A check on 86 sentences before
the run gave Smatch 0.9997 between the vLLM and the Hugging Face paths, identical alignments and
document-link agreement of 0.997 or more.

**Every graph, alignment and link here is model output, not reviewed by a person.** Use and publish it only
marked as such; it is kept apart from the reviewed data in `dataset/data/v2`.

| | |
|---|---|
| documents / sentences | 719 / 16,010 |
| sentences without a valid graph | 22 (22 left out of their document graph) |
| parsed by the fallback decoder | 144 (beam retry for 68) |
| aligned nodes | 183,441 of 194,199 (94.5%) |
| document links | temporal 54,093, modal 57,768, coreference 5,591, same event 509, relations 755 |
| sentences with v2 gate issues (`gate_v2`) | 2,181 after the rule fixes (3,676 before): mostly `role_not_in_frame` 1,348, `frame_unknown` 356, `aspect_missing` 215; soft `flags_v2` on 360. The pipeline's own `gate_issues` (v1 checker, 6,503) are mostly `:possessor` false alarms |
| documents with validator notes | 632 (DL3 5,461, DL2 1,603, DL6 397) |
| run time per shard | about 3 h: sentences 32 min, fallback 18 min, document level 2 h, alignment 8 min |

| file | one line per | fields |
|---|---|---|
| `sentences.jsonl` | sentence | uid, doc_id, text, words, graph (document-unique variables), valid, gate_issues, beam_retry, alignment {var: [first, last]} over `words`, alignment_source, n_nodes, n_unaligned_nodes, flags, decoder (vllm / hf_fallback), gate_v2, flags_v2 |
| `documents.jsonl` | document | doc_id, annotation (v2 format), problems (validator), n_links, left_out, umr_txt (layout of the UMR release), flags, status |
| `summary.json`, `errors.jsonl` | the run | counts; no errors |

The flags per sentence (`beam_retry`, `no_valid_graph`, `gate_issues`, unaligned nodes) and per
document (`validator_problems`, `sentences_left_out`) are there to choose what to review later.

The sentences match `../sentences.jsonl` one to one (same order and text). `gate_v2`/`flags_v2` and
`summary.json` are written by `dataset/code/v2/merge_model_output.py`; `*.before_merge.jsonl` keep
the files from before the 114 documents were replaced.

## Rule fixes (2026-12-13, no model, no review)
`dataset/code/v2/fix_model_output.py` corrected gate issues where a written rule determines the
answer: 1,873 sentences changed (sense chosen when only one roleset of the lemma fits the roles 821,
`lemma-00` for lemmas with no roleset 776, `:aspect` removed from non-events 329, concept spelling
254, `:aspect state` on abstract predicates 52). 319 document links that pointed to nodes that are no
longer events were removed. Each changed sentence has `rule_fixes` (rule, variable, before, after) and
`graph_source: "model + rule fixes (not reviewed)"`. Left for review: roles not in the frame, senses
with more than one fitting roleset, events with no aspect (need the A5 procedure). Files before the
fixes: `*.before_fix.jsonl`.

## Targeted polish (2026-12-13; still NOT reviewed by a person)
Order of the passes, each recorded per sentence (`rule_fixes`, `polish`, `graph_source`):
1. Empty roles (`:polite` with no value) cleaned: 30 sentences. Backup `*.before_dangling.jsonl`.
2. Mechanical (`dataset/code/v2/expansion_mechanical.py`): definition at first use, `:op` numbering,
   229 loops broken by rule N1a (v1.3). Run twice (the second time after the agents); the file
   `*.before_mechanical.jsonl` is the state before the second run.
3. Document links (`apply_doc_rules.py`): DL2 anchors, DL3 non-events and conceivers, DL6 strengths
   on all 719 documents; validator problems 7,045 -> 961. 927 re-anchored temporal links keep their
   old relation and are listed in `annotation.rel_unchecked`. Backup `documents.before_docrules.jsonl`.
4. Agents (61 Sonnet agents, `../work/polish/INSTRUCTIONS.md`): 3,655 flagged sentences (gate, official
   validator, loops, TGF numbers/negation, detectors, senses never used in v3), 5,411 alerts; 2,976
   graphs changed, 1 rejected by the merge checks (`apply_expansion_polish.py`: decodes, no loop, no
   unknown placeholder, no new gate issue; articles inside titles restored). Links to removed nodes
   dropped (226). Backup `*.before_polish.jsonl`.

| measure | before the polish | after |
|---|---|---|
| sentences with v2 gate issues | 2,164 | 7 (no roleset fits; left on purpose) |
| sentences without a valid graph | 22 | 0 |
| official validator, sentence-level messages | 2,318 | 705 (662 are the relative-clause "cycle" artefact) |
| loops in meaning direction | 314 | 1 |
| TGF-core | 0.851 [0.843, 0.858] | 0.872 [0.864, 0.879] (v3: 0.898) |
| F names / numbers / negations / events | 0.910 / 0.749 / 0.856 / 0.899 | 0.912 / 0.772 / 0.912 / 0.901 |

Left for a person: `../work/polish/REVIEW_LISTS.json` (384 marked unsure by the agents, 48 with a clause
missing from the graph, 20 with damaged source text = S2a removal candidates, the 7 gate failures).
Not covered: relation errors in the ~77% of sentences no check flagged.

## Sense and role review by concordance (2026-12-13; still NOT reviewed by a person)
Every occurrence of the 785 lemmas that have 2+ PropBank rolesets (22,886 event nodes, 46% of all
events) was shown in one sheet per lemma (`dataset/code/v2/sense_concordance.py`,
`../work/senses/part_NN.txt`: snippet, chosen sense, role fillers with their aligned words) and reviewed by
31 Sonnet agents, who returned only the lines to change (`../work/senses/out_NN.jsonl`). Applied with
`apply_sense_review.py` (no new gate issue, no loop; 5 sentences rejected, `../work/senses/rejected.json`).
- 2,109 senses changed (9.2% of the reviewed occurrences; 20 were a misread word, e.g. "paying
  attention" read as play-01), 791 role-only fixes (3.5%); 2,580 sentences changed in all.
- Most corrected lemmas: introduce (93, "introduce a method" = introduce-02), address (73, "address
  an issue" = address-02), perform (62), assume (58), go, apply, employ, consider, drive, feel.
- Sentences with v2 gate issues: 7 -> 5. Backup `*.before_senses.jsonl`; per sentence `sense_review`.
- Not covered: the 51% of events whose lemma has a single roleset (their roles only), and fillers that
  point to the wrong node (a relabel cannot retarget; the agents listed them as unsure).

## Role review of single-roleset lemmas (2026-12-13; NOT reviewed by a person)
Same concordance method (`sense_concordance.py --mono`, `../work/roles_mono/`) for the 2,044 lemmas with one
PropBank roleset, only nodes that have numbered roles (22,586 occurrences), 25 Sonnet agents. Word
changes (a different lemma) were kept only when the new concept matches the aligned word (stems and
PropBank aliases); 11 doubtful ones are in `../work/roles_mono/held_word_changes.json`. Applied with
`apply_sense_review.py roles_mono`: 1,387 sentences changed (1,829 role renames), 10 rejected
(`../work/roles_mono/rejected.json`). Fillers pointing to the wrong node (a rename cannot fix them) are in
`../work/polish/wrong_node_fillers.json` (parts 11-24; parts 00-10 listed them only in their reports).
Sentences with v2 gate issues: 5 -> 4. Backup `*.before_roles_mono.jsonl`.

## Open lists closed by agents (2026-12-13; NOT reviewed by a person)
The lists left by the earlier passes (`dataset/code/v2/expansion_lists.py`, `../work/lists/`): 282 fillers
pointing to the wrong node (the role review's list plus the ones its parts 02-09 gave only in their
reports, `../work/lists/raw/`), 46 clauses missing from the graph, 365 sentences an agent marked unsure,
11 held word changes and the 4 gate failures; 641 sentences in 22 parts (sentences with damaged
source text left out). Parts with only wrong-node / word / gate alerts went to 9 Haiku agents, the
rest to 13 Sonnet agents, who could edit the whole graph (`../work/lists/INSTRUCTIONS.md`). Merged with
`apply_expansion_polish.py --dir=lists` (same checks as the polish, plus variable names the official
validator accepts); per sentence the agents' verdicts are in `lists`. One hand fix: d0402-s038, the
13th of Adar written as month 12 with `:calendar hebrew`.
- Verdicts: wrong node 172 real / 110 not real (many alerts were report notes about other
  sentences), missing clause 27 / 19, unsure 174 / 191, word change 9 / 2, gate 4 / 0.
- 338 graphs changed, 1 rejected (a loop, d0319-s003). Links to removed nodes dropped: 138.
- 33 graphs with blank lines left by earlier merges laid out again (backup
  `sentences.before_relayout.jsonl`); 61 variables in 8 sentences with names the validator rejects
  (`s4y3b`, `s3á`) renamed, in the graph, the alignment and the document links (backup
  `*.before_varnames.jsonl`).

| measure | after the polish | now |
|---|---|---|
| sentences with v2 gate issues | 7 | 0 |
| loops in meaning direction | 1 | 0 |
| official validator, sentence-level messages | 705 | 683 (643 are the relative-clause "cycle" artefact) |
| TGF-core | 0.872 | 0.873 (v3: 0.898) |
| F names / numbers / negations / events | 0.912 / 0.772 / 0.912 / 0.901 | 0.913 / 0.767 / 0.918 / 0.902 |

Still for a person (`../work/lists/REVIEW_LISTS.json`): 178 sentences marked unsure, 14 with a clause still
missing, and the sentences whose source text lost words (the list also has some false alarms from the
note matcher; about 28 are really broken: words lost in the source datasets, e.g. "an average speed
of."). Not covered by any pass: non-core relations, attachment, missing modifiers, document level.

## Conventions of guideline v1.4 and excluded sentences (2026-12-13; NOT reviewed by a person)
Decided with the user so that the data says each thing one way (`OUR_GUIDELINES.md`, amendment
v1.4): seem-01 (what seems = `:ARG1`, perceiver = `:ARG2`), involve-01 (part = `:ARG1`, whole =
`:ARG2`), no `:polarity -` for "instead of" / "fail to" / "-free" (the event that does not take place
is `full-negative`; "instead of X" under `:other-role`; fail-01 `:ARG1` who fails, `:ARG2` the task;
"X-free" one lexical concept), "can't help but V" = `help-02 :polarity -` with V `full-affirmative`.
- Every sentence with seem-01, involve-01, those negation words or "can't help but" (295 here, 85 in
  v3) went to 10 + 3 Sonnet agents (`dataset/code/v2/convention_packets.py`, `../work/conventions/`).
  Merged with `apply_expansion_polish.py --dir=conventions`: 114 graphs changed; 3 rejected for a
  loop and fixed by hand ("seemingly innocent", "what seemed to be"); 5 fail-01 outputs and one
  "police-free" rewrite corrected by hand to the final convention. Backup `*.before_conventions.jsonl`.
- **Excluded (S2a):** 91 sentences in 46 documents whose source text lost words (names, titles and
  citations removed by the source datasets: `the was launched`, `such as and ""`, `2, we review`,
  `For instance, Henrich et al.`). They keep their graph but carry `excluded: "source damaged"`, are
  listed per document in `excluded_sentences` and in the umr_txt header, and are left out of counts,
  splits and evaluation. The list and the evidence for each: `../excluded_source_damaged.json`
  (found by the agents' notes and by a lost-word detector; its false alarms, e.g. "came in and",
  were removed by hand).

Measured after the conventions, on the 15,919 sentences that are not excluded: v2 gate 0 failures,
0 loops; official validator 677 sentence-level messages (637 are the relative-clause "cycle"
artefact); TGF-core 0.874 (v3: 0.898), F names / numbers / negations / events 0.914 / 0.767 / 0.922 /
0.902. The numbers part of TGF is mostly a metric effect (a hand check of 14 misses: ~4 real); the
evaluation session was asked on 2026-12-13 for an alignment-aware NUM matcher.

## Final sentence pass, cleanup and document rules again (2026-12-13; NOT reviewed by a person)
- **Final pass** (`dataset/code/v2/expansion_final.py`, `../work/final/`): everything the earlier passes left
  open: 196 sentences still marked unsure, 14 with a clause possibly missing, and the 560 numbers the
  TGF scorer could not match (537 NUM-only sentences went to 14 Haiku agents, the rest to 5 Sonnet
  agents, told to decide and to leave "unsure" only when the meaning itself is ambiguous). 106 graphs
  changed, 0 rejected. Verdicts: NUM 23 real / 537 not real (4%: the scorer counts names, citations,
  section markers, "one" as a determiner, compound modifiers and values written differently);
  unsure 75 real / 121 not; clause 10 / 4.
- **Cleanup** (`../work/cleanup/`, 2 Sonnet agents + hand fixes): unit conversions in parentheses written as
  in v3, `(and :op1 <quantity> :op2 <quantity>)` (9 sentences); 18 specific errors the agents had
  noticed outside their alerts ("half a century" as 0.5 year, `:year 12` for the 12th century, BCE
  era, duplicate nodes, "Week-end", a missing "human", "over 200%" as `more-than`, ...); by script, 11
  numbered figures/parts/subsections written as `:name "1"` changed to `:ord (ordinal-entity :value 1)`
  (N8). Two hand fixes: the missing clause of d0468-s003 ("... when he saw him and Chris Johnson eating
  an onion sandwich") and "Its" in d0392-s019 as a pronoun node. 22 graphs changed, 0 rejected.
  3 more sentences with lost words excluded (94 in all).
- **Document rules run again** (`apply_doc_rules.py`, backup `documents.before_docrules2.jsonl`): the
  sentence passes change graphs, so the rule-made anchors (DL2), conceivers (DL3) and strengths (DL6)
  went stale (961 -> 1,966 validator problems). Running the rules again on the current graphs: 820.
- Left for a person: 3 elliptical sentences whose meaning depends on context (d0299-s017 "Not
  when ...", d0408-s023 "Why?", d0408-s034 "They could.").
- Measured at the end, on the 15,916 sentences not excluded: v2 gate 0 failures, 0 loops; official
  validator 670 sentence-level messages (629 are the relative-clause "cycle" artefact); document-link
  problems 820; TGF-core 0.875 (v3: 0.898), F names / numbers / negations / events 0.914 / 0.770 /
  0.923 / 0.902. Files: `comparison/results/2026-12-13_detectors/*_final*`.

## Invented dates and blind-sample fixes (2026-12-13)
- Dates (`../work/dates/`, 3 Sonnet agents): every date/time value whose digits are not in the text (59
  sentences). 14 graphs fixed (decades written as year ranges, "late 1980s" as 1987, "21st century" as
  2010, an arXiv id read as a time, "2033 UTC" read as a year, 8:30 in the evening as 08:30, an
  invented range end); the other alerts were correct normalisations (10 pm = 22:00, 1855-57 = 1857).
- Blind sample: 7 sentences fixed from the adjudicated judgments (`human_review`); 5 split fragments
  excluded (TV schedule pieces such as "), Ruth Elkrief (68p.m."), 99 excluded in all.
- Document rules run again: 822 problems. Gate 0, loops 0.

## Flow C (X3 modal rule) and flow A (missing content + major errors) (2026-12-14; NOT reviewed by a person)
- Flow C (`dataset/code/v2/modal_rules.py`): events that are the :ARG1 of plan/intend/decide/expect
  (partial-affirmative), want/hope/fear/allow (neutral-affirmative), :purpose (partial) and
  :condition (neutral) children written full-affirmative were set by rule X3: 387 events in 374
  sentences here, 66 in v3 (document modal links follow). Field `modal_rule`.
- Flow A (`dataset/code/v2/flow_detectors.py`, `../work/flowA/`): 4,051 sentences with a content word that
  has no node and no similar concept (25.5% here, 21.0% on v3; on the judge sample the detector found
  7 of 9 "missing" major errors and 2 of 3 flagged sentences had some error). 41 Sonnet agents added
  what was missing and fixed any major error they saw in those sentences: 2,291 graphs changed
  (missing content real 2,946 / not real 3,529 words; 1,331 major errors fixed), 1 rejected. A
  detector for wrong attachment (flow B) was tried and dropped: same rate on v3, no recall.
- 38 more sentences with lost source words excluded (137 in all). Document rules run again: 1,016
  problems (more events now). Gate 0, loops 0.
- Agent judge on the same 100 sampled sentences: major errors 31% -> 25% (v3 control 6% -> 7%).


## lemma-00 review (2026-12-14; still NOT reviewed by a person)
836 lemmas written as `lemma-00` in v3 and here (1,448 nodes) were decided once per lemma by 10 Sonnet
agents (`../work/lemma00/INSTRUCTIONS.md`, `items_*`/`out_*`; candidates from the PropBank alias map and the FAISS
index). `dataset/code/v2/apply_lemma00.py` applied the rolesets (role map, refused when the graph gains a
gate issue, when two roles map to one, or for affixal negation such as uninterested -> interest-01) and
the merge `apply_expansion_polish.py --dir=lemma00_apply` wrote 390 graphs (backups `*.before_lemma00_apply.jsonl`).
lemma-00 here: 1,208 -> 801. Gate 0, loops 0. Left: lemmas with no roleset in our inventory (`check` is
missing from `propbank/data/frames.jsonl`), and the lists in `../work/lemma00/REVIEW_LISTS.json`
(restructure 109, role with no counterpart 42).

Second step (sentence by sentence): 122 sentences rewritten by 2 Sonnet agents (`../work/lemma00_sent/`), 117
changed through `apply_expansion_polish.py --dir=lemma00_sent_apply` (backups `*.before_lemma00_sent_apply.jsonl`),
then `apply_doc_rules.py` again (validator problems 1,130 -> 1,060; `documents.before_docrules3.jsonl` is the
state before it; `documents.before_docrules.jsonl` is still the original). lemma-00 here: 801 -> 677.
Gate 0, loops 0.

check: 45 sentences with `check-00`/`check_in-00` got their sense after the inventory fix
(`apply_check_frames.py`, merged with `--dir=check_apply`, backups `*.before_check_apply.jsonl`). lemma-00 here: 677 -> 632.

Alias round (same as v3): 70 sentences through `--dir=lemma00_alias_apply`, then `apply_doc_rules.py`
(`documents.before_docrules4.jsonl`; `documents.before_docrules.jsonl` is still the original). lemma-00 here:
632 -> 560; every one left has no PropBank entry (lemma or alias). Gate 0, loops 0.

have-03 (2026-12-17): the 16 sentences with `have-03` read one by one (`dataset/code/v2/apply_have_recognize.py`, merged with
`apply_expansion_polish.py --dir=have_recognize_apply`): 15 -> `have-91` (C23; d0766-s007 also had the wrong possessor), and in
d0048-s001 "have had positive experiences" keeps only `experience-01` (C7; its temporal link now points to the main event).
No `have-03` is left. Gate 0, loops 0, validator problems unchanged (1,061). Backup: `~/Desktop/SEMPROJ_archive/2026-12-17_have_recognize/`.

:ARG0 on abstract predicates (2026-12-17): `-91`/`-92` predicates start at `:ARG1` (guidelines table 3.5), but 53 nodes in 51
sentences had an `:ARG0`. Read one by one and edited in place (`dataset/code/v2/fix_abstract_arg0.py`): roles renumbered, or the
structure rewritten where the predicate did not belong there. d0461-s022 had one closing parenthesis too many (penman
ignores it) and had lost its "because"; rewritten (its adverbs "partly" and "more generally" are not annotated). The gate now
reports both (`abstract_arg0`, `unbalanced_parentheses`). Gate 0, loops 0, validator problems 1,061. Backup outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_abstract_arg0/`.

Roles past the end of the table (2026-12-17): 35 roles in 34 sentences (`have-mod-91 :ARG3` 16, `have-91 :ARG3/:ARG4` 7,
`have-role-91 :ARG4` 6, others 6), read one by one (`dataset/code/v2/fix_abstract_roles.py`). Ten were an adjective with a
complement that PropBank has ("lucky to", "famous for", "unique amongst"): the event takes the roleset (`lucky-02`, `fame-01`,
`unique-01`...). The gate reports them as `abstract_role_unknown`. Gate 0, loops 0, validator problems 1,061. Backup outside the
repository: `~/Desktop/SEMPROJ_archive/2026-12-17_abstract_roles/`.

Modal links (2026-12-17, `dataset/code/v2/fix_modal_links.py`, in place): 164 events had several links (most of them identical copies;
54 had two conceivers and were read one by one); 15 links had an event as their source and now have the speaker; 37 events
without `:modal-strength` got it in the graph (DL6); 7 events without a modal link got one. Validator problems 1,061 -> 673: no
DL3 or DL6 is left, the rest are temporal (DL2: 460 documents with more than one root, 187 links of non-events) and a few DL4,
DL7, DL8. Backup outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_modal_links/`.
The 138 excluded sentences keep their links (465 modal, among others): skip links whose node is in `excluded_sentences`.

Temporal links (2026-12-17, `dataset/code/v2/fix_temporal_links.py`, in place): 2,089 events had no temporal link. The anchor is the one of
`doc_skeleton.py`; the relation comes from a classifier trained on v3 when it was at least 0.8 sure (1,221 events; 89% right on v3 by
cross-validation) and from 4 Sonnet agents otherwise (868; on 120 hard v3 pairs mixed in, 78% as v3, the classifier 61%). They are listed per
document in `annotation.temporal_added` ("classifier" or "agent") and are not reviewed. Also dropped: 184 links of nodes that are not events,
14 repeated links, 5 links of a root, 21 wrong members of chains. Validator problems 673 -> 0: every event but the root has
exactly one temporal link and one modal link. Decisions and backup outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_temporal_links/`.

Review-lite pilot (2026-12-17): 26 of the 100 blind-sample sentences corrected with `dataset/code/v2/merge_review.py` (field `reviews`); results in
`../../blind_sample/README.md`. Backup outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_review_lite/`.

Long sentences (2026-12-17): the 3,104 sentences of 25 words or more that were not in the pilot, read one by one by 78 Sonnet reviewers (about 40
sentences each, frames in the packet, rules of `REVIEW_SHEET.md`); 1,478 proposals, 1,477 graphs changed with `dataset/code/v2/merge_review.py`, none
refused. No judge: in the pilot it rejected none of 37 changes, and in the one batch judged here it accepted all 18. Instead: gate, loops and
variable names by program; about 145 changes looked at (44 in full, the rest by their reason), no clear damage found. About 10.9M new
tokens, 3,500 per sentence. Document level updated: 266 new and 556 moved temporal links take the relation of the classifier
(`dataset/code/v2/temporal_relation.py`, listed in `temporal_added`). Gate 0, loops 0, validator problems 0. The 25% of
major errors was measured BEFORE this pass; a fresh sample after it gives 16% (`../../blind_sample/README.md`). Reviews, scripts and backup outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_review_lite/`.

Check with TGF (2026-12-17, evaluation session, `comparison/results/2026-12-17/02_tgf_on_data/REPORT_review.md`): TGF-C 0.923 -> 0.925 on the expansion, 0.908 -> 0.916
[+0.001, +0.015] on the 1,477 corrected graphs. As a selector of noisy sentences it is at chance (AUC 0.515 on the 3,104 reviewed
sentences; length 0.54; syntax (spaCy) against the graph 0.55; everything together 0.58), so no cheap selector is known among long
sentences. TGF falls in 82 corrected graphs; read one by one: most are the limits of the metric, and 10 graphs broke a rule of ours
(negation without a negator word, A9; one `have-03`, C23) and were fixed (`merge_fixup.jsonl` in the archive). The gate now reports `have-03`.

## Verbs with a particle, and promote (2026-12-17)
151 graphs of the expansion (132 reviewed, 19 promote).
Reviewer: 9 Sonnet agents (334 sentences: 316 with a phrasal verb written with the simple verb's sense, and the graphs with a major error in
the third blind sample; about 850k tokens); 4 proposals dropped and 3 corrected by hand; merged with `dataset/code/v2/merge_review.py`.
**promote** (30 graphs, by rule): `promote-01` only for a rise in rank, `promote-02` for the rest ("promote growth, peace, a product"); the AMR
parser agrees in almost all of them. Gate 0, loops 0, document validator 0. Packets, decisions and backups outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_phrasal_promote/`.

## Conventions made uniform, and derived fields (2026-12-17)
37 graphs: decades as `:decade` (not `:year 1980` or `:century 1930`), eras as "BC"/"AD", *please* as `:polite +` on what is asked,
a named girl, boy, man, woman or child as `person :name ... :mod girl`, list markers as "(i)". Then `dataset/code/v2/tidy_records.py`: the alignment has exactly the
variables of the graph (493 sentences had missing ones), and `n_nodes`, `n_unaligned_nodes`, `gate_issues`, `gate_v2` and `flags_v2` were computed again (they were old in 7,971 records). Gate 0, loops 0, document validator 0. Backup outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_consistency/`. Package for others: `dataset/code/v2/export_package.py OUT_FOLDER`.

## AMR as a second opinion: roles and particles (2026-12-17)
336 graphs of the expansion, all never reviewed before. An AMR parser (amrlib parse_xfm_bart_large) parsed 19,908 sentences; alerts where its numbered role, or its roleset with a
particle, differs from ours. 1,459 alerts (v3 and the unreviewed expansion) judged blind by Sonnet agents; a role changes only when two agents
agree (a pilot of 100 found AMR right in about 1 of 5 role alerts and 18 of 25 particle alerts). In both parts together: 389 roles, 125 verbs with a
particle, 451 graphs. 31 alerts where the new role was taken were remapped by hand; the unclear ones were left as they were. No person
reviewed it. Gate 0, loops 0, document validator 0. Alerts, answers and backups outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_amr_check/`.

## One word written as two nodes (2026-12-17)
161 graphs of the expansion. A detector without a model (two nodes of one concept aligned to one word) listed 283 sentences; 8 Sonnet agents read
them (about 710k tokens) and changed 163; the assistant read every difference, dropped 2 and corrected 2 by hand. The other sentences are right as
they are (ellipsis, distributed modifiers, two different sets). No person reviewed it. 40 temporal links were moved or added by rule, because their
event changed. Gate 0, loops 0, document validator 0. Packets, repairs and backups outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_duplicates/`.

## Major errors of the fourth blind sample, and include-91 (2026-12-17)
27 graphs of the expansion: 17 of the sample and 10 `include-91`; `d0418-s012` excluded (its source lost the values). Written by hand by the assistant from the judges' notes. `include-91` had its arguments inverted (ARG1 is the subset, ARG2 the
superset, guidelines 3.5) in 11 sentences; 3 of them had been inverted by the duplicate pass of the same day. Gate 0, loops 0, document validator 0.
No person reviewed it. Backup: `~/Desktop/SEMPROJ_archive/2026-12-17_blind_sample4/fix/`.

## The same numbered role twice on one event (2026-12-17)
5 graphs, the only ones in v3 and the expansion where one event had the same numbered role twice (two `:ARG1` on `use-01`, an argument also
written as `:ARG1-of`, a clause attached as a role). Written by hand by the assistant; now 0 such events. Gate 0, loops 0, document validator 0.
No person reviewed it. Backup: `~/Desktop/SEMPROJ_archive/2026-12-17_role_twice/`.

## arXiv: names, numbers and negations the metric did not find (2026-12-18)
18 graphs of the expansion. The TGF misses of the 3,356 arXiv sentences were listed and read; most are limits of the metric (not only ... but also, acronyms,
generic subjects). Real omissions written by hand by the assistant: a 21-author citation list, continents as common nouns, missing names
(Standard Model, MPII, Intelligent Court), a missing negation and missing numbers, "et al." inside names. Gate 0, loops 0, document validator 0.
No person reviewed it. List and backup: `~/Desktop/SEMPROJ_archive/2026-12-18_arxiv/`.

## Percentages, numbers written as names, "et al." (2026-12-18, by program)
21 graphs of the expansion. A regex over every sentence: a percentage of the text written as a bare number under `range`, `approximately`, `at-least`,
`at-most`, `more-than`, `less-than`, or as `:value` of `percentage`/`accuracy`/`rate-entity-91`, now inside `percentage-entity`;
`percent-entity` renamed; section and point numbers written as names became numbers; "et al." inside a name dropped. Gate 0, loops 0,
document validator 0. Script and backup: `~/Desktop/SEMPROJ_archive/2026-12-18_patterns/`.

## Guidelines 1.5: numbered references and percentage ranges made uniform (2026-12-18, by program)
9 graphs of the expansion: a numbered reference (section, subsection, figure) as `:ord (ordinal-entity :value N)`, a range of percentages as `range` of
`percentage-entity` nodes. Now 0 graphs with the other forms. Gate 0, loops 0, document validator 0. Backup: `~/Desktop/SEMPROJ_archive/2026-12-18_conventions/`.

## Guidelines 1.5: entity types (synonyms only) and A10 (2026-12-18, by program)
413 graphs of the expansion. A named node lost `:refer-number`/`:refer-person` (A10; 229 in both parts), and a type that is a synonym of a type of the C21 list
took the list type (531 nodes; map in `~/Desktop/SEMPROJ_archive/2026-12-18_types/mapping.json`). Types that say more than any list type
(horse, court, algorithm...) were kept on purpose. Gate 0, loops 0, document validator 0. Backup in the same folder.

## A10 refined: plural and addressee kept on names (2026-12-18, by program)
118 graphs of the expansion. The A10 pass of the same day removed every `:refer-number`/`:refer-person` from names; 179 of them carried meaning and were put
back from its backup (`plural` on a model, product, title or group spoken of in the plural; `2nd`/`1st` on the person spoken to), and 16 cited
groups "X et al." were marked `plural`. Only the 50 marks on single named individuals stay removed. Gate 0, loops 0, document validator 0.
Backup: `~/Desktop/SEMPROJ_archive/2026-12-18_refer/`.

## Guidelines 1.5: entity types (synonyms only) and A10 (2026-12-18, by program)
413 graphs of the expansion. A named node lost `:refer-number`/`:refer-person` (A10; 229 in both parts), and a type that is a synonym of a type of the C21 list
took the list type (531 nodes; map in `~/Desktop/SEMPROJ_archive/2026-12-18_types/mapping.json`). Types that say more than any list type
(horse, court, algorithm...) were kept on purpose. Gate 0, loops 0, document validator 0. Backup in the same folder.

## Open suspects, two annotators and a blind judge (2026-12-25, by models, not reviewed by a person)
84 graphs of the expansion. 254 open suspects in 229 sentences of both parts (doubtful roles, missing senses, earlier judge notes, missing numbers) went to
two model annotators working independently; a fix was merged only when both saw the error and a judge that did not know which graph was the
original chose the fix. In both parts: 122 sentences fixed, 46 left as they were because both annotators found them right, 61 left for a person.
Merged with `dataset/code/v2/merge_review.py` (80 documents; 20 temporal and 9 modal links added or moved). Gate 0, loops 0, document validator 0.
Backup: `~/Desktop/SEMPROJ_archive/2026-12-25_before_suspect_fixes/`.

## Full review of 200 documents, both levels (2026-12-30 and 31, by models, not reviewed by a person)
200 of the 630 complete documents with 5 to 60 sentences (4,346 sentences), drawn at random in proportion to the kind of text and the split (train 150, dev 19,
test 31). On 2026-12-31 the 150 in train moved to `../../reviewed/`; the other 50 stay here, in their split. The documents have a note in `reviews`; so do the sentences that changed.

Sentence graphs: one model reviewer per packet and a blind judge of every change. 2,371 graphs changed (55%), 95 proposals held; the judge called the original
error major in 1,654. Merged with `dataset/code/v2/merge_review.py`: gate 0, loops 0, document validator 0.
Document level, after that: two model readers and a blind judge for what they saw differently. 1,577 temporal relations, 16 temporal anchors, 1,229 modal
sources; coreference chains 1,488 -> 1,587 (mentions 6,338 -> 7,475), same-event chains 153 -> 556 (mentions 336 -> 1,369), relations 182 -> 206.
Document validator 0. Judge controls: 83 of 90 right.

Blind measurement, old and new version read by different agents that did not know the version:

| 150 sentences | correct | minor | major (95% CI) |
|---|---|---|---|
| before | 39% | 21% | 40% [33, 48] |
| after | 67% | 25% | 8% [5, 13] |

Document level, 20 documents: errors named by both judges 657 -> 32, by at least one 996 -> 127. "Before" is the state after the sentence review, with the
links that the program had set. The judges are the same kinds of models as the reviewers, so errors that these models do not see are not counted.
Tools, answers and samples: `~/Desktop/SEMPROJ_archive/2026-12-30_silver200/` (list of documents: `docs.json`);
backups: `~/Desktop/SEMPROJ_archive/2026-12-30_before_silver200/` and `2026-12-31_before_silver200_doclevel/`.
