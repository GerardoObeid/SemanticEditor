# Path map: old path -> new path

| old path | new path |
|---|---|
| `datasetGeneration/` | `dataset/` |
| `results/qwen17_modal_final/adapter_1p7b/` | `models/sentence_parser/adapter/` |
| `results/qwen17_modal_final/results/` (2026-11-28 run: metrics, predictions) | `models/sentence_parser/previous_run_2026-11-28/` |
| `results/ours_100docs_modal_data/` | `trainsets/sentence/` |
| `dataset/data/doclevel/train/` (document-level training set) | `trainsets/doclevel/` |
| document-level model run | `models/doclevel/` |
| `shared_task_eval/` | `evaluation/` |
| `training/doclevel/eval_baselines.py` | `evaluation/eval_baselines.py` |
| the rest of `results/*` (older datasets, `umr_a8_large_fp32/` baseline checkpoint) | archived |
| `annotation/` (old BART parser, `annotate_docs.py`) | archived |
| `docs/README_MODEL.md` | `docs/BASELINE_ANALYSIS.md` |
| `docs/PROGRESS.md`, `docs/schema.md`, `dataset/guidelines/history/`, `dataset/guidelines/GAP_*`, `training/kaggle/PLAN.md` | archived (outside the repository) |
| `training/lora/results/` (two BART-LoRA runs) | archived |

| `training/qwen/` (sentence-parser trainer and tools) | `training/sentence_parser/` + `training/umr_training/` (the old files are archived) |
| `training/lora/aligner.py` | `pipeline/aligner.py` |
| `training/doclevel/train_doclevel.py` | `training/doclevel/train.py` |
| `training/kaggle/`, `training/lora/`, `training/bilad/` (BART baseline) | archived; `training/kaggle/` is now the Kaggle package builder |
| `dataset/code/doclevel/predict_document.py` | `pipeline/` (archived) |

Archived items are outside the repository (kept in a separate archive folder next to it, not in the push).
