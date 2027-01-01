# trainsets: the data the trainers read (SHORT setup, dataset v3)

| folder | what | made by |
|---|---|---|
| `sentence/` | `train.jsonl` 6,293 sentences (281 documents), `dev.jsonl` 436 (24), `ours_test.jsonl` 870 (45; `subset` = test_frozen 180, test_extra 131, test 559), `inventory.jsonl` (PropBank concepts and roles), `align_val.jsonl` (empty placeholder) | `cd training && ../venv/bin/python -B -m sentence_parser.prepare_data --source v3 --out ../trainsets/sentence` |
| `doclevel/` | `train.jsonl` 6,293 samples (281 documents), `dev.jsonl` 436 (24), `test.jsonl` 870 (45), `stats.json`; one sample per sentence, window 6 and 8 entity-only sentences | `cd training && ../venv/bin/python -B -m doclevel.prepare_data --out ../trainsets/doclevel` |

Both come from `dataset/data/v3/` with the split of `dataset/data/v3/splits.json` (gold only: the SHORT setup of
`training/EXPERIMENTS.md`). The FULL setup (with the silver expansion, 14,909 training sentences and the
`silver_*` files) is not kept here: build it into `training/runs/` with `--source v3+expansion`. Do not edit
these files by hand. On 2026-12-18 they replaced the v2 files (3,876 / 175 / 311) that the 2026-12-11 models
were trained on; that copy is in `~/Desktop/SEMPROJ_archive/2026-12-18_trainsets_v2/` and in git history.
On 2026-12-22 they were rebuilt with the split 70 / 10 / 20 (gold) instead of 65 / 10 / 25 (2,833 / 435 / 1,094), so scores
of runs made on the earlier files (the 919-document run, for example) are not comparable with a new run.
On 2026-12-30 they were rebuilt from the corrected v3 (full review of the gold graphs, 38f0557, and corrected expansion graphs, 986ce23): same ids, order and counts, only the graphs and the document-level links changed (1,193 train, 143 dev and 319 test graphs differ from the 2026-12-22 build). Scores measured on the older test graphs are not comparable with scores on these (see `models/RESCORED_ON_CORRECTED_V3.md`).
On 2026-12-31 they were rebuilt again: 150 silver documents reviewed by models (3,237 sentences) joined the gold train part (3,056 -> 6,293), and the document-level links of the gold were corrected (dfd07b1). The dev and test sentences and their sentence graphs are the same as on 2026-12-30, so sentence scores stay comparable; the document-level answers changed in 147 dev and 402 test samples, so document-level scores do not.
On 2027-01-01 `doclevel/` was rebuilt after 32 corrected links (15 train samples and 1 test sample changed).
