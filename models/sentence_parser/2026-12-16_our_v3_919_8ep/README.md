# 2026-12-16 our-v3-919-8ep (Kaggle run)

Downloaded output of the Kaggle run `our-v3-919-8ep-sentence-train`. The adapter is in
`sentence_run/best_adapter` (used by `serving/models.json`).

- The folders `doclevel/`, `sentence_parser/`, `umr_training/` and the zips are the code bundle the
  kernel ran; they are NOT the project trainer (that is `training/`). Do not edit or import them.
- Its test score (0.839) is NOT comparable with the 2026-12-11 v2 adapter (0.802): the split was drawn
  from all 919 documents, so 12 of the 18 `test_frozen`/`test_extra` documents (218 sentences) were in
  its training data. Train data: 19,046 sentences, 84% silver, built before the 2026-12-17 corrections.
- Do a clean comparison by retraining on `--source v3+expansion` (split of `dataset/data/v3/splits.json`) first.
- `sentence_run/dev_evolution.jsonl` (4.3 MB): the dev prediction of every epoch (repaired graphs only, not the raw text); it is the evidence for the dev `None` discussion in `docs/MODEL_OUTPUT_ERRORS.md`.
