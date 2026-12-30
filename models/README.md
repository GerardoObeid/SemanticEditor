# models/: the two adapters of the pipeline

We computed the basic metrics of every generation the same way; they are in `../evaluation/scoring/METRICS.md` (`evaluation/scoring/metrics_history.py`). The predictions of the current sentence adapter on the 170 frozen test sentences are `sentence_parser/predictions_frozen_test.jsonl`.

**Scores measured on older test labels.** Every Smatch and F1 in this file was measured on the test graphs of the day it was computed, before the full review of dataset v3 (2026-12-30) corrected 1,655 gold graphs (by models, not reviewed by a person). They cannot be compared with scores on the corrected test. The stored predictions of the 311-sentence test (`test_frozen` + `test_extra`) were scored again on the corrected graphs: the changes are below 0.005 and the order of the systems stays the same (`models/RESCORED_ON_CORRECTED_V3.md`). The 170-sentence results of 2026-11-28 and 2026-12-05 were written in the conventions of that time and are not comparable with the current labels.

Both are LoRA adapters on `Qwen/Qwen3-1.7B` (base weights come from the Hugging Face cache). The adapter weights (`adapter/`) are git-ignored: GitHub refuses files over 100 MB (133 MB and 145 MB). Which model the pipeline uses is set in `serving/models.json`.

## sentence_parser/ (text -> sentence UMR graph)
| | |
|---|---|
| Adapter | `adapter/` (LoRA r32; we trained it on Kaggle T4 x2 on 2026-12-05 with `training/kaggle/notebooks/sentence_parser.ipynb` (it replaces the earlier notebook of that day); the configuration is the same as the first run: modal data, reduced output vocabulary, 5 epochs, seed 0, per `docs/RUN_PIPELINES.md`; we do not have the Kaggle log of that run in the repository) |
| Data | `trainsets/sentence/`: train 2,035 sentences (89 documents), dev 66, test 170 (the same dev and test documents as the first run); graphs are gate-clean, not person-reviewed |
| Score | Smatch **0.7399** against the FROZEN test graphs (0.7413 against the v1 test graphs, of which 11 differ from the frozen ones), 170 sentences, 170 of 170 graphs valid. We measured it on 2026-12-09 on the Mac by re-parsing the 170 test sentences with `python -m sentence_parser.predict` (greedy, full output vocabulary; for the first adapter this script gave 0.7192 against 0.7169 of its own training run) and scoring with `python -m sentence_parser.evaluate`. The first adapter scores 0.7170 on the same test from its saved predictions (trainer decoding). The training run's own numbers (`2026-12-05/`, from the Kaggle run of 2026-12-05, trainer decoding with the reduced output vocabulary of 41,727 tokens, 5 epochs, seed 0): test Smatch **0.7337** and dev **0.708** (66 sentences), 170 of 170 valid, concept F1 0.771, role violations 1.9%, unknown predicates 6.4%. That run trained on 2,046 sentences of 90 documents (it still included `d0293`, which we dropped afterwards; `trainsets/sentence` has 2,035 sentences of 89 documents), so the 2,035 count describes the data we ship, not exactly what that run read. Against the first adapter the gain is +1.7 points on test by the training runs (0.7337 vs 0.7169) and +1.7 on dev (0.708 vs 0.691), still on one seed and small sets, so close to the noise rule. The dev loss was lowest at epoch 2 (0.208) and rose to 0.304 at epoch 5 while the train loss kept falling (0.012), which is overfitting, although dev Smatch kept rising until epoch 4 (0.715) |
| `2026-11-28/` | metrics of the FIRST adapter (trained on 628 sentences; the adapter itself was archived): Smatch 0.717 on our 170 test sentences, dev 0.691 (`1.7B_modal/final_metrics.json`, `summary.csv`, predictions, per-epoch dev graphs) |

