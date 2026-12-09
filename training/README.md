# training: fine-tuning with LoRA, locally and on Kaggle

| folder | what |
|---|---|
| `umr_training/` | shared helpers: PENMAN graph tools, Smatch and related scores, device and precision choice, data-parallel helpers, checkpoints, progress lines, the reduced output vocabulary, and the helpers the Kaggle notebooks use |
| `sentence_parser/` | the sentence parser (text -> UMR sentence graph): `train`, `predict`, `evaluate`, `prepare_data` (see its README) |
| `doclevel/` | the document-level model (sentence graphs -> temporal, modal, coreference, same-event and relation links): `train` (see its README) |
| `kaggle/` | `build_package.py` (code zip and data zips), `build_notebooks.py` (short notebooks that unpack and run that code); see its README |
| `tests/` | pytest, CPU only: the library, the notebook helpers, a short run of the sentence-parser trainer |

All commands run from this folder, for example `python -m sentence_parser.train --data ../trainsets/sentence --out OUT`. Both trainers take the same main options (`--data --out --model --epochs --lr --lora-r --max-len --batch-size --accum --seed --max-hours --resume --smoke`). Both models are small Qwen3 models adapted with LoRA.

Tests: `cd .. && venv/bin/python -m pytest training/tests -q` (33 passed on 2026-12-09, about 2 minutes).

What the final models used: the sentence parser is the 2026-12-05 adapter and the document-level model the 2026-12-08 run (numbers in `../models/README.md`). Where the data comes from: `../trainsets/` (rebuilt from `../dataset/data/`). The rule-based aligner is runtime code and lives in `../pipeline/aligner.py`.

Not in the repository any more (archived outside it, see `../docs/PATH_MAP.md`): the BART baseline trainer and its data copies, the earlier Qwen trainer with its experiment options (retrieval of similar sentences, glossary, document mode, previous-sentence context, size sweeps), and the generated notebooks that embedded copies of the code. The 17-run comparison matrix that chose the model can therefore no longer be re-run from this repository.

Not verified here: a full run on Kaggle, speed with several GPUs, memory on a T4.
