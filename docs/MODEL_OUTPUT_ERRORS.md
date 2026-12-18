# Malformed graphs written by the sentence parser

Recorded 2026-12-17 from the Kaggle run `our-v3-919-8ep-sentence-train` (Qwen3-1.7B + LoRA r32, 8 epochs, the
919-document dataset `umr-our-v3-919`: 19,046 train, 435 dev, 868 test sentences). Downloaded to
`models/sentence_parser/2026-12-16_our_v3_919_8ep/` (log: `our-v3-919-8ep-sentence-train.log`; predictions:
`sentence_run/predictions.jsonl`, `sentence_run/dev_evolution.jsonl`).

**Summary.** The errors in the log come from what the MODEL writes, not from the data. Smatch never fails on a
gold graph. We found three kinds. Their effect on the final score is small (see "Effect"). The fix is still to
be made (owner: Gerardo).

## What the log shows

Smatch prints these while scoring dev after each epoch:

| log line | meaning |
|---|---|
| `Error processing (a / ...)` | Smatch could not read a predicted graph (a role without a target: PENMAN accepts it, Smatch does not) |
| `Error in processing; part len < 2 (a / ...)` | the same, for a role followed directly by another role |
| `Error in parsing amr N: None ... 'NoneType' object has no attribute 'strip'` | the prediction was `None` (no readable graph at all) |

## The three kinds

### 1. A concept written with a space (prediction becomes `None`)
The gold writes multi-word concepts with an underscore (`team_up-02`; 222 of the 4,362 reviewed v3 graphs have
one). The model sometimes writes a space, which PENMAN cannot read, and `raw` and `constrained` are both `None`.

| uid | what the model wrote |
|---|---|
| `d0153-s012` (test) | `:mod (l / far north)`: "...transferred to Mareeba in far north Queensland." |
| `d0266-s025` (test) | `:mod (s / en route)`: "What initially sparked worry eventually ignited an enriching journey..." |

Both graphs are balanced (12/12 and 20/20 parentheses); the space is the only fault. Dev had 8 `None`
predictions in epochs 1, 3 and 4 (2, 4 and 2) and none from epoch 5 on: `d0030-s007`, `d0053-s002`, `d0053-s032`,
`d0053-s033`, `d0191-s009`, `d0199-s002`, `d0293-s005`, `d0390-s015`. Their cause was **not** checked: the dev file
keeps only the repaired prediction, not the generated text.

### 2. A role with no target
`d0208-s023` (dev, epochs 7 and 8): `... :purpose (g / eliminate-01 ...) :connect-01 :ARG1 (k / and ...)`. The model
wrote a concept name (`connect-01`) as a role, with no node after it. The gold uses `:goal (f / and ...)`.
`repair()` closes missing parentheses but not this, and PENMAN reads it, so only Smatch fails.

### 3. A repetition loop until the token limit
The output keeps repeating one pattern until `max_new_tokens` (1100) cuts it; `repair()` then closes the
parentheses and leaves a dangling role at the end.

| uid | loop |
|---|---|
| `d0191-s003` (dev, epoch 3) | `:mod (x / bad)` about 150 times (gold: `bad-07`, `swear-02`, 421 chars; prediction 2,338 chars) |
| `d0390-s067` (dev, epoch 6) | `:ARG1-of (x / have-org-role-92 :ARG3 (y / person ...))` about 25 times (3,413 chars; gold 703) |
| `d0293-s005`, `-s007`, `-s008` (dev) | long enumerations of a moth description; gold of `d0293-s005` is 3,944 characters; fails in epochs 2 to 8 |

In the final test predictions three graphs have a concept appearing 12 or more times (`d0165-s010`, `d0246-s003`,
`d0332-s010`). We did not check whether those are loops or real lists (the gold of `d0246-s003` also repeats).

## Is it the data?

Scanned for (a) a concept followed by a bare word, (b) a role followed by `:` or `)`, (c) a graph PENMAN cannot read:

| file | graphs | (a) | (b) | (c) |
|---|---|---|---|---|
| `umr-our-v3-919` train | 19,046 | 0 | 0 | 0 |
| dev / test / release test | 435 / 868 / 61 | 0 | 0 | 0 |
| `dataset/data/v3/expansion/model_output/sentences.jsonl` | 16,010 | 0 | 0 | 0 |
| `dataset/data/v3/reviewed`, `v2`, `v1/*`, `trainsets/sentence` | 4,362 / 4,362 / 2,271+ / 4,362 | 0 | 0 | 0 |

So kinds 1 and 2 do not come from the training data. Two train graphs have unbalanced parentheses (`d0970-s016`,
a false alarm: the parentheses are inside a quoted string; `d0461-s022`: not looked at).