## doclevel/ (sentence graphs of a document -> modal, temporal, coref, same_event, relation links)
| | |
|---|---|
| Adapter | `adapter/` + `keep_tokens.json` (the 11,382 output tokens the model may write; the pipeline adds the tokens of the document's own prompts) |
| Training | `training/doclevel/train.py` (this version replaced the earlier script of the same name on 2026-12-09, with the same behaviour), Kaggle T4 x2 with 2 processes, LoRA r32, lr 2e-4, 5 epochs x 29 min, effective batch 8, window 6 sentences + 8 entity-only, max_len 4096, seed 0 (`train.log`, `metrics.json` -> `config`) |
| Data | `trainsets/doclevel/`: train 1,966 samples (86 documents), dev 94 (3 documents, only used to print examples), test 122 (6 documents, scored once). Labels are SILVER (Gemini, partly repaired by GLM) |
| Training loss | 0.345, 0.125, 0.085, 0.046, 0.019 over the 5 epochs: it falls fast and the model probably overfits; we used no early stopping |
| Test (122 samples) | all links F1 0.659 (P 0.660, R 0.659); modal 0.778 (430 gold links); temporal 0.619 (408); coref 0.410 (98); same_event 0.087 (21); relation 0 (4) |
| Baseline with no model, same samples | all 0.547; modal 0.753; temporal 0.394; coref, same_event, relation 0 (`evaluation/scoring/eval_baselines.py`) |
| Dev (94 samples) | model 0.709, baseline 0.575 |

How we read it: the model clearly adds temporal and coreference links over the baseline; for modal it is inside the noise of "everything full-affirmative" (of the 65 gold modal links that are not full-affirmative it gets 16 right: 8 of 30 neutral-affirmative, 5 of 15 partial-affirmative, 3 of 15 full-negative; it mostly writes full-affirmative). same_event and relation are not learned. 6 test documents, one seed: 1-2 points are noise. The F1 is agreement with silver labels, not correctness. `predictions.jsonl` has the model's lines for dev and test (field `set`).

## Current models since 2026-12-11 (dataset v2; set in `serving/models.json`)
Both were trained on Kaggle T4 x2 with the same split by document (train 173, dev 9, test 18 documents) and one seed (0). The adapter weights are git-ignored (133 MB each). Older adapters above are kept.

| | sentence parser: `sentence_parser/2026-12-11_v2/` | document level: `doclevel/2026-12-11_v2/` |
|---|---|---|
| Data | 3,876 training sentences of dataset v2 (guidelines v1.2) | 3,876 samples (one per sentence) from the v2 document-level labels, window 6 + 14 entity-only |
| Recipe | LoRA r32, lr 2e-4, 5 epochs (best epoch 5), reduced output vocabulary, constrained greedy decoding | LoRA r32, lr 2e-4, 4 epochs of about 92 min (best epoch 4 by dev F1, decoded from epoch 2), 7.3 h in total |
| Test | Smatch 0.8016 on 311 sentences (180 frozen + 131 extra; labels of 2026-12-11: 0.8008 on the corrected gold of 2026-12-30), valid 0.990, concept F1 0.828, role violations 1.4%, unknown predicates 4.4%; dev 0.8075 | all links F1 0.833 (P 0.838, R 0.827) on 2,732 gold links; frozen 0.840, extra 0.824; dev 0.823 (labels of 2026-12-11; scored against the corrected completions: test 0.822, dev 0.804, with the caveat in `RESCORED_ON_CORRECTED_V3.md`) |
| By type | | modal 0.932, temporal 0.791, coref 0.705, same_event 0.480 (43 gold), relation 0.444 (10 gold) |
| Files | `metrics.json`, `predictions.jsonl`, `keep_tokens.json`, `dev_evolution.jsonl` | `metrics.json`, `predictions.jsonl`, `keep_tokens.json`, `kaggle_log.json` |

Read with care: the document-level labels are model-written and checked by rules and a model, not by people, so the F1 is agreement with them. The test documents and the labels differ from those of the 2026-12-08 model, so its 0.659 is not comparable. We have not computed a no-model baseline for v2 (modal may be close to it). same_event and relation have too few gold links to say anything. The pipeline (`pipeline/document.py`) reads `"format": "v2"` in `serving/models.json` to build the v2 prompts and write the v2 UMR layout; remove that key to run the 2026-12-08 adapter.
