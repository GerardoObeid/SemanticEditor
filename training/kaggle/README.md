# Training on Kaggle

The notebooks hold no project code. They unzip a code dataset and call the helpers in
`umr_training/notebook.py`. Nothing here was run on Kaggle yet (see the last section).

## 1. Build the zips

    venv/bin/python training/kaggle/build_package.py --check
    venv/bin/python training/kaggle/build_notebooks.py        # rewrites notebooks/*.ipynb

Written to `training/kaggle/dist/` (git-ignored):

| zip | content |
|---|---|
| `umr_training_code.zip` | `umr_training/`, `sentence_parser/`, `doclevel/` (.py files only) |
| `data_sentence_parser.zip` | `trainsets/sentence`: train, dev, ours_test, inventory |
| `data_doclevel.zip` | `trainsets/doclevel`: train, dev, test |
| `adapter_sentence_parser.zip` | `models/sentence_parser/adapter` (skipped if missing; for `parse.ipynb`) |

`--check` verifies the zips contain what the notebooks import and run, and that every code cell
compiles. Rebuild the code zip after every change to the code.

## 2. Create the Kaggle datasets

On kaggle.com: Datasets > New Dataset, upload one zip per dataset (keep the zip as a file, or let
Kaggle extract it: the notebooks accept both). Suggested names: `umr-training-code`,
`umr-data-sentence-parser`, `umr-data-doclevel`, `umr-adapter-sentence-parser`.

## 3. Run a notebook

Upload `notebooks/<name>.ipynb`, set the accelerator to GPU T4 x2 and Internet on, attach the
datasets named in its first cell, then Save & Run All (a committed run keeps its outputs).

| notebook | attach | output |
|---|---|---|
| `sentence_parser.ipynb` | code, data_sentence_parser | `sentence_parser_outputs.zip`, `..._ckpt.zip` |
| `doclevel.ipynb` | code, data_doclevel | `doclevel_outputs.zip`, `..._ckpt.zip` |
| `parse.ipynb` | code, adapter, a `sentences.jsonl` | `parsed.zip` |

Cells: description, unpack the code, install peft/smatch/penman (and remove the old torchao), find
the data and an earlier output, list the GPUs, train with one process per GPU, zip the outputs,
show the metrics.

## 4. When Kaggle stops a session

A session ends after 12 hours. The trainers save `ckpt/state.pt` after every epoch and stop
starting new epochs after `--max-hours 8`, then evaluate. If the run stopped before the last epoch
(or the session died): open the committed output, then create a new run of the same notebook with
that notebook's OUTPUT added as an input (Add input > Notebook output). The notebook finds
`ckpt/state.pt` there and passes `--resume <folder>`; training goes on from the next epoch.

## Not verified here

- A real Kaggle run (dataset upload, the unzip cell on Kaggle's real paths, notebook execution).
- Multi-GPU speed and `nccl` on two T4s (only two CPU processes with gloo were tried).
- GPU memory on a T4 (the peak numbers printed are 0.0 on a CPU).
- `sentence_parser` notebooks end to end: they follow the CLI contract of the sentence trainer.
