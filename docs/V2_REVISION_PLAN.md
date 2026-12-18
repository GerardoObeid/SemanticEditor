# v2: revising 200 documents to gold

Status: **sentence level done** (2026-12-10): `v2/sentences.jsonl`, 200 documents, 4,362 sentences (list items restored and split sentences rejoined, 2026-12-10), all pass the v1.1 gate (with A9 enforced). Document level DONE (v1.2, 2026-12-11): `v2/doclevel/`, 200 documents, all validated, rule anchors (doc_skeleton.py), strengths shared with the sentence graphs.

## 1. Where the data goes

v1 and `frozen_40_v0/` are not touched. Everything new lives in `dataset/data/v2/`:

| path | what | who writes it |
|---|---|---|
| `v2/old98/sentences.jsonl` | the 98 old documents (d0012 dropped), original spelling restored; graphs still v1. Fields of v1 plus `text_v1` and `text_changes` | Step 0, done |
| `v2/old98/text_report.tsv`, `missing_pieces.jsonl` | every text change with its reason; raw passages that are not in v1 (186; 70 read as real sentences) | Step 0, done |
| `v2/new102/` | the 102 new documents: split, parsed with the current adapter, not repaired | parser session |
| `v2/work/` | queues of items to check, every model answer, the ledger of applied changes | the workflow |
| `v2/review/` | what needs a person: disagreements, low-confidence repairs, the audit sample | the workflow, then us |
| `v2/sentences.jsonl` | **the final sentence graphs of all 200 documents** | the workflow |
| `v2/doclevel/d*.json` | **the final document-level links** | the workflow |

Texts are fixed in place (the `text` field); graphs are only replaced through the gate, and every
change is a ledger row (sentence, check, before, after, who decided).

The 170 frozen test sentences stay as they are. Their revised copy is reported next to them, so
the old and new numbers stay comparable.

## 2. What is wrong, and where we learned it

Four sources, not just the two annotating models: (a) counts over v1, (b) the current parser's
errors on our 170 test sentences, by type, (c) the parser on 60 sentences of the UMR release gold
(shared-task English test), (d) the training logs.

### Text (Step 0)
| problem | size | fix |
|---|---|---|
| tokenizer spacing added by our pipeline (`House 's`, `do n't`) | 980 of 2,240 old sentences | DONE: raw spelling restored |
| headings glued to sentences, markdown | 176 sentences; 39 graphs encode the heading | DONE for the text; the 39 graphs are queued |
| real sentences dropped between raw and v1 | 70 in 50 documents | queued: restore, parse, check |
| holes left by the source (stripped names and values) | ~13 sentences in 7 documents (d0151, d0193, d0156, d0347, d0252, d0073) | queued: confirm, then drop the sentence |
| d0012 (CNN/White House, most outlet names stripped) | 1 document | DONE: dropped; new documents replace it |

