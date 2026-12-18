# Sentence parser trained on our v3 data cut to 2,712 sentences (Our_UMR_v3_2712), 2026-12-14

Same recipe as Our_UMR_v2_2712 (Qwen3-1.7B + LoRA r32 alpha 64, lr 2e-4, 5 epochs, batch 4x2, seed 0, best epoch by dev Smatch, greedy decoding). Same 2,712 sentence ids and same 175-sentence dev; text and graphs from the v3 data of 2026-12-14 (91 of the 2,712 graphs updated after the first build). Two things differ from the v2 arm, so a gap cannot be split between them: the v3 labels, and the inventory with 10 extra rolesets (check-01/03/07/08, check_in-02/04, check_out-05/09, check_up-06, rend-01) appended only to this run's inventory.jsonl (umr_curated/ untouched).
- Train: 2,712 sentences; 0 overlaps with T-ours, the release test and the release dev (normalised text and document id). 1 `check-00` still in train.
- Best epoch 3 (dev Smatch 0.7888); epoch 5 reached 0.7846. `adapter/` is the best-epoch adapter (epoch 3), not the last.
- Kaggle: interactive session of notebook `our-v3-2712-sentence-train`, dataset `umr-our-v3-2712`.
- predictions_on_T-ours.jsonl (311, gold = v3 labels of the same 311 test sentences; 13 graphs differ from v2) and predictions_on_T-release.jsonl (61, release convention); fields uid, text, gold, raw, constrained, generated.
- Trainer Smatch, unmapped: T-ours (v3 labels) raw 0.7835 / constrained 0.7793 (valid 0.9904 / 0.9936); T-release raw/constrained 0.5162 (valid 1.0).
Weights (`adapter/`) are git-ignored; kept for reproducibility, the model will be retrained with more data.
