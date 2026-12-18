# v2 dataset: what is here and what was decided

The v2 dataset is two files, both with all 200 documents in id order:

| file | what |
|---|---|
| `sentences.jsonl` | 4,362 sentences, one row each: `doc_id`, `sent_id` (`dNNNN-sNNN`, by position), `set`, `text` (original spelling), `graph` (PENMAN, guidelines v1.2), `source_id` (the id it had before v2), `v2_changes`, `text_changes`, `phase0`, `wave`. All graphs pass the gate (`dataset/code/v2/check_v2.py`). |
| `documents.jsonl` | 200 documents, one row each: `doc_id`, `set`, `source`, `n_sentences`, `sentence_ids`, `rules` (`v1.2`), `doclevel` (`temporal`, `anchor_overrides`, `modal`, `coref`, `same_event`, `relations`, `notes`). All pass `dataset/code/v2/validate_doc_v2.py` against the current graphs. Export to the release layout: `dataset/code/v2/export_doc_umr.py DOC`. |

The change made to each sentence is recorded in its own row (`v2_changes`, `text_changes`, `phase0`,
`source_id`), so this file explains the decisions. Rules: `dataset/guidelines/OUR_GUIDELINES.md`
(v1.2; amendments of 2026-12-09 and 2026-12-10), condensed in `REVIEW_SHEET.md` (sentences) and
`DOC_REVIEW_SHEET.md` (document level). Plan and history: `docs/V2_REVISION_PLAN.md`.

`provenance/` keeps the records of how it was made:

| path | what |
|---|---|
| `new102_first_parse/` | the 102 new documents as split and first parsed by our sentence parser (`sentences.jsonl`, `parsed.jsonl`, `dropped_pieces.jsonl`, `missing_pieces.jsonl`, `doc_ids.json` with source and licence, `README.md`) |
| `old98_text_cleaning/` | `text_report.tsv` (every text change of the 98 v1 documents, v1 text and v2 text), `missing_pieces.jsonl` (raw pieces v1 had lost) |
| `sentence_ledger.tsv` | every sentence-level change by step (`pilot`, `costtest`, `wave1`, `wave2`, `replace`, `final`, `final_restore`, `lists`), with the id the sentence had at that step (the `source_id` of the row links it to the final id) |
| `doclevel_ledger.tsv` | per document: number of temporal, modal, coreference, same-event and relation links and sentence flags |
| `reviews/` | the pilot review sheets, the 39-item quality sample for a human check, and the document-to-sentence flags with their decisions |

The agents' work files (packets, reviews, repairs, judge files) and the backups taken before each
step are outside the repository, in `~/Desktop/SEMPROJ_v2_build_archive/`.

## Documents (200)
- 98 documents of v1 (old40, new20, new40) and 102 new ones from `dataset/corpus/raw.jsonl`,
  parsed once by our sentence parser and then revised like the others.
- d0012 (CNN piece with stripped names) dropped; d0085 (more than 20% of its sentences lost words
  in the source) replaced by d0125.
- The frozen test copy (`frozen_40_v0/`) was not touched.

- `splits.json` says which documents train and test the sentence parser, split by document (seed 0):
  train 173 documents (3,876 sentences), dev 9 (175), `test_frozen` the 8 documents of the earlier
  test (180 sentences, revised text and graphs) and `test_extra` 10 documents from the new 102 (131).
  `training/sentence_parser/prepare_data.py` reads it and writes `trainsets/sentence/`.

## Sentence level (decisions, 2026-12-09 to 2026-12-11)
1. **Text first (Step 0).** Original spelling instead of the tokenised v1 text (966 sentences);
   headings glued to sentences removed (about 150); 87 real sentences that v1 had lost put back
   from the raw text; sentences whose source lost words removed (S2a).
2. **Guidelines v1.1.** Spellings follow the release (`:possessor`, `country` for nationality,
   `human-settlement`); numbered roles kept (not `:actor`/`:theme`); `-00` only without a frame;
   no `singular` on common nouns; a speech cue needs a speech event; role-agnostic Smatch next to
   plain Smatch for release comparisons.
