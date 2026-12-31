# data: what is here and how it became consistent

**The current data is `v3/`** (`v3/README.md`): `v3/reviewed/` is the 200 revised documents (v2 with every later correction) and 150 documents of the expansion reviewed by models and `v3/expansion/` the other 569 new documents parsed by the models and cleaned (silver, not reviewed by a person; 50 of them reviewed by models); `v3/blind_sample/` measures both. **`v2/` is frozen**: the 200 documents as v2 was built (how it was made and every decision: `v2/DECISIONS.md`). `v1/` and `frozen_40_v0/` are the earlier versions, kept for comparison.

| folder | what |
|---|---|
| `v3/` | current: `reviewed/` (350 documents, 7,599 sentences), `expansion/` (569 documents, 12,635 sentences), `blind_sample/` |
| `v2/` | frozen v2 (200 documents) |
| `v1/` | v1 (99 documents) and its document level |
| `frozen_40_v0/` | the first 40 documents as first accepted, read-only |
| `ATTRIBUTION.jsonl` | source, link and licence of every document in v1, v2 and v3 (919); written by `../code/v2/make_attribution.py`; licence terms in `../LICENSE.md` |

The v2 table below describes `v2/`; v3's files have the same format.

| path | what | counts (from the files) |
|---|---|---|
| `v2/sentences.jsonl` | **v2 sentence graphs**, all documents in id order: `doc_id`, `sent_id`, `set`, `text` (original spelling), `graph`, `source_id`, `v2_changes`, `text_changes` | 200 documents, 4,362 sentences; all pass the v1.1 gate |
| `v2/documents.jsonl` | **v2 document level**, one row per document in id order: `doc_id`, `set`, `source`, `sentence_ids`, `doclevel` (temporal, anchor_overrides, modal, coref, same_event, relations) | 200 documents; all pass `code/v2/validate_doc_v2.py` |
| `v2/provenance/` | the records of how v2 was made: the first parse of the 102 new documents, the text-cleaning report of the 98 old ones, one ledger per level, the review samples | |
| `v1/clean_docs.jsonl` | v1: the sentence graphs: one row per sentence (`doc_id`, `sent_id`, `set`, `text`, `graph`, `changes`) | 99 documents, 2,271 sentences; all pass the gate |
| `v1/old40/`, `v1/new20/`, `v1/new40/` | the three sets behind it, plus `review_changes.tsv` (before and after of the sentences changed by the audit-and-fix pass) | old40 628 + 66 + 170 (train, dev, ours_test); new20 524; new40 883 |
| `v1/doclevel/d*.json` | v1: the document-level links of each document (temporal, modal, coreference, same-event, relations) | 99 files |
| `frozen_40_v0/` | the first 40 documents as we first accepted them, **read-only** (`SHA256SUMS`); the reference for comparing with the first parser | 628 + 66 + 170 |

The texts come from `../corpus/` (all downloaded texts). Trainer-ready copies are in `../../trainsets/`.

## What we iterated for v1 (in order; v2: `v2/DECISIONS.md`)
Every row says what we did, with which tool, and what the files show. Our scripts are in `../code/`; the ones that need intermediate files that are no longer in the repository are marked historical in `../code/README.md`.