### Sentence graphs
| # | problem | evidence | type of fix |
|---|---|---|---|
| S1 | `-00` sense although PropBank has frames (`bring-00`, `set_up-00`, `abortion-00`) | ~200 in v1 (135 new40, 64 new20); 9 extra `-00` in test predictions | Haiku picks the roleset from the frame descriptions |
| S2 | made-up abstract predicates (`and-91`, `also-91`, `own-91`, `have-a-91`) | ~20; the gate skips every `-91/-92` | rule + gate check |
| S3 | copular sentences done three ways: `identity-91` / `have-mod-91` / `have-role-91` | test: 11 `identity-91` missed, 9 `have-mod-91` extra; per 100 sentences `identity-91` 3.4 in old40 vs 1.4 in new40, `have-mod-91` 3.6 vs 7.7 | **policy** + Haiku classifies each copula |
| S4 | wrong slot in abstract predicates (`have-org-role-92` for "had the opportunity", a person in the organization slot) | 19+ of 183 | Haiku flags, Sonnet repairs |
| S5 | argument swaps (`:ARG1`↔`:ARG2`, `:ARG0`↔`:ARG1`) and `:topic`/`:mod`/`:poss` | 111 role errors on test, ~33 ARG swaps | Sonnet reading check with the frame file |
| S6 | eventive nouns: noun vs predicate (`plan` vs `plan-01`, `show` vs `show-04`, `name` vs `name-01`), extra `thing` | 97 sense errors on test; 37 extra `thing` | **policy** + Haiku per item |
| S7 | hedges flattened to full-affirmative | test: 23 partial/neutral predicted as full; full-affirmative is 78.5% in old40 train but 85.1% in new40 | cue list finds candidates, Haiku decides |
| S8 | modal-strength missing on events / put on non-events | test: 14 missing, 11 on non-events | rule (event list) + gate |
| S9 | habitual under-marked; `performance` over-used | test: 18 habitual predicted as performance/activity; 11.4% habitual in test vs 3.8% in new40 | cue list + Haiku |
| S10 | `:refer-number` on common nouns, applied at random | ~17% of common nouns in every set; test: 22 extra `plural` | **policy**, then a rule |
| S11 | names: articles inside (`"The"`), invented (`"Same" "Name"`), accents lost (`Sao` for São) | 62 articles; 126 name strings not in the text, mostly fine (Ukrainian → `Ukraine`) | rule for accents and articles; Haiku for the rest |
| S12 | wrong entity type (`company` vs `organization`, missed `ethnic-group`, `computer-program`) | test: 13 organization, 10 ethnic-group, 21 computer-program missed | Haiku with the type list |
| S13 | meaning errors no check can name | only a reading finds them (e.g. d0011-s001) | Sonnet reads every sentence; Haiku reads it independently |

| S14 | entity types differ from UMR: we write `nationality` (124 in v1) where the release has `person` + `:mod country`; `city` (136) where it has `human-settlement` | release sample: 32 `person` and 5 `human-settlement` missed, 9 `nationality` extra | **policy** (align, or convert at export) |
| S15 | reported speech: the release uses `say-91` and `:quote`; v1 has neither (0 uses), although 43 sentences quote speech | release sample: 10 `say-91`, 8 `say-01`, 25 `:quote` missed | **policy**; if adopted, Haiku finds the speech, Sonnet rewrites |

What the release sample (60 random sentences of the shared-task English test, 6–30 words, seed 0)
adds. Convention differences we keep on purpose: Stage-1 roles (the release has 43 `:actor`,
36 `:theme`, 20 `:undergoer`), no `:wiki`, `:modal-strength` on every event (the release marks
94 against our 196). Real gaps that confirm the rows above: 12 `-00` senses (S1), 11 extra
`have-org-role-92` (S4), adjective and noun predicates (`high` vs `high-02`, `scandal` vs
`scandal-01`, S6), `performance` for `activity`/`state` (S9). New ones: S14 and S15. Also,
v1 writes `:poss` (828 times) where UMR writes `:possessor`; the export converts it, so this one
needs no change in the data.

### Document level
| # | problem | evidence | fix |
|---|---|---|---|
| D1 | files that fail their own validator | 75 problems in 99 files | redo; accept only with zero problems |
| D2 | modal layer copies the sentence values; 4 of the 23 differences are errors | 7,560 links, 91% author | values from the sentence graph (rule) |
| D3 | missing attribution (complement of say/think/believe under the author) | 32 of 131 | rule finds candidates, Haiku confirms |
| D4 | coreference recall and two annotator styles | 92 of 288 repeated names unchained; Gemini 28.9 vs GLM 37.6 mentions per document; test F1 0.41 vs dev 0.70 | rule candidates + Haiku per pair, Sonnet merges chains |
| D5 | temporal links look like "link to the previous event" | 71% inside one sentence, 56% `overlap` | Sonnet per document, Haiku checks against tense and aspect |
| D6 | links on wrong nodes (built on sentence errors) | e.g. d0011 cause → `s1h` | redo after the sentence graphs are final |

### What the training logs say
- Sentence parser: dev loss lowest at epoch 2 (0.208), then up to 0.304 while dev Smatch still
  rises. That is the pattern of labels that disagree with each other (S1, S3, S6, S7, S9, S10).
- Document model: modal barely above the "all full-affirmative" baseline (D2); coreference
  0.70 dev vs 0.41 test (D4).

## 3. The standard: guidelines v1.1

Approved 2026-12-09 and written into `dataset/guidelines/OUR_GUIDELINES.md` (version 1.1; the
last section lists every change). One principle: **meanings follow the UMR guidelines, spellings
follow the release.**

