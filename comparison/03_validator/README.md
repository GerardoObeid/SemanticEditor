# 03 Official validator (UFAL `validate.py`) on our v2 documents and on the UMR release gold

Descriptive, run 2026-12-12/13; no decision rule was written before running (exploratory). `venv/bin/python comparison/03_validator/run.py --n 0`
(`--n 30` for a seeded sample). Output: `results/2026-12-10/03_validator/validator_n0.json` and `ours_sentence_level_messages.txt` (every sentence-level message of ours: a worklist for the dataset session).

How it is made comparable: our v2 documents are written sentence by sentence in the public layout (the dataset's own tokens and alignments, `:poss` -> `:possessor`, an EMPTY document-level block).
The release side is ONLY the gold sentences that `umr_curated/data/documents_gold.jsonl` keeps (416 sentences, 88 documents), taken from the raw files in `umr_data/data/english`, with the same layout-only normalisation (blank lines).
(A first run validated every sentence of those files, 4,090, which includes non-gold ones: wrong, discarded.) 'Format' messages are not compared (raw layout); 'Document' messages are not comparable either
(the release annotates document level, our export leaves it empty).

| validator message (per 1,000 sentences) | ours v2 (4362 sent., 200 docs) | release gold (416 sent., 88 docs) |
|---|---|---|
| Sentence cycle | 55 | 106 |
| Sentence unknown-node-id | 11 | 43 |
| Sentence missing-attribute | 8 | 1188 |
| Sentence repeated-relation | 6 | 12 |
| Sentence unexpected-value | 6 | 522 |
| Sentence skipped-op-relation | 1 | 22 |
| Warning sentence-level-modal-strength | 3547 | 755 |
| Warning unaligned-token | 6429 | 7200 |
| Alignment missing-alignment | 0 | 2870 |
| Document missing-temporal | 3555 | 2043 |
| Format trailing-whitespace | 0 | 2329 |
| **all 'Sentence' errors** | **87** (381) | **1935** (805) |
| docs with no Sentence/Alignment error | 75 of 200 | 51 of 88 |

Reading (carefully):
- On the validator's sentence-level checks the release gold has far more errors per sentence than ours, mostly **missing `:aspect` on events** (1,188 per 1,000 sentences; consistent with the 57 % aspect coverage measured earlier),
  `:wiki` and other values the validator rejects, and missing alignments. Ours has almost none of those by construction (no `:wiki`, `:aspect` required by our gate).
- **Real issues of ours, to clean:** graph cycles (242 messages; 'use inverted relations'), variables used before they are defined (49), 33 events without `:aspect`, 28 repeated relations, 26 unexpected-value cases (6 `:timezone` strings, 1 `:weekday` atom, 4 `:li` atoms, 15 numbered roles with a bare value), 3 skipped `:op`.
  The release gold has these too, at equal or higher rates (cycles 106 vs 55 per 1,000), so they look like a pattern the guidelines should settle, not a flaw unique to us.
- Our warnings are dominated by our own choices: `:modal-strength` in the sentence graph (deprecated by the official guidelines; ours 3,547 per 1,000 sentences, release 755) and unaligned function words.
- Documents without any sentence-level error: 75 of 200 (ours) against 51 of 88 (release gold). Not comparable: our documents average 22 sentences, the release's gold documents 4.7, so ours have more chances to contain one error.
- Not shown: that our graphs are more correct. The validator checks form and required attributes, not meaning; our export is built by us, with the dataset's own alignments; the release sample is small (416 sentences).

## About the "cycle" messages (checked 2026-12-13)
The validator follows every relation in the direction it is WRITTEN (an inverted relation such as `:ARG0-of` is an ordinary arrow there) and flags a node that can reach itself (`:quote` and `:modal-predicate` excepted).
Counting sentences (not messages), written direction against meaning (inverse relations un-inverted):
- ours v2 (4,362 sentences): 161 flagged as written; 62 are cycles in the meaning too; 99 only because of the written inversion.
- release gold (410 sentences): 27 flagged as written; 2 in the meaning; 25 only because of the written inversion.
Written-only cycles are relative clauses that point back to their head ("the locals who shared *their* favourite spots": `person :ARG0-of (share :ARG1 (spot :possessor person))`).
The 62 genuine cycles of ours are a subordinate clause that also takes the main event or the coordination as an argument: `:purpose`+`:ARG0` (13), `:condition`+`:ARG1` (9), `:manner`+`:ARG1` (7), `:temporal`+`:ARG1` (7), `:cause`+`:ARG0` (3), `:condition`+`:ARG0` (3), ... Example d0039-s036 ("Send messages, write letters, or arrange voice chats if allowed by parents"):
`or :condition allow-01`, `allow-01 :ARG1 or`. Fix list for the dataset session; the guideline should say what to point to (the participant, or one conjunct) when a clause modifies a coordination and also takes it as argument.


## 03c Per-sentence findings for v3 planning (2026-12-13; read-only on dataset/data/v2)
`findings.py` writes `findings_v2.json` and `FINDINGS_v2.md` (doc_id, sent_id, node, what, rule, fix, confidence). Counts: 312 findings. Real loops (meaning direction) 61 sentences and 105 validator artefacts from inverted `-of` (166 flagged; the earlier hand analysis gave 62 and 99 of 161, a small difference in how a sentence is counted); 49 variables used before their definition (all defined later: mechanical); 33 events without `:aspect` (none abstract: all need an annotator); 28 repeated relations; 26 unexpected values (6 timezone, 1 weekday, 4 `:li`, 15 numbered role with a bare value); 3 `:op2` without `:op1`; plus 7 date/number findings from reading candidates (1 clear graph error "8:40 p.m." written 08:40).

## 03d Validator re-run on v3 (2026-12-13; `run.py --n 0 --ours dataset/data/v3/sentences.jsonl --suffix _v3`)
Files: `validator_n0_v3.json`, `ours_sentence_level_messages_v3.txt` (the side label inside the JSON still reads "ours (v2)"; the data is v3). Sentence-level messages 381 -> 322: exactly the 59 expected ones are gone (unknown-node-id 49 -> 0, skipped-op-relation 3 -> 0, unexpected-value 26 -> 19) and none was added (compared by document, sentence and tag). One unaligned-token warning also disappeared. Still open: cycles 242 messages, missing :aspect 33, repeated relations 28, unexpected-value 19.

## 03e Validator and TGF on the polished v3 (2026-12-13)
`run.py --n 0 --ours dataset/data/v3/sentences.jsonl --suffix _v3_polished`; TGF with `02_tgf_on_data/score_file.py` into `results/2026-12-10/04_v3_polished/`. Sentence-level messages 322 -> 199 (124 removed, 1 added: d0350-s023 `:op2` without `:op1`). Cycle messages 242 -> 169 (all validator artefacts: no real loop in meaning direction, 97 sentences flagged in written direction). TGF-core 0.898 [0.887, 0.907], unchanged; quantity F 0.827 -> 0.825 (step numbers now `:ord`, and ordinal values are not counted on the graph side under rules 1.1).

## 03f Validator and TGF on the audited v3 (2026-12-13)
Sentence-level messages 198 -> 198 (0 removed, 0 added; warnings +3 modal-strength, -4 unaligned-token, +3 document missing-temporal). TGF-core 0.898 [0.887, 0.907] unchanged; quantity F 0.825 -> 0.824 (clock times written as `:time "hh:mm"` strings are not read by the number category of rules 1.1). Files: `validator_n0_v3_audit.json`, `results/2026-12-10/04_v3_audit/`.
