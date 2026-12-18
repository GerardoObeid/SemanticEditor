# training: fine-tuning with LoRA, locally and on Kaggle

| folder | what |
|---|---|
| `umr_training/` | shared helpers: PENMAN graph tools, Smatch and related scores, device and precision choice, data-parallel helpers, checkpoints, progress lines, the reduced output vocabulary, and the helpers the Kaggle notebooks use |
| `sentence_parser/` | the sentence parser (text -> UMR sentence graph): `train`, `predict`, `evaluate`, `prepare_data` (see its README) |
| `doclevel/` | the document-level model (sentence graphs -> temporal, modal, coreference, same-event and relation links): `train` (see its README) |
| `kaggle/` | `build_package.py` (code zip and data zips), `build_notebooks.py` (short notebooks that unpack and run that code); see its README |
| `tests/` | pytest, CPU only: the library, the notebook helpers, a short run of the sentence-parser trainer |

Experimental trainers (status: experiments with no tests, except that `alignment_probe/` is imported at run time by `../pipeline/align_head.py`, so keep it):
- `window_parser/`: pilot of the sentence parser where one example is a window of consecutive sentences and the model writes all their graphs in one answer.
- `joint_parser/`: trains the sentence parser together with the alignment head (graph loss plus a span loss on the hidden states after layer 16).
- `doc_coref/`: a small network over saved hidden states (`pack_features.py` builds `features_L16.pt` and `spans_L16.pt`, git-ignored) for the document-level links.
- `alignment_probe/`: extracts hidden states and trains the pointer head that predicts the word span of each node. The `align_head` of `serving/models.json` is this head, and the pipeline imports `alignment_probe.span` and `alignment_probe.extract`. The other three are not used by the current models.

Cluster use (JSON configs, local models, offline, checkpoints, splits by percentage): see `TRAINING_GUIDE.md`. Experiments with other models on the v3 data, and the common results table: see `EXPERIMENTS.md`.

We run all commands from this folder, for example `python -m sentence_parser.train --data ../trainsets/sentence --out OUT`. Both trainers take the same main options (`--data --out --model --epochs --lr --lora-r --max-len --batch-size --accum --seed --max-hours --resume --smoke`). We adapt both models, small Qwen3 models, with LoRA.

Tests: `cd .. && venv/bin/python -m pytest training/tests -q` (33 passed on 2026-12-09, about 2 minutes).

Our current models are the 2026-12-11 v2 runs (sentence parser and document level, set in `../serving/models.json`; numbers in `../models/README.md`). The 2026-12-05 and 2026-12-08 adapters are the earlier ones. The data comes from `../trainsets/` (we rebuild it from `../dataset/data/`). The rule-based aligner is runtime code and lives in `../pipeline/aligner.py`.

We moved these out of the repository (archived outside it, see `../docs/PATH_MAP.md`): the BART baseline trainer and its data copies, the earlier Qwen trainer with its experiment options (retrieval of similar sentences, glossary, document mode, previous-sentence context, size sweeps), and the generated notebooks that embedded copies of the code. As a result we can no longer re-run, from this repository, the 17-run comparison matrix that chose the model.

We have not verified a full run on Kaggle, speed with several GPUs, memory on a T4.