| problem | rule in v1.1 | new or enforced |
|---|---|---|
| S3 copula | C24 (property `have-mod-91`, category `have-role-91`, specific referent `identity-91`); predicates outside 3.5 invalid | enforced (+ gate check) |
| S6 eventive nouns | C3: an event nominal takes its frame (`abortion` = `abort-01`) | clarified |
| S1 `-00` | C11: invalid when the lemma has a roleset | new gate check |
| S10 `:refer-number` | A10: `plural` on every plural common noun, never `singular` on common nouns | tightened |
| S11 names | C20: accents kept, no article unless official, non-names never `:name` | new |
| text holes | S2a: drop the sentence; replace the document above 20% | new |
| S14 entity types | C18 nationality = `country`; C21 release names (`human-settlement`) | changed |
| S15 reported speech | DEP-28: with a cue, the speech event MUST be written | tightened |
| roles | R1: numbered roles only (the release mixes in `:actor`/`:theme`; not adopted) | unchanged |
| `:poss` | R11/DEP-11: `:possessor`, as the release and the validator | changed |
| release comparison | section 10: plain and role-agnostic Smatch | new |

Deterministic renames (no model): `:poss` → `:possessor` (828), `nationality` → `country` (124),
`city` → `human-settlement` (136), `singular` removed from common nouns, made-up abstract
predicates, articles and accents in names.

## 4. The workflow

Every model answer is a file; only a script applies changes, and only if the gate passes.

| stage | what | who | output |
|---|---|---|---|
| A | build the queues: one JSONL per check (S1–S13, text, D1–D6), with the sentence, the graph and the evidence the model needs (frame descriptions, cue words, the policy text) | scripts | `v2/work/queue_*.jsonl` |
| B | narrow checks, closed answers: pick a roleset, a strength, an aspect, a copula type, yes/no for a hole, a heading, a coreference pair | **Haiku**, two independent runs per item | answers per run |
| C | agreement → applied by the script; disagreement → **Sonnet** decides; structural repairs (S4, S5, S13, the 39 heading graphs, restored sentences) → **Sonnet** writes the graph, **Haiku** checks it against the text | Sonnet, Haiku | ledger rows |
| D | apply: gate + the Phase 0 checks + no frame, `:ARGn` or modal lost unless that was the fix + Smatch to the old graph ≥ 0.6 unless the repair says why | script | `v2/sentences.jsonl` |
| E | document level, after the sentences are final: Sonnet annotates each document with one prompt (all 200, so one style); rules fill modal values and attribution candidates; Haiku checks coreference pairs and temporal links; validator must report zero problems | Sonnet, Haiku, scripts | `v2/doclevel/` |
| F | people: everything Sonnet marks as unsure, plus a random 10% of documents | us | `v2/review/` |

Before stage A, **Phase 0**: tighten the gate (abstract predicates from a list, `-00` when frames
exist, names against the text, modal only on events, the three policies) and the document
validator (zero problems to accept).

**Pilot first.** Run A–F on 10 documents, five of them ones we already reviewed by hand (new20).
On those five we can count how often the workflow changes something that was right. We tune
prompts on the pilot, then run the other 190 in waves of about 40 documents.

## 5. What "gold" means here

A sentence counts as gold when (1) it passes the v1.1 gate and the text-graph checks, (2) every
reviewer finding was settled by the repairer (Sonnet) with a verifier check (Haiku), and every
change that was held back (repairer unsure, verifier objection, large change, a gate failure with
no repair) was decided by an independent judge (Sonnet, small context: accept, fix or reject),
and (3) Sonnet read every sentence once. Decided 2026-12-09: the judge has the final say; held
items are not queued for a person, because in the pilot the person agreed with nearly all
repairs checked. Every judged item is kept in `monitor.jsonl` for reading at any time. The report
gives this definition and the person's agreement on the pilot sample as the quality figure.

## 6. Document level (plan, 2026-12-10; ready, not started)

**Ready to run (guidelines v1.2, amendment 2026-12-10).** Rules for the agents:
`dataset/guidelines/DOC_REVIEW_SHEET.md`. Run order:
1. `venv/bin/python dataset/code/v2/doc_prepare.py dataset/data/v2/work/doc_ready --all` (done for
   the current 4,362 sentences; redo it if a sentence graph changes).
