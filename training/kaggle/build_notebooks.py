"""Write training/kaggle/notebooks/{sentence_parser,doclevel,parse}.ipynb from short templates.

    python training/kaggle/build_notebooks.py

The notebooks hold no project source code: they unzip umr_training_code.zip (see build_package.py)
and call the helpers in umr_training/notebook.py. The text of the cells is here, in this file."""

import json
from pathlib import Path

NOTEBOOKS = Path(__file__).resolve().parent / "notebooks"


def markdown(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip().splitlines(True)}


def code(text):
    return {
        "cell_type": "code",
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": text.strip().splitlines(True),
    }


BOOTSTRAP = """
# Python can import from a zip: take the helpers from it, then unzip the code into the working folder.
import glob
import sys

HERE = "/kaggle/input/**/"
zips = glob.glob(HERE + "umr_training_code.zip", recursive=True)
folders = glob.glob(HERE + "umr_training/__init__.py", recursive=True)
sys.path.insert(0, zips[0] if zips else folders[0].rsplit("/umr_training/", 1)[0])
from umr_training import notebook

sys.path.insert(0, str(notebook.unpack_code()))
"""

INSTALL = """
# Kaggle lacks peft, smatch and penman; its old torchao would stop peft (removed first).
notebook.install_requirements()
"""

GPUS = """
from umr_training import devices

for name, memory_gb in devices.gpu_report():
    print(f"{name}: {memory_gb} GB")
print("GPUs counted by torch:", notebook.gpu_count())
"""

ZIP_NOTE = (
    "Kaggle stops a session after 12 hours. The trainer saves a checkpoint after every epoch and "
    "stops by itself after 8 hours of training. To go on after a stop, add the OUTPUT of the "
    "stopped run as an input of this notebook (Add input > Notebook output): it is found "
    "automatically and training resumes from its checkpoint."
)


def training_notebook(title, summary, module, run_dir, data_name, data_marker, zip_names, zip_stem):
    """A training notebook: install, find data, run with one process per GPU, zip, show metrics."""
    description = f"""
# {title}
{summary}

**Kaggle settings:** accelerator GPU T4 x2, Internet on (the base model is downloaded from the
Hugging Face hub). **Attach these datasets:** `umr_training_code.zip` (the code) and
`{data_name}.zip` (the data), both made by `training/kaggle/build_package.py`. {ZIP_NOTE}
"""
    data = f"""
DATA = notebook.find_dataset("{data_name}", "{data_marker}")
RESUME = notebook.resume_args()
print("data:", DATA)
"""
    run = f"""
RUN = "/kaggle/working/{run_dir}"
notebook.run_torchrun(
    "{module}",
    ["--data", DATA, "--out", RUN, "--max-hours", 8] + RESUME,
)
"""
    zips = f"""
# Small zip: what you need to use the model. The checkpoint is zipped apart (it is large).
notebook.zip_outputs(RUN, "/kaggle/working/{zip_stem}.zip", {zip_names!r})
notebook.zip_outputs(RUN, "/kaggle/working/{zip_stem}_ckpt.zip", ["ckpt"])
"""
    cells = [markdown(description), code(BOOTSTRAP), code(INSTALL), code(data), code(GPUS)]
    cells += [code(run), code(zips), code("notebook.show_metrics(RUN)")]
    return cells


def sentence_parser_cells():
    return training_notebook(
        "Sentence parser: LoRA fine-tuning of Qwen (Kaggle)",
        "Trains the text-to-UMR-graph parser on `trainsets/sentence` and scores dev and our test sentences.",
        "sentence_parser.train",
        "sentence_run",
        "data_sentence_parser",
        "train.jsonl",
        None,
        "sentence_parser_outputs",
    )


def doclevel_cells():
    names = ["adapter", "metrics.json", "predictions.jsonl", "keep_tokens.json"]
    return training_notebook(
        "Document-level links: LoRA fine-tuning of Qwen (Kaggle)",
        "Trains the model that writes the document-level links of one sentence, from Gemini SILVER "
        "annotations. The F1 printed at the end is agreement with Gemini on held-out documents, "
        "not correctness.",
        "doclevel.train",
        "doclevel_run",
        "data_doclevel",
        "train.jsonl",
        names,
        "doclevel_outputs",
    )


def parse_cells():
    description = """
# Parse sentences to UMR graphs with the trained adapter (Kaggle)
Runs `sentence_parser.predict` over a file of sentences with the sentence-parser adapter.

**Kaggle settings:** accelerator GPU T4 (one GPU is enough), Internet on. **Attach:**
`umr_training_code.zip`, `adapter_sentence_parser.zip`, and a dataset with your sentences as a JSONL
file named `sentences.jsonl` (if there is none, the demo uses the first 20 test sentences of
`data_sentence_parser.zip`). `data_sentence_parser.zip` must be attached either way: it holds the
concept inventory the decoder needs. Set `LIMIT` to the number of sentences to parse (0 = all).
"""
    find = """
adapter = notebook.find_dataset("adapter_sentence_parser", "adapter_config.json")
data = notebook.find_dataset("data_sentence_parser", "inventory.jsonl")
INVENTORY = data / "inventory.jsonl"
INPUT = notebook.find_input("**/sentences.jsonl")
LIMIT = 0
if INPUT is None:
    INPUT, LIMIT = data / "ours_test.jsonl", 20
print("adapter:", adapter, "| input:", INPUT, "| inventory:", INVENTORY, "| limit:", LIMIT)
"""
    run = """
OUT = "/kaggle/working/parsed"
notebook.run_module(
    "sentence_parser.predict",
    [
        "--adapter", adapter, "--input", INPUT, "--out", OUT, "--limit", LIMIT,
        "--inventory", INVENTORY, "--gen-batch", 16,
    ],
)
"""
    show = """
import os

for name in sorted(os.listdir(OUT)):
    print(name)
notebook.zip_outputs(OUT, "/kaggle/working/parsed.zip")
"""
    cells = [markdown(description), code(BOOTSTRAP), code(INSTALL), code(find), code(GPUS)]
    return cells + [code(run), code(show)]


def write_notebook(name, cells):
    notebook = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    for number, cell in enumerate(cells):
        cell["id"] = f"cell{number}"
    NOTEBOOKS.mkdir(parents=True, exist_ok=True)
    path = NOTEBOOKS / f"{name}.ipynb"
    path.write_text(json.dumps(notebook, indent=1) + "\n")
    print(f"wrote {path.name}: {len(cells)} cells")


def main():
    write_notebook("sentence_parser", sentence_parser_cells())
    write_notebook("doclevel", doclevel_cells())
    write_notebook("parse", parse_cells())


if __name__ == "__main__":
    main()
