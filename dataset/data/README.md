# data: what is here and how it became consistent

| path | what | counts (from the files) |
|---|---|---|
| `v1/clean_docs.jsonl` | **the final sentence graphs**: one row per sentence (`doc_id`, `sent_id`, `set`, `text`, `graph`, `changes`) | 99 documents, 2,271 sentences; all pass the gate |
| `v1/old40/`, `v1/new20/`, `v1/new40/` | the three sets behind it, plus `review_changes.tsv` (before and after of the sentences changed by the audit-and-fix pass) | old40 628 + 66 + 170 (train, dev, ours_test); new20 524; new40 883 |
| `doclevel/d*.json` | the document-level links of each document (temporal, modal, coreference, same-event, relations) | 99 files |
| `frozen_40_v0/` | the first 40 documents as first accepted, **read-only** (`SHA256SUMS`); the reference for comparing with the first parser | 628 + 66 + 170 |

The texts come from `../corpus/` (all downloaded texts). Trainer-ready copies are in `../../trainsets/`.

## What we iterated (in order)
Every row says what was done, with which tool, and what the files show. The scripts are in `../code/`; the ones that need intermediate files that are no longer in the repository are marked historical in `../code/README.md`.

| # | iteration | tool | what the files show |
|---|---|---|---|
| 1 | **Texts**: fetch open-licence documents, clean them (drop maths, markup, tables) | `corpus/fetch_texts.py`, `build_corpus.py` | 490 documents kept, 36 removed with the reason |
| 2 | **First graphs**: a parser proposes a graph per sentence. The first 40 documents came from the BART baseline trained on the UMR release; the other 59 were parsed by Qwen3-1.7B + LoRA trained on those 40 | `training/sentence_parser/predict.py` | 1,418 sentences parsed for the 60 first-pass documents (59 are kept) |
| 3 | **Deterministic rules**: spellings, aspect on abstract predicates, forbidden wrappers such as `say-01` without a speech cue | `code/improve/conform.py` | sources `parser+rules` (new20 359 of 524 sentences, new40 682 of 883) |
| 4 | **Structure gate**: a program with no model that rejects invalid roles, missing aspect, unknown senses, `umr-unknown`, modal or aspect on the wrong node | `code/gate/check.py` | the final 2,271 sentences all pass |
| 5 | **Judge and repair** on flagged sentences only: a judge model lists closed errors, a repairer proposes a graph, accepted only if the gate passes, no frame, `:ARGn` or modal is lost, and the graph stays close to the old one (Smatch >= 0.80) | `code/improve/judge.py`, `repair_loop.py` (glm-5.3-flash) | sources `judged` (new20 165, new40 144) |
| 6 | **Gate-only repair** of what still failed the gate | `code/improve/gate_repair_glm.py` | sources `+glm` (new40 31 + 26 sentences) |
| 7 | **No `umr-unknown`**: a worksheet of 104 placeholder nodes was filled; yes/no questions became `:mode interrogative` alone; wh-word placeholders were replaced or dropped | `unknown_worksheet.py`, `apply_unknown.py`, `fix_polar_unknown.py`, `drop_bare_placeholders.py` | status `unknown_assigned` (new20 10, new40 13 sentences) |
| 8 | **Hand fixes** of what the gate still rejected | `manual_fixes.py` | tag `manual_v1` on 72 sentences |
| 9 | **Long-context audit**: a model reads a whole document and returns only rule violations; a second model confirms each one; only confirmed ones are repaired | `audit_long.py`, `verify_fix.py` | tag `fix_v1` on 85 sentences |
| 10 | **Second opinions**: two models propose a fix and it is applied only if both pass the rules and agree (`conciliate.py`, 6 sentences); a second model confirms findings both audits raised (`consult_findings.py`, 15); a light agent repairs `role_not_in_frame` (`agent_tools.py`, 67) | see names | tags `concil_v1`, `consult_v1`, `agent_v1` |
| 11 | **Name spacing**: spaces inside quoted names copied from tokenised text were removed | `strip_name_spaces.py` | tag `strip_v1` on 53 sentences |
| 12 | **Document-level links**: a model annotates each whole document from its sentence graphs; the files it got wrong (cycles, modal-tree problems) were repaired by a second model; a validator checks the links | `code/doclevel/annotate_doc.py`, `validate_doc.py` | 66 files by gemini-3.5-flash-lite, 33 by glm-5.3-flash; 40 of the 99 still list validator problems, so 95 are used for training |

## Result of the iterations (counted from the files)
- 274 of the 2,271 sentences carry a tag of steps 8 to 11 (`changes` in `clean_docs.jsonl`); the 40 old documents changed 58 graphs since they were frozen (45 in train, 2 in dev, 11 in test).
- What a person checked: the 20 `new20` documents and part of `old40` were reviewed by the user, who accepted graphs proposed with Gemini's help (marked sentence by sentence in the file that `graph_editing` keeps as its test fixture). No claim is made that a person checked every sentence of the 99 documents; do not quote a score as "against reviewed graphs" without checking which sentences it covers.
- Measured at the time of steps 5 and 9 on 123 sentences of 5 reviewed documents: the start graphs scored Smatch 0.707, one judge run 0.776, the consensus of three runs 0.778 (1 point is noise); agreement between runs predicted quality (>= 0.95 agreement gave 0.850, below 0.85 gave 0.709). The judge is not deterministic (30 graphs judged twice changed verdict in 7), and the long-context audit was noisy (the verifier confirmed 1 of 29 findings on documents read by hand). Those test outputs are archived, so the numbers cannot be re-run from here.
- The gate is a structure check: passing it does not mean the meaning is right.

## Not here any more
The intermediate files of these iterations (first parses, judge and repair work files, audit and fix files, backups of each edit) and the older versions of the data (`current`, `new_docs`, `exports`) are archived outside the repository, with a `MANIFEST.md` that lists every path.