2. Workflow `dataset/code/history/workflow_doclevel.js` (pass the script inline), args `{work, docs}`;
   all 200 documents, the 6 pilot documents included (the pilot used the 1.1 rules). About 38M
   tokens.
3. `venv/bin/python dataset/code/v2/doc_apply.py dataset/data/v2/work/doc_ready`: writes
   `v2/doclevel/<doc>.json`, writes the filled-in strengths back into the sentence graphs (DL6),
   queues `v2/review/doc_sentence_flags.jsonl`.
4. Sentence judge on the queued flags (as the final-flags pass), then `doc_prepare --assemble` again
   for the documents whose graphs changed, so both levels agree.
5. Export: `dataset/code/v2/export_doc_umr.py` (release order, DL11).

What changed from the plan below after the pilot and the comparison with the release: modal sources
are conceivers (the speaker entity, `null-conceiver`), not speech events; one strength per event,
the sentence graph's (474 events have none and get it here); the v1 exporter wrote temporal links
reversed; anchor rules for phasal verbs, past perfect, order words and how-to steps.
Still open: DL5 (silver or model-verified). Decided: the release's document-creation-time and
time-expression anchors are added later by program (tense, dates), not by the agents.

### What is done by rules (no model)
| part | rule | how |
|---|---|---|
| modal strength of every event | DL3, DL6 | copied from the sentence graph's `:modal-strength`; an event without one gets a model decision |
| modal source candidates | DL3 | an event that is (directly or through `:ARG1`/`:ARG2` chains) the content of a speech or belief event of the same sentence (say, tell, think, believe, claim, report, announce, hope, want, fear, expect...) gets that event as candidate source; every other event's source is `author` |
| coreference candidates | DL4 | the same name with the same type in two sentences; a pronoun-like `person`/`thing` node and the entities of the earlier sentences with matching number and person |
| discourse-cue candidates | DL7 | sentence pairs whose second sentence starts with a cue (so, therefore, however, as a result, but, because of this...) |
| structure | DL1-DL4, DL7, DL8 | `validate_doc.py`, now reading the v2 graphs; a file is accepted only with zero problems |

### What models do
| stage | model | what |
|---|---|---|
| A. annotate | Sonnet, one document per agent (long documents in windows of about 15 sentences that see the earlier sentences' nodes and links, rule DL9) | the temporal tree (every event one link: before, after, overlap, contained), coreference and same-event chains, the confirmed modal sources, the DL7 links with their cue; starts from the rule-made parts |
| B. validate | script | DL1-DL4, DL7, DL8; problems go back to the annotator in the same agent until zero |
| C. check | Haiku, one document per agent | reads the links against the text and flags only errors: a temporal relation that contradicts tense, aspect or a time word; a chain that joins two different entities; a missed chain for a repeated name; a source that is not the speaker; a DL7 link without a real cue |
| D. judge | Sonnet, small context (only the flagged links with their sentences) | accept the flag and fix the link, or keep it; re-validated |
| E. apply | script | `v2/doclevel/<doc>.json` + a ledger and a monitoring log, as at sentence level |

### What the temporal links should look like
The v1 links were mostly "link to the previous event" with `overlap` as default (56%). The prompt
asks for the anchor a reader would use: a subordinate event links to the event that governs it in
its sentence; the main event of a sentence links to the main event it follows or overlaps in the
story (usually of the previous sentence, but the earlier event a time word points to when there is
one); `overlap` only when the two events really share time, not as a default.

### Pilot
6 documents of different kinds and sizes (a news report with reported speech, a story, a how-to,
an encyclopedia page, one long document in windows, one from the old test set). We measure cost,
the share of links the checker flags, and you read a sample of links (as at sentence level).

### To decide
- DL5 says the document layer is silver and never gold. With the same procedure as the sentence
  level (annotator, checker, independent judge, validator), the report can call it
  model-verified under the definition of section 5, or keep the word silver. Your call; the
  guideline line changes accordingly.

## 7. Then
Retrain both adapters once on v2 with the same configuration, and score on the frozen test, on
the revised test, and on the 60-sentence release sample.
