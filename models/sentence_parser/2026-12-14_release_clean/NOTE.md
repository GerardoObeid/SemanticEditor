# Sentence parser trained on the UMR release without the release-test documents (R-clean), 2026-12-14

Same recipe as v2 and R-big (Qwen3-1.7B + LoRA r32, lr 2e-4, 5 epochs, seed 0, best epoch by dev Smatch). Only the data differs from R-big: its 598 silver sentences from 17 release-test documents were removed.
- Train: 2,712 sentences (287 gold + 2,425 silver, non-Minecraft), 199 documents. 0 sentence or document overlaps with T-ours, the release test and the release dev.
- Dev: release dev, 62 gold. Best epoch 4 (dev Smatch 0.491); `adapter/` is that epoch.
- Kaggle: notebook `release-clean-sentence-train`, dataset `umr-release-clean`.
- predictions_on_T-ours.jsonl (311) and predictions_on_T-release.jsonl (61): fields uid, text, gold, raw, constrained, generated; raw = constrained. Gold in the release convention for T-release; map before comparing.
- Trainer Smatch, unmapped: T-ours 0.5396 (valid 0.9839); T-release 0.4815 (valid 1.0).
Weights (`adapter/`) are git-ignored.

Scored on our v3 test (T-ours with v3 labels, 311 sentences): `predictions_on_T-ours-v3.jsonl` (+ `.metrics.json`), inference only, Kaggle notebook `eval-release-clean-on-ours-v3`, original release inventory. Smatch raw = constrained 0.5495 (valid 0.9904). The earlier T-ours scores of the other arms use the v2 labels.
