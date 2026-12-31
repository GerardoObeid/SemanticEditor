# v3: the current data (2026-12-14)

v3 has two parts with different quality, kept apart on purpose. `../v2/` is frozen (unchanged since it was
built); v3 starts from it.

| folder | what | quality | counts |
|---|---|---|---|
| `reviewed/` | the 200 documents of v2 with every correction made after it (`reviewed/README.md`) | fully revised (two reviews, repair, verification, judge, document level; validated by sample by a person); blind samples: 7% of 100, 12% of 50 and 8% of 50 sentences with a major error; after the full review of 2026-12-25, 13% of 150 (95% CI 9-20, other judges); document level reviewed by models on 2026-12-30 (`reviewed/README.md`) | 200 documents, 4,362 sentences; 532 graphs differ from v2 |
| `expansion/` | 719 new documents parsed by the trained models and cleaned by rules and targeted agents (`expansion/README.md`, `expansion/model_output/README.md`) | silver, NOT reviewed by a person; 17% of 200 sentences with a major error in the two blind samples of 2026-12-17 (16% and 18%; 95% CI 12-23; 25% before the long-sentence review); 200 of its documents (4,346 sentences) were reviewed by models at both levels on 2026-12-30/31 (`status` in `expansion/model_output/documents.jsonl`): 8% of 150 sentences with a major error (95% CI 5-13; 40% before) | 719 documents, 15,872 sentences kept (138 excluded: damaged source text) |
| `blind_sample/` | the blind sample that measures both (`blind_sample/README.md`) | | 100 + 100 sentences |

The six sources reach about 3,400 sentences each when both parts are counted (20,235 sentences).

## Where things are
- `splits.json`: the split to use for training and evaluation, by document, for both parts (sentences: reviewed
  3,056 train / 436 validation / 870 test; expansion 11,853 / 1,606 / 2,413). `splits_report.json` has the counts
  by source; `training/EXPERIMENTS.md` explains how to use it or make another one.
- `reviewed/sentences.jsonl`, `reviewed/documents.jsonl`: the 200 documents. `reviewed/splits.json` is the older
  split of v2, kept as a record and to pin its test and validation documents in the new one; do not train with it.
- `expansion/model_output/{sentences,documents}.jsonl`: the 719 documents; `expansion/doc_ids.json`: source,
  licence and selection of each document; `expansion/excluded_source_damaged.json`: the 138 excluded sentences.
- `blind_sample/`: the measurement (page, keys, judges, adjudication, results).

Only the current data is kept here. The backups before each correction (`history/`), the work files of every
cleaning pass (`expansion/work/`), the first selection (`b100/`) and the parser input and cleaning records of the
expansion were moved on 2026-12-14 out of the repository, to `~/Desktop/SEMPROJ_archive/2026-12-14_v3/`
(its `MANIFEST.md` lists every file with its md5 and its old path). The READMEs below still name those
files where they tell how the data was made. Scripts that write a backup create `history/` again.

Scripts that write this data: `dataset/code/v2/` (paths updated on 2026-12-14, when `../expansion`,
`../expansion_b100` and `../blind_sample` were moved here and v3's own files into `reviewed/`).