| # | iteration | tool | what the files show |
|---|---|---|---|
| 1 | **Texts**: fetch open-licence documents, clean them (drop maths, markup, tables) | `corpus/fetch_texts.py`, `build_corpus.py` | 490 documents kept, 36 removed with the reason |
| 2 | **First graphs**: a parser proposes a graph per sentence. The first 40 documents came from the BART baseline trained on the UMR release; Qwen3-1.7B + LoRA, trained on those 40, parsed the other 59 | `training/sentence_parser/predict.py` | 1,418 sentences parsed for the 60 first-pass documents (59 are kept) |
| 3 | **Deterministic rules**: spellings, aspect on abstract predicates, forbidden wrappers such as `say-01` without a speech cue | `code/improve/conform.py` | sources `parser+rules` (new20 359 of 524 sentences, new40 682 of 883) |
| 4 | **Structure gate**: a program with no model that rejects invalid roles, missing aspect, unknown senses, `umr-unknown`, modal or aspect on the wrong node | `code/gate/check.py` | the final 2,271 sentences all pass |
| 5 | **Judge and repair** on flagged sentences only: a judge model lists closed errors, a repairer proposes a graph, and we accept it only if the gate passes, no frame, `:ARGn` or modal is lost, and the graph stays close to the old one (Smatch >= 0.80) | `code/improve/judge.py`, `repair_loop.py` (glm-5.3-flash) | sources `judged` (new20 165, new40 144) |
| 6 | **Gate-only repair** of what still failed the gate | `code/improve/gate_repair_glm.py` | sources `+glm` (new40 31 + 26 sentences) |
| 7 | **No `umr-unknown`**: we filled a worksheet of 104 placeholder nodes; yes/no questions became `:mode interrogative` alone; we replaced or dropped wh-word placeholders | `unknown_worksheet.py`, `apply_unknown.py`, `fix_polar_unknown.py`, `drop_bare_placeholders.py` | status `unknown_assigned` (new20 10, new40 13 sentences) |
| 8 | **Hand fixes** of what the gate still rejected | `manual_fixes.py` | tag `manual_v1` on 72 sentences |
| 9 | **Long-context audit**: a model reads a whole document and returns only rule violations; a second model confirms each one; only confirmed ones are repaired | `audit_long.py`, `verify_fix.py` | tag `fix_v1` on 85 sentences |
| 10 | **Second opinions**: two models propose a fix and we apply it only if both pass the rules and agree (`conciliate.py`, 6 sentences); a second model confirms findings both audits raised (`consult_findings.py`, 15); a light agent repairs `role_not_in_frame` (`agent_tools.py`, 67) | see names | tags `concil_v1`, `consult_v1`, `agent_v1` |
| 11 | **Name spacing**: we removed spaces inside quoted names copied from tokenised text | `strip_name_spaces.py` | tag `strip_v1` on 53 sentences |
| 12 | **Document-level links**: a model annotates each whole document from its sentence graphs; a second model repaired the files the first got wrong (cycles, modal-tree problems); a validator checks the links | `code/doclevel/annotate_doc.py`, `validate_doc.py` | 66 files by gemini-3.5-flash-lite, 33 by glm-5.3-flash; 40 of the 99 still list validator problems, so 95 are used for training |

## Result of the iterations (counted from the files)
- 274 of the 2,271 sentences carry a tag of steps 8 to 11 (`changes` in `clean_docs.jsonl`); the 40 old documents changed 58 graphs since they were frozen (45 in train, 2 in dev, 11 in test).
- What a person checked: we reviewed the 20 `new20` documents and part of `old40` ourselves and accepted graphs proposed with Gemini's help (marked sentence by sentence in the file that `graph_editing` keeps as its test fixture). We do not claim that a person checked every sentence of the 99 documents; do not quote a score as "against reviewed graphs" without checking which sentences it covers.
- We measured at the time of steps 5 and 9 on 123 sentences of 5 reviewed documents: the start graphs scored Smatch 0.707, one judge run 0.776, the consensus of three runs 0.778 (1 point is noise); agreement between runs predicted quality (>= 0.95 agreement gave 0.850, below 0.85 gave 0.709). The judge is not deterministic (30 graphs judged twice changed verdict in 7), and the long-context audit was noisy (the verifier confirmed 1 of 29 findings on documents read by hand). We archived those test outputs, so the numbers cannot be re-run from here.
- The gate is a structure check: passing it does not mean the meaning is right.

## Not here any more
The intermediate files of these iterations (first parses, judge and repair work files, audit and fix files, backups of each edit) and the older versions of the data (`current`, `new_docs`, `exports`) we archived outside the repository, with a `MANIFEST.md` that lists every path.