3. **Revision.** Two Haiku reviews (full and focused), a Sonnet repair, a Haiku verify, and an
   independent Sonnet judge with the final say on held changes (the user's decision). 2,650
   graphs changed automatically, 406 accepted and 302 fixed by the judge; 899 sentences needed
   no change.
4. **Restored sentences.** A bug gave restored sentences with the same anchor the same id; the 17
   wrong graphs were judged again and replaced.
5. **List items and broken splits (2026-12-10).** List lines that are full sentences kept without
   number or bullet (39 sentences: d0295, d0140, d0350, d0459); short noun lists, menu lines and
   headings stay out. 19 sentences cut by the splitter (after "U.S.C.", between a quote and its
   speech tag, inside a title) rejoined from the raw text.
6. **A9 enforced.** A negated event must have a negative strength; the gate checks it now (7
   graphs fixed).
7. **One strength per event.** Every event's `:modal-strength` is in its sentence graph; 474
   missing values were filled during the document level and written back; 4 of 5 strengths the
   document annotators questioned were changed under rule X3, 1 kept.

## Document level (decisions, 2026-12-10 and 2026-12-11)
1. **UMR-shaped modal layer.** Sources are conceivers: `author`, `null-conceiver`, or the person
   who says, thinks or wants (release practice), not the speech event. Strength = the sentence
   graph's value. Attribution verbs added to the rule list: agree, show, accuse, estimate,
   reveal, comment, mention, question, wonder, propose, recommend, declare, emphasize, stress,
   contend, assert, acknowledge, point out (find, note, indicate, demonstrate and conclude were
   tried and dropped: they mostly report facts).
2. **Anchors by rule.** The anchor of every temporal link is computed from the graphs
   (`doc_skeleton.py`): a subordinate event -> the event above it; the first main event of a
   sentence -> the first main event of the previous sentence; a coordinated main event -> the
   main event before it. Only a main event may take another earlier anchor, with the time words
   recorded (39 such overrides). Annotators choose the relation. The tree is therefore the same
   for the same graphs, which the document model can learn.
3. **No document-creation-time node yet.** The release's anchors to the document creation time
   and to dates are mostly deterministic (tense, dates) and will be added by program on top.
4. **Export.** `export_doc_umr.py` writes the release order `(parent :rel child)`; the v1 exporter
   had the temporal links reversed.
5. **Procedure.** Sonnet annotates (validator until it passes) and resolves a program audit
   (`doc_audit.py`: missed pronouns, definite descriptions, addressee chains, same-name groups,
   new speaker links, generic same-event chains, cue sentences); Haiku checks; a Sonnet judge
   decides the flags. The first half was done in two passes (the second one after the anchor
   rule), the second half in one. A multi-sentence quote with the speaker at the end (d0316) uses
   the earliest mention of the speaker, so a conceiver never comes after its events.
6. **Numbers.** 15,247 temporal links (overlap 49%, after 38%, before 12%, contained 1%); 1,500
   coreference chains; 333 same-event chains; 175 cross-sentence cause/condition/contrast links.

## Alignments (2026-12-11)
1. **Method.** Every sentence got word alignments from the rule-based aligner (`pipeline/aligner.py`),
   which needs no model and is deterministic, written by `dataset/code/v2/add_alignments.py`. They are
   silver; reviewed afterwards (point 6).
2. **Format.** Two fields per row of `sentences.jsonl`: `tokens` (the parser's tokenisation,
   punctuation and clitics apart) and `alignment` ({variable: [start, end]}, 1-indexed over `tokens`,
   [0, 0] = not aligned, as in the release). Every node has an entry. The export
   (`export_doc_umr.py`) uses the stored fields.
3. **Coverage.** 43,174 of 55,082 nodes aligned (78.4%), no aligner errors. Unaligned are mostly
   nodes without their own word by design: `name` nodes (the entity takes the words, as in most
   release blocks), abstract `-91`/`-92` predicates, `thing`, implicit persons.
4. **Known accuracy.** Against the release's human alignments: F1 0.79 on aligned nodes
   (precision 0.88, recall 0.72). Pronoun choice is weak: a person node can take a later pronoun of
   the same person ("myself" instead of "I").
5. Independent of the graphs and the document links: nothing else changed.
6. **Review (2026-12-11).** Guidelines written for the purpose: `dataset/guidelines/ALIGNMENT_GUIDELINES.md`
   (AL1-AL15; UMR 0.9 does not define alignments, the rules follow the release's human alignments
   plus marked choices). AL6 (a name node shares its entity's span) applied by program. Then a model
   reviewer (Sonnet) returned corrections only; a program checked them (sentence, variable, old span,
   range) before applying. Pilot on the 10 `test_extra` documents: 272 corrections on 1,690 nodes, all
   accepted by the user after reading them with the graphs (`provenance/alignment_pilot/review.html`).
   The other 190 documents: 7,858 corrections accepted by the checks, 2 rejected, not read by a person.
   Result: 51,708 of 55,082 nodes aligned (93.9%, from 78.4%); 12,255 spans differ from the rule-based
   aligner. `alignment_source` = "rule+review". Cost about 8.5M agent tokens. Possible graph problems
   noticed on the way (about 380) are listed in the two `REVIEW.md` files, not acted on.

## Cost
About 58M agent tokens for the sentence level, about 30M for the document level (pilot, two
passes on the first half, one on the second).

## Open
- DL5: whether the report calls the document layer silver or model-verified.
- The document-creation-time and date anchors (by program).
- The train/dev/test split of the new documents and retraining.
- Optional: the user's verdicts on the 39-item quality sample (`provenance/reviews/quality_sample.md`).
