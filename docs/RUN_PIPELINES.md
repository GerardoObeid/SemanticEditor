# How to run the trainings and the pipeline (state on 2026-12-09)

We ran both trainings below on Kaggle (T4 x2): the sentence parser on 2026-12-05 (adapter in `models/sentence_parser/adapter`) and the document-level model on 2026-12-08 (`models/doclevel/`). Results are in `models/README.md`. Section 3 is the end-to-end pipeline.

## 1. Retrain the sentence parser on the 99 documents (Qwen3-1.7B + LoRA, modal)
We use the same configuration as the chosen run (LoRA r32, `:modal-strength`, reduced vocabulary, 5 epochs, seed 0). Only the data changes.

| | |
|---|---|
| Data | `trainsets/sentence/`: train 2,035 sentences (30 old training documents + the 59 new ones, 89 documents; d0293 was dropped), dev 66 (2 documents), test 170 (8 documents). Dev and test are the same documents as the run that scored 0.717. Every graph passes the gate (`dataset/code/gate/check.py`). |
| Kaggle | `venv/bin/python training/kaggle/build_package.py` writes `training/kaggle/dist/` (code zip and data zips); create Kaggle datasets from them, open `training/kaggle/notebooks/sentence_parser.ipynb` (GPU T4 x2, Internet on) and run it: it unpacks the code and runs `sentence_parser.train`. Details in `training/kaggle/README.md`. We ran 2026-12-05 with an earlier notebook with the same recipe |
| Rebuild the data | `cd training && ../venv/bin/python -B -m sentence_parser.prepare_data` (rewrites `trainsets/sentence/` from `dataset/data/v1/`) |
| Score | `cd training && ../venv/bin/python -m sentence_parser.evaluate <predictions.jsonl> --baseline ../models/sentence_parser/2026-11-28/1.7B_modal/predictions.jsonl` scores both runs against the FROZEN original test graphs and against the v1 test graphs. Predictions: `python -m sentence_parser.predict --adapter ../models/sentence_parser/adapter --input ../trainsets/sentence/ours_test.jsonl --out OUT` (the new code gives the same 170 graphs as the code of 2026-12-09 morning: 170 of 170 identical, Smatch 0.7399 and 0.7170) |

How to read the result:
- 11 of the 170 test graphs were fixed in v1 after the first run; the script reports both numbers. We compare with 0.717 on the frozen test.
- 170 sentences and one seed: differences of 1 or 2 points are noise. We do not call it an improvement before dev AND test agree.
- The parser itself parsed the new documents, and we then repaired them (gate, judge models). A person has not verified their meaning (see `dataset/README.md`, status section). The training may learn some of their remaining errors.

## 2. Document-level links (small model, sentence by sentence)
Labels are SILVER annotations of whole documents (Gemini, partly repaired by GLM). The F1 measures agreement with Gemini on held-out documents, not correctness.

| | |
|---|---|
| Annotations | `dataset/data/v1/doclevel/<doc>.json`: 99 documents (all but d0293, which was dropped), first annotated by `gemini-3.5-flash-lite` (`annotate_doc.py`, one pass and two repair passes; the last one stopped on a rate-limit error), then `glm-5.3-flash` repaired 34 documents with cycles or modal-tree problems (`--provider glm --repair`; 27 came out with no problems). |
| Build the samples | `venv/bin/python -B dataset/code/doclevel/build_doc_training.py (the defaults reproduce `trainsets/doclevel`: 3 dev documents, 6 test documents, window 6, 8 entity-only sentences)` (drops invalid chains and relation links but keeps the document; one sample per sentence, DL9 mode; sliding window: the last 6 sentences in full, older sentences up to 8 back as entity nodes only; `--window` and `--entity-window` change it) |
| Kaggle | the same `build_package.py`; notebook `training/kaggle/notebooks/doclevel.ipynb` runs `doclevel.train` on every GPU it finds (one process per GPU), choosing precision from the GPU. Locally: `cd training && python -m doclevel.train --data ../trainsets/doclevel --out OUT` |
| If Kaggle stops it | Checkpoint (adapter, optimizer, scheduler) every epoch in `doclevel_run/ckpt`; `--max-hours 8` ends training cleanly and goes on to the evaluation. To continue after a stop, attach the OUTPUT of the stopped run as an input of the notebook: it is found and resumed automatically (tested on CPU with a 0.6B model; the time limit itself was not exercised). |
| Output | `metrics.json` (precision, recall, F1 per link type, for dev and for test), `predictions.jsonl`, `adapter/`, `keep_tokens.json` (needed by the prediction script) |

What the data looks like (2026-12-05):
- 95 of the 99 annotations are usable (d0025, d0127, d0276, d0289 still fail the validator): 1,966 training samples, 94 dev samples (3 documents: d0097, d0118, d0163; used to watch progress) and 122 test samples (6 documents: d0017, d0051, d0053, d0063, d0185, d0217; scored once at the end).
- Links in the answers (window 6 / 8): modal 7,596, temporal 7,270, coref 2,365, same_event 261, relation (cause, contrast) 43. `relation` is too small to learn. We leave these out because an end is outside the window: temporal 279 (3.7%), coref 64 (2.6%), same_event 119 (31%), modal 48 (0.6%); the model cannot write those links, so a document may miss a few temporal parents.
- The labels are Gemini silver, partly repaired by GLM (GLM also deleted some chains it called doubtful; we did not check them). The annotating model's own modal links disagree with the sentence graphs' `:modal-strength` in 19% of cases (40 documents compared); we left them in the targets. The F1 measures agreement with the labels, not correctness: compare it with a majority-class guess. The longest prompt is 8,362 characters (about 2,800 tokens; 19,710 without the window), the mean 2,790. Without the window the Kaggle run ran out of memory on the longest documents.
- Result of the 2026-12-08 run (5 epochs x 29 min on 2 T4, loss 0.345 -> 0.019): test F1 0.659 over all links against 0.547 for a baseline with no model (every event full-affirmative, later events `overlap` the first): modal 0.778 vs 0.753, temporal 0.619 vs 0.394, coref 0.410 vs 0, same_event 0.087 (21 gold links), relation 0 (4 gold links); dev 0.709 vs 0.575. Run `venv/bin/python -m evaluation.scoring.eval_baselines` to reproduce. The first run (40 documents, other dev set, F1 0.471) is not comparable.

## 3. Predict a new document (raw text to the three layers)
`venv/bin/python -B -m pipeline.run --text article.txt --out OUT` (package `pipeline/`, see its README). Models come from `serving/models.json`; both adapters must be in `models/` (weights are not in git: train them with sections 1 and 2, or copy them).

Stages: 1 sentence parser, 2 rename variables to `s<k><letter>` (unique in the document), alignments by the rule-based aligner, 3 document-level model per sentence (window 6 / entity window 8, as in training; output limited to the training tokens plus the document's own), 4 link lines to annotation, 5 clean and validate, 6 export. Output: `document.umr.txt` and `result.json`.
We checked on 2026-12-08: one run end to end with both trained adapters on a 3-sentence text on the Mac (84.8 s with model loading): 3 graphs, 5 temporal, 6 modal, 1 coref link, 0 validator problems. The graphs contained visible errors, so this checks that the stages connect, not quality. Earlier (2026-12-05), with Gemini's annotation instead of the model, stages 2, 5, 6 reproduced d0185 exactly (`dataset/code/doclevel/export_umr.py d0185` against `docs/EXAMPLE_DOC_d0185.txt`: no differences). **We have not measured:** speed on a GPU, long documents, any end-to-end score against gold.
