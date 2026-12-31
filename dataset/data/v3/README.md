# v3: the current data (2026-12-14)

v3 has two parts with different quality, kept apart on purpose. `../v2/` is frozen (unchanged since it was
built); v3 starts from it.

| folder | what | quality | counts |
|---|---|---|---|
| `reviewed/` | the 200 documents of v2 with every correction made after it, and 150 reviewed documents of the expansion (`reviewed/README.md`) | fully revised (two reviews, repair, verification, judge, document level; validated by sample by a person); blind samples: 7% of 100, 12% of 50 and 8% of 50 sentences with a major error; after the full review of 2026-12-25, 13% of 150 (95% CI 9-20, other judges); document level reviewed by models on 2026-12-30 (`reviewed/README.md`); 150 more documents came from the expansion on 2026-12-31, reviewed by models at both levels and not by a person (`set` = `expansion_reviewed_2026_12`, all in train) | 350 documents, 7,599 sentences (200 and 4,362 from v2) |
| `expansion/` | new documents (719 at first, 569 now) parsed by the trained models and cleaned by rules and targeted agents (`expansion/README.md`, `expansion/model_output/README.md`) | silver, NOT reviewed by a person; 17% of 200 sentences with a major error in the two blind samples of 2026-12-17 (16% and 18%; 95% CI 12-23; 25% before the long-sentence review); 200 of the first 719 documents were reviewed by models at both levels on 2026-12-30/31 (8% of 150 sentences with a major error, 95% CI 5-13; 40% before): the 150 in train moved to `reviewed/`, the 50 in validation and test stay here (`status` in `documents.jsonl`) | 569 documents, 12,635 sentences kept (138 excluded: damaged source text) |
| `blind_sample/` | the blind sample that measures both (`blind_sample/README.md`) | | 100 + 100 sentences |

The six sources reach about 3,400 sentences each when both parts are counted (20,235 sentences).

## Where things are
- `splits.json`: the split to use for training and evaluation, by document, for both parts (sentences: reviewed
  6,293 train / 436 validation / 870 test; expansion 8,616 / 1,606 / 2,413). On 2026-12-31, 150 documents (3,237
  sentences) went from expansion train to reviewed train; validation and test did not change. `splits_report.json` has the counts
  by source; `training/EXPERIMENTS.md` explains how to use it or make another one.
- `reviewed/sentences.jsonl`, `reviewed/documents.jsonl`: the 350 documents. `reviewed/splits.json` is the older
  split of v2, kept as a record and to pin its test and validation documents in the new one; do not train with it.
- `expansion/model_output/{sentences,documents}.jsonl`: the 569 documents; `expansion/doc_ids.json` (all 719): source,
  licence and selection of each document; `expansion/excluded_source_damaged.json`: the 138 excluded sentences.
- `blind_sample/`: the measurement (page, keys, judges, adjudication, results).

Only the current data is kept here. The backups before each correction (`history/`), the work files of every
cleaning pass (`expansion/work/`), the first selection (`b100/`) and the parser input and cleaning records of the
expansion were moved on 2026-12-14 out of the repository, to `~/Desktop/SEMPROJ_archive/2026-12-14_v3/`
(its `MANIFEST.md` lists every file with its md5 and its old path). The READMEs below still name those
files where they tell how the data was made. Scripts that write a backup create `history/` again.

Scripts that write this data: `dataset/code/v2/` (paths updated on 2026-12-14, when `../expansion`,
`../expansion_b100` and `../blind_sample` were moved here and v3's own files into `reviewed/`).
