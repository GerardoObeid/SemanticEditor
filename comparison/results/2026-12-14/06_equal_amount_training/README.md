# 06: same model, different training data (record of the runs, 2026-12-14/15)

Question: does our data teach the parser better than the UMR release data at a comparable amount? Variable: the training data only. Recipe for every arm: Qwen3-1.7B + LoRA r32 alpha 64, dropout 0.05, lr 2e-4, 5 epochs, batch 4 x accum 2, warmup 0.05, weight decay 0.01, seed 0, best epoch by dev Smatch, greedy decoding with the balanced-bracket processor. This folder records the inputs; the scores and TGF tables are written by the evaluation work (`02_tgf_on_data/`, `evaluation/tgf/README.md` 3.7).

Predictions are NOT copied here: they live in `models/sentence_parser/<run>/` (the scoring scripts read them from there). Weights (`adapter/`) are git-ignored.

| arm | run folder (models/sentence_parser/) | train | docs | dev | best epoch | trainer Smatch on T-ours (raw / constrained) | T-release |
|---|---|---|---|---|---|---|---|
| v2 adapter (3,876, not equal size) | 2026-12-11_v2 | 3,876 | 173 | 175 | | 0.8016 | 0.5284 |
| R-big (release, includes 598 sentences from 17 release-test documents) | 2026-12-13_release_big | 3,310 (287 gold + 3,023 silver) | 216 | 62 (release dev) | 4 | 0.5631 | 0.4777 |
| R-clean (release, no leakage) | 2026-12-14_release_clean | 2,712 (287 gold + 2,425 silver) | 199 | 62 | 4 | 0.5396 (v2 labels), 0.5495 (v3 labels) | 0.4815 |
| Our_UMR_v2_2712 | 2026-12-14_our_v2_2712 | 2,712 | 173 | 175 | 4 | 0.7973 | 0.5245 |
| Our_UMR_v3_2712 | 2026-12-14_our_v3_2712 | 2,712 | 173 | 175 | 3 | 0.7835 / 0.7793 (v3 labels) | 0.5162 |

Smatch here is the trainer's unmapped value (one seed; 311 and 61 sentences: differences of 1-2 points are noise). T-ours = the 311 test sentences of v2/v3 (`splits.json` is identical for both; 13 graphs differ in v3); the arms before Our_UMR_v3_2712 were scored on the v2 labels except where marked. T-release = release test, 61 sentences.

Notes that matter when reading the table
- Our_UMR_v3_2712 differs from Our_UMR_v2_2712 in two things at once: the v3 labels (v3 of 2026-12-14; 91 of the 2,712 graphs changed after the first build) and 10 extra rolesets in the inventory of that run (check-01/03/07/08, check_in-02/04, check_out-05/09, check_up-06, rend-01; appended only to that run's inventory, `umr_curated/` untouched). A gap cannot be split between them. One `check-00` remains in its train.
- R-big was retrained as R-clean after 598 of its new silver sentences were found to come from 17 of the 30 release-test documents (0 sentence-text overlaps, 17 document overlaps). R-clean, Our_UMR_v2_2712 and Our_UMR_v3_2712 have 0 overlaps of normalised text and of document id with T-ours, the release test and the release dev.
- Release train is 89-91% silver (auto-converted AMR); R-clean = 287 gold + 2,425 silver. Our sets are one tier.
- Only R-clean was scored on the v3 test (inference only, Kaggle notebook `eval-release-clean-on-ours-v3`).

Files
- `arms_data.json`: counts per arm and the sha256 of each train file.
- `uids/<arm>.json`: the train and dev sentence ids of each arm (Our_UMR_v2_2712 and v3 share the same 2,712 ids; v2 was a uniform random sample, seed 0, of the 3,876).
- `build_scripts/`: `build_arms.py`, `build_big.py`, `gate_rel.py` (how the release training sets were built and gated), `infer_old.py`, `infer_rel.py` (inference with an older adapter on T-ours / T-release), the Kaggle notebooks `our-v3-2712-sentence-train.ipynb` and `eval-release-clean-on-ours-v3.ipynb`. Scratch copies: they use absolute paths of this machine; the code zip of the trainer is `training/kaggle/build_package.py`.
- Kaggle (private): datasets `umr-release-big`, `umr-release-clean`, `umr-our-v2-2712`, `umr-our-v3-2712`, `umr-release-clean-eval`; kernels `release-big-sentence-train`, `release-clean-sentence-train`, `our-v2-2712-sentence-train` (version 2 holds the results), `our-v3-2712-sentence-train`, `eval-release-clean-on-ours-v3`.
- v3 data used: `dataset/data/v3/sentences.jsonl` of 2026-12-14 (now at `dataset/data/v3/reviewed/sentences.jsonl`); sha256 of the arm's train in `arms_data.json`.

Not done: Our_UMR_v3 on the full 3,876; re-scoring the older arms on the v3 test labels (for evaluation); a beam variant.