What the data may contribute: 16 train graphs have one concept 12 or more times (for example `d0207-s005`,
`ordinal-entity` 37 times), real enumerations. We have no evidence that they cause the loops of kind 3.
`d0293` (taxonomic description) is in dev but not in train: that text type is not represented in training.

## Effect

On the 868 test sentences, rewriting kind 1 and removing kind 2 in the saved predictions (a prototype outside the
project code) gives 2 recovered sentences: Smatch F1 0.8387 to 0.8396 (+0.0009, inside the noise; one seed, dev and
test sizes make 1 to 2 points noise). Test `valid_rate` is 0.9977 (2 `None`). The prototype does not touch loops.

## To fix (not done)

1. Decoder: after a role only `(` or a value may follow (never another `:role`); no space inside a concept.
2. `umr_training/metrics.py` `repair`/`select`: drop a dangling role; join `word word` inside a concept with `_`.
3. Loops: cut the repeated branch, or retry with beams as the pipeline does (`retry_beams`).
4. Save the generated text (not only the repaired graph) in `dev_evolution.jsonl`, so `None` cases can be diagnosed.
5. Decide whether `d0293` stays in dev. Report dev with and without it.
6. Check the 3 repetitive test graphs. (`d0461-s022` is done, see the note below.)

Re-scan: the regexes were `\(\s*\S+\s*/\s*[^\s():"]+ [^\s():"]+(?=\s*[:)])` (a), `\s:[A-Za-z][\w-]*(?=\s*(?::|\)))` (b)
and `penman.decode` (c), over the `graph` field of each jsonl.

## Update 2026-12-17 (from the dataset session)

The dataset session corrected 79 graphs of v3 and the expansion on 2026-12-17; the trainset `umr-our-v3-919` of the
run above is OLDER and does not include them. Regenerate the trainset from the current files before the next training.
- `d0461-s022` did have an extra closing parenthesis (penman ignores it, so check (c) missed it). Redone; no
  unbalanced graph remains (we re-checked: 0 of 4,362 reviewed and 0 of 16,010 in the expansion file).
- `have-03` to `have-91` (possession) and 3 `recognize-01` to `recognize-02` in v3.
- 54 nodes `-91`/`-92` had `:ARG0`, a role those predicates do not have (53 in the expansion).
- `dataset/code/v2/check_v2.py` now reports `unbalanced_parentheses` and `abstract_arg0:<concept>`.
- 34 more expansion graphs corrected: numbered roles outside table 3.5 on `-91`/`-92` predicates (for example
  `have-mod-91 :ARG3`, `have-role-91 :ARG4`). The gate also reports `abstract_role_unknown:<concept>:<role>` now; the
  dataset session reports 0 problems with it in v3/reviewed and the expansion (not re-run here).
- Document level (reported by the dataset session, not checked here): modal links fixed in v3 and the expansion. When
  the trainsets are regenerated, include `documents.jsonl`, not only `sentences.jsonl`. The 138 excluded expansion
  sentences keep their links in `documents.jsonl`: drop every link whose node is in `excluded_sentences`. Still open
  (DL2): 460 expansion documents have more than one event without a temporal link. We have not checked whether
  `doclevel/prepare_data.py` already drops links of excluded sentences.
- Temporal links (reported by the dataset session, 2026-12-17, not checked here): complete in v3 and the expansion
  (the document validator gives 0 problems; this closes DL2). Expansion: 2,089 links added, 184 on non-event nodes
  removed, 14 duplicates removed. The added links are NOT reviewed: 1,221 come from a classifier (89% accuracy on v3)
  and 868 from agents (78% on hard cases); they are listed in `annotation.temporal_added` (a dict, not a list of
  links: skip it when you loop over the annotation keys; in v3 it is `doclevel.temporal_added`) so they can be
  down-weighted or excluded. Only `documents.jsonl` changed.
- Large change (reported by the dataset session, 2026-12-17, not checked here): 1,503 more expansion graphs corrected,
  almost all sentences of 25 words or more (7 in v3): roles on the wrong participant, badly attached clauses, missing or
  duplicated content. Done by one Sonnet reviewer per batch, NOT by a person; each corrected sentence says so in its
  `reviews` field (v3: `v3_changes`). `documents.jsonl` also changed: 270 new and 564 moved temporal links in the
  expansion, with the classifier's relation (listed in `temporal_added`). Paths, ids and sentence counts are the same;
  gate, loops and document validator report 0. The trainset of the 2026-12-16 run is therefore clearly older than the
  data: regenerate it before the next training.
The numbers in the tables above describe the OLD trainset.
