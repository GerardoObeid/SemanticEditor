# results/ : outputs of the runs still in use (updated 2026-11-29)

Older runs (the BART LoRA runs of the dataset era) were in `legacy/`. That folder no longer exists (checked 2026-11-29), so those runs are not in the project. Nothing here is deleted without asking.

| folder | what | used by |
|---|---|---|
| `qwen17_modal_final/` | THE CHOSEN PARSER: Qwen3-1.7B + LoRA r32, modal data. `adapter_1p7b/` (the adapter, 139 MB), `results/1.7B_modal/` (predictions, per-epoch dev graphs in `dev_evolution.jsonl`, metrics), `results/summary.json`, `results/dev_loss_curves.png` | `training/qwen/parse_docs.py` |
| `ours_40docs_data/` | the trainer's data for the 40 documents (train 628, dev 66, test 170, inventory). Same content as `datasetGeneration/documents/current/data/` | `training/qwen/train_qwen_lora.py` |
| `ours_40docs_modal_data/` | the same with `:modal-strength` values (`datasetGeneration/modal/add_modal.py`) | the chosen run |
| `ours_40docs_align_data/` | the same with rule-based silver alignments (`training/qwen/build_align_data.py`) | the alignment experiment (not run yet) |
| `ours_all_data/` | 2,087 sentences (ours + gold replay) for the BART LoRA trainer | `training/lora/` |
| `growth_data/` | sentences of growth batch 1 and the rest (`g_batch1`, `g_rest`), plus the gold split files for the old LoRA trainer | `datasetGeneration/pipeline/6_improve/` |
| `v1_growth/` | the proposer of the growth batches (BART LoRA v1 predictions on batch 1 and the rest) | `datasetGeneration/pipeline/6_improve/growth_start.py` |
| `umr_a8_large_fp32/` | the baseline BART-large (A8) checkpoint `best_model.pt` (1.5 GB, fp32) | `annotation/annotate_docs.py`, `training/lora/` |
