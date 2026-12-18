# Sentence parser trained on our v2 data cut to 2,712 sentences (Our_UMR_v2_2712), 2026-12-14

Exactly the R-clean recipe (Qwen3-1.7B + LoRA r32, lr 2e-4, 5 epochs, batch 4x2, seed 0, best epoch by dev Smatch, greedy decoding). Only the data differ.
- Train: 2,712 sentences, a uniform random sample (seed 0) of the 3,876-sentence v2 train split; covers all 173 documents. 0 overlaps with T-ours, the release test and the release dev (normalised text and document id).
- Dev: the 9 dev documents of the v2 adapter (175 sentences). Best epoch 4 (dev Smatch 0.798).
- Kaggle: notebook `our-v2-2712-sentence-train` (version 2), dataset `umr-our-v2-2712`. The same run parsed the release test with the best adapter.
- predictions_on_T-ours.jsonl (311, gold = v2 gold) and predictions_on_T-release.jsonl (61, gold in the release convention); fields uid, text, gold, raw, constrained, generated; raw = constrained.
- Trainer Smatch, unmapped: T-ours 0.7973 (valid 1.0); T-release see predictions_on_T-release.jsonl.metrics.json.
Weights (`adapter/`) are git-ignored.
