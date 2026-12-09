# training: fine-tuning with LoRA, locally and on Kaggle

| folder | what |
|---|---|
| `umr_training/` | shared helpers: PENMAN graph tools, Smatch and related scores, device and precision choice, data-parallel helpers, checkpoints, progress lines, the reduced output vocabulary, and the helpers the Kaggle notebooks use |
| `sentence_parser/` | the sentence parser (text -> UMR sentence graph): `train`, `predict`, `evaluate`, `prepare_data` (see its README) |
| `doclevel/` | the document-level model (sentence graphs -> temporal, modal, coreference, same-event and relation links): `train` (see its README) |
| `kaggle/` | `build_package.py` (code zip and data zips), `build_notebooks.py` (short notebooks that unpack and run that code); see its README |
| `tests/` | pytest, CPU only: the library, the notebook helpers, a short run of the sentence-parser trainer |

We run all commands from this folder, for example `python -m sentence_parser.train --data ../trainsets/sentence --out OUT`. Both trainers take the same main options (`--data --out --model --epochs --lr --lora-r --max-len --batch-size --accum --seed --max-hours --resume --smoke`). We adapt both models, small Qwen3 models, with LoRA.

Tests: `cd .. && venv/bin/python -m pytest training/tests -q` (33 passed on 2026-12-09, about 2 minutes).

Our final models are the 2026-12-05 adapter for the sentence parser and the 2026-12-08 run for the document-level model (numbers in `../models/README.md`). The data comes from `../trainsets/` (we rebuild it from `../dataset/data/`). The rule-based aligner is runtime code and lives in `../pipeline/aligner.py`.

We moved these out of the repository (archived outside it, see `../docs/PATH_MAP.md`): the BART baseline trainer and its data copies, the earlier Qwen trainer with its experiment options (retrieval of similar sentences, glossary, document mode, previous-sentence context, size sweeps), and the generated notebooks that embedded copies of the code. As a result we can no longer re-run, from this repository, the 17-run comparison matrix that chose the model.

We have not verified a full run on Kaggle, speed with several GPUs, memory on a T4.
