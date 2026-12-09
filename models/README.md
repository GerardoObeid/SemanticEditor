# models/: the two adapters of the pipeline

We computed the basic metrics of every generation the same way; they are in `../evaluation/METRICS.md` (`evaluation/metrics_history.py`). The predictions of the current sentence adapter on the 170 frozen test sentences are `sentence_parser/predictions_frozen_test.jsonl`.

Both are LoRA adapters on `Qwen/Qwen3-1.7B` (base weights come from the Hugging Face cache). The adapter weights (`adapter/`) are git-ignored: GitHub refuses files over 100 MB (133 MB and 145 MB). Which model the pipeline uses is set in `serving/models.json`.

## sentence_parser/ (text -> sentence UMR graph)
| | |
|---|---|
| Adapter | `adapter/` (LoRA r32; we trained it on Kaggle T4 x2 on 2026-12-05 with `training/kaggle/notebooks/sentence_parser.ipynb` (it replaces the earlier notebook of that day); the configuration is the same as the first run: modal data, reduced output vocabulary, 5 epochs, seed 0, per `docs/RUN_PIPELINES.md`; we do not have the Kaggle log of that run in the repository) |
| Data | `trainsets/sentence/`: train 2,035 sentences (89 documents), dev 66, test 170 (the same dev and test documents as the first run); graphs are gate-clean, not person-reviewed |
| Score | Smatch **0.7399** against the FROZEN test graphs (0.7413 against the v1 test graphs, of which 11 differ from the frozen ones), 170 sentences, 170 of 170 graphs valid. We measured it on 2026-12-09 on the Mac by re-parsing the 170 test sentences with `python -m sentence_parser.predict` (greedy, full output vocabulary; for the first adapter this script gave 0.7192 against 0.7169 of its own training run) and scoring with `python -m sentence_parser.evaluate`. The first adapter scores 0.7170 on the same test from its saved predictions (trainer decoding). The training run's own numbers (`run_2026-12-05/`, from the Kaggle run of 2026-12-05, trainer decoding with the reduced output vocabulary of 41,727 tokens, 5 epochs, seed 0): test Smatch **0.7337** and dev **0.708** (66 sentences), 170 of 170 valid, concept F1 0.771, role violations 1.9%, unknown predicates 6.4%. That run trained on 2,046 sentences of 90 documents (it still included `d0293`, which we dropped afterwards; `trainsets/sentence` has 2,035 sentences of 89 documents), so the 2,035 count describes the data we ship, not exactly what that run read. Against the first adapter the gain is +1.7 points on test by the training runs (0.7337 vs 0.7169) and +1.7 on dev (0.708 vs 0.691), still on one seed and small sets, so close to the noise rule. The dev loss was lowest at epoch 2 (0.208) and rose to 0.304 at epoch 5 while the train loss kept falling (0.012), which is overfitting, although dev Smatch kept rising until epoch 4 (0.715) |
| `previous_run_2026-11-28/` | metrics of the FIRST adapter (trained on 628 sentences; the adapter itself was archived): Smatch 0.717 on our 170 test sentences, dev 0.691 (`1.7B_modal/final_metrics.json`, `summary.csv`, predictions, per-epoch dev graphs) |

## doclevel/ (sentence graphs of a document -> modal, temporal, coref, same_event, relation links)
| | |
|---|---|
| Adapter | `adapter/` + `keep_tokens.json` (the 11,382 output tokens the model may write; the pipeline adds the tokens of the document's own prompts) |
| Training | `training/doclevel/train.py` (this version replaced the earlier script of the same name on 2026-12-09, with the same behaviour), Kaggle T4 x2 with 2 processes, LoRA r32, lr 2e-4, 5 epochs x 29 min, effective batch 8, window 6 sentences + 8 entity-only, max_len 4096, seed 0 (`train.log`, `metrics.json` -> `config`) |
| Data | `trainsets/doclevel/`: train 1,966 samples (86 documents), dev 94 (3 documents, only used to print examples), test 122 (6 documents, scored once). Labels are SILVER (Gemini, partly repaired by GLM) |
| Training loss | 0.345, 0.125, 0.085, 0.046, 0.019 over the 5 epochs: it falls fast and the model probably overfits; we used no early stopping |
| Test (122 samples) | all links F1 0.659 (P 0.660, R 0.659); modal 0.778 (430 gold links); temporal 0.619 (408); coref 0.410 (98); same_event 0.087 (21); relation 0 (4) |
| Baseline with no model, same samples | all 0.547; modal 0.753; temporal 0.394; coref, same_event, relation 0 (`evaluation/eval_baselines.py`) |
| Dev (94 samples) | model 0.709, baseline 0.575 |

How we read it: the model clearly adds temporal and coreference links over the baseline; for modal it is inside the noise of "everything full-affirmative" (of the 65 gold modal links that are not full-affirmative it gets 16 right: 8 of 30 neutral-affirmative, 5 of 15 partial-affirmative, 3 of 15 full-negative; it mostly writes full-affirmative). same_event and relation are not learned. 6 test documents, one seed: 1-2 points are noise. The F1 is agreement with silver labels, not correctness. `predictions.jsonl` has the model's lines for dev and test (field `set`).
