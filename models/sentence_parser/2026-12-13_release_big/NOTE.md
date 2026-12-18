# Sentence parser trained on the UMR release (R-big), 2026-12-13

Same recipe as the v2 adapter (Qwen3-1.7B + LoRA r32, lr 2e-4, 5 epochs, seed 0, best epoch by dev Smatch). Only the data differs.
- Train: 3,310 sentences from the English UMR release: 287 gold + 3,023 silver (auto-converted AMR, non-Minecraft). 216 documents. 0 overlaps with T-ours.
- Dev: release dev, 62 gold sentences. Best epoch 4 (dev Smatch 0.503); `adapter/` is that best epoch.
- Kaggle: notebook `release-big-sentence-train`, dataset `umr-release-big`, T4 x2, about 7 minutes per epoch.
- `predictions_on_T-ours.jsonl`: 311 sentences, fields uid, text, gold, raw, constrained, generated. Raw and constrained are identical.
- Smatch against OUR gold, with no mapping of the release conventions (:wiki, :possessor, :reason, ...): 0.5631, valid 0.9968. Map before comparing (comparison/00_common/mapping.py).
Weights (`adapter/`) are git-ignored.
