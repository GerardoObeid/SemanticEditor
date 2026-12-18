"""Write training/kaggle/notebooks/{sentence_parser,doclevel,parse,pipeline_batch}.ipynb from short templates.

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
        "Trains the model that writes the document-level links of one sentence, from the v2 document "
        "layer (200 documents, the same split by document as the sentence parser). The labels were "
        "written by models and checked by rules and model reviewers, not by people: the F1 is "
        "agreement with them on held-out documents, not correctness. The dev set is decoded after "
        "every epoch from epoch 2 and the best epoch is kept (best_adapter/).",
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


PIPELINE_BOOTSTRAP = """
# Unzip the code and the three models into one project folder (the layout of the repository), then use
# the helpers of umr_training from it.
import glob
import os
import sys
import zipfile

PROJECT = "/kaggle/working/project"
for name in ("pipeline_code.zip", "pipeline_models.zip"):
    found = glob.glob("/kaggle/input/**/" + name, recursive=True)
    assert found, name + " is not attached to this notebook"
    zipfile.ZipFile(found[0]).extractall(PROJECT)
sys.path.insert(0, PROJECT + "/training")
from umr_training import notebook
"""


def pipeline_batch_cells():
    description = """
# Whole pipeline over many documents (Kaggle)
Sentence parser (v2 adapter) -> alignment head -> document-level model (v2) -> UMR text, as
`Pipeline.parse_document` with the sentences given (they are NOT split again). The documents are
dealt to 2 shards (balanced by sentence count); with two GPUs each shard runs on its own GPU.
The output is MODEL OUTPUT, not reviewed.

**Kaggle settings:** accelerator GPU T4 x2, Internet on (the base model is downloaded from the
Hugging Face hub). **Attach:** `pipeline_code.zip`, `pipeline_models.zip` (both made by
`training/kaggle/build_package.py`) and the folder `dataset/data/expansion_b100` as a dataset (the
notebook looks for `doc_ids.json` and `sentences.jsonl` there). **To go on after a stop** (the session
ended, or `MAX_HOURS` was reached): add the OUTPUT of the stopped run as an input
(Add input > Notebook output); finished documents are copied and skipped. Keep two shards always
(a run resumes only shards of the same number).

**Result:** `out/sentences.jsonl` (one line per sentence: graph, alignment, flags),
`out/documents.jsonl` (one line per document: annotation in the v2 format, validator problems, UMR
text, flags), `out/errors.jsonl`, `out/summary.json`, all zipped as `pipeline_out.zip`.
Flags: `beam_retry` (greedy gave no valid graph), `no_valid_graph`, `gate_issues` (frequent: it is
not a good filter on its own), unaligned nodes, `validator_problems`, `sentences_left_out`.
"""
    find = """
from pathlib import Path

ids = notebook.find_input("**/doc_ids.json")
assert ids, "attach the folder dataset/data/expansion_b100 (doc_ids.json, sentences.jsonl)"
INPUT = Path(ids).parent / "sentences.jsonl"
OLD = notebook.find_input("**/shard0/documents.jsonl")  # an earlier run attached as input
OLD = str(Path(OLD).parents[1]) if OLD else ""
LIMIT_DOCS = 0  # 0 = all 400 documents; a small number is a quick test
MAX_HOURS = 10.5  # stop starting documents after this (Kaggle ends a session at 12 h)
print("input:", INPUT, "| earlier run:", OLD or "none", "| docs:", LIMIT_DOCS or "all")
"""
    run = """
import os
import subprocess
import sys
import time

OUT = "/kaggle/working/out"
SHARDS = 2
parallel = notebook.gpu_count() >= 2


def launch(k):
    args = [sys.executable, "-m", "pipeline.batch_run", "--input", str(INPUT), "--shard", f"{k}/{SHARDS}",
            "--out", f"{OUT}/shard{k}", "--vllm-python", VLLM_PY,
                "--max-hours", str(MAX_HOURS if parallel else MAX_HOURS / SHARDS)]
    if OLD:
        args += ["--resume-from", f"{OLD}/shard{k}"]
    if LIMIT_DOCS:
        args += ["--limit-docs", str(LIMIT_DOCS)]
    env = dict(os.environ, PYTHONPATH=PROJECT, CUDA_VISIBLE_DEVICES=str(k) if parallel else "0")
    os.makedirs(OUT, exist_ok=True)
    return subprocess.Popen(args, cwd=PROJECT, env=env, stdout=open(f"{OUT}/shard{k}.log", "w"),
                            stderr=subprocess.STDOUT, text=True)


def last_line(k):
    lines = [l for l in open(f"{OUT}/shard{k}.log").read().splitlines() if "[batch]" in l]
    return lines[-1] if lines else "(starting)"


def wait(procs):
    while any(p.poll() is None for p in procs.values()):
        time.sleep(60)
        for k in procs:
            print(f"shard {k}:", last_line(k), flush=True)


if parallel:
    procs = {k: launch(k) for k in range(SHARDS)}
    wait(procs)
else:
    for k in range(SHARDS):  # one GPU: the shards one after the other
        procs = {k: launch(k)}
        wait(procs)
for k in range(SHARDS):
    print(f"shard {k} finished:", last_line(k))
"""
    merge = """
import json

for name in ("sentences", "documents", "errors"):
    with open(f"{OUT}/{name}.jsonl", "w") as merged:
        for k in range(SHARDS):
            path = f"{OUT}/shard{k}/{name}.jsonl"
            if os.path.exists(path):
                merged.write(open(path).read())
rows = [json.loads(l) for l in open(f"{OUT}/sentences.jsonl")]
docs = [json.loads(l) for l in open(f"{OUT}/documents.jsonl")]
summary = {
    "documents": len(docs),
    "sentences": len(rows),
    "no_valid_graph": sum(not r["valid"] for r in rows),
    "beam_retry": sum(r["beam_retry"] for r in rows),
    "gate_issues": sum("gate_issues" in r["flags"] for r in rows),
    "documents_with_validator_problems": sum(d["n_problems"] > 0 for d in docs),
    "documents_with_left_out_sentences": sum(bool(d["left_out"]) for d in docs),
    "errors": sum(1 for _ in open(f"{OUT}/errors.jsonl")),
}
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1)
print(json.dumps(summary, indent=1))
notebook.zip_outputs(OUT, "/kaggle/working/pipeline_out.zip")
"""
    cells = [markdown(description), code(PIPELINE_BOOTSTRAP), code(INSTALL), code(find), code(GPUS)]
    return cells + [code(run), code(merge)]


VLLM_VERSION = "0.10.2"  # a release that still has the V0 engine (the T4, compute capability 7.5, needs it) and installs on Python 3.13

VLLM_BOOTSTRAP = """
# Unzip the code and the models into one project folder (the layout of the repository). Kaggle may have
# unpacked the zips already: both forms are accepted.
import glob
import os
import shutil
import sys
import zipfile

PROJECT = "/kaggle/working/project"
os.makedirs(PROJECT, exist_ok=True)
for name, marker in (("pipeline_code.zip", "pipeline/vllm_run.py"), ("pipeline_models.zip", "models")):
    found = glob.glob("/kaggle/input/**/" + name, recursive=True)
    if found and os.path.isfile(found[0]):
        zipfile.ZipFile(found[0]).extractall(PROJECT)
        continue
    roots = [p[: -len(marker)] for p in glob.glob("/kaggle/input/**/" + marker, recursive=True)
             if "/kaggle/working" not in p]
    assert roots, name + " is not attached to this notebook (neither the zip nor its unpacked files)"
    shutil.copytree(roots[0], PROJECT, dirs_exist_ok=True)
sys.path.insert(0, PROJECT + "/training")
from umr_training import notebook
"""

VLLM_INSTALL = f"""
# peft, smatch, penman for the Hugging Face stages (system python, the versions the models were made
# with). vLLM 0.10 needs transformers 4.x, so it gets its OWN venv; vllm_run runs the stages
# `sentences` and `docs` with that python (--vllm-python), the others with this one.
# The T4 has compute capability 7.5: no bf16 (the code uses fp16) and no V1 engine (VLLM_USE_V1=0).
notebook.install_requirements()
import subprocess, sys
VENV = "/kaggle/working/venv_vllm"
subprocess.run([sys.executable, "-m", "venv", VENV], check=True)
VLLM_PY = VENV + "/bin/python"
subprocess.run([VLLM_PY, "-m", "pip", "install", "-q", "vllm=={VLLM_VERSION}", "transformers==4.57.*",
                "penman", "smatch"], check=True)
os.environ["VLLM_USE_V1"] = "0"
print(subprocess.run([VLLM_PY, "-c",
      "import importlib.metadata as m; print({{n: m.version(n) for n in ('vllm','torch','transformers')}})"],
      capture_output=True, text=True).stdout)
"""


def pipeline_vllm_cells():
    description = """
# Whole pipeline over many documents, with vLLM (Kaggle)
Same inputs and outputs as `pipeline_batch.ipynb`, faster: the sentence parser and the document-level
model generate with vLLM (LoRA, fp16, greedy); the alignment head and the fallback for invalid graphs
use the Hugging Face model; the assembly (cleaner, validator, UMR text) is the same code. Stages, one
process each: sentences (vLLM) -> fallback (HF, only invalid graphs) -> docs (vLLM) -> align (HF) ->
assemble. Resumable stage by stage. Output is MODEL OUTPUT, not reviewed; every sentence has
`decoder` = vllm | hf_fallback.

**Settings:** GPU T4 x2, Internet on. **Attach:** `pipeline_code.zip`, `pipeline_models.zip` and the
folder with `doc_ids.json` + `sentences.jsonl`. **The notebook first runs a CHECK** (`COMPARE`): about
80 sentences of the input with the Hugging Face pipeline and with vLLM, and prints the agreement
(Smatch, invalid rate, links) and the speed. It stops there unless `FULL = True`; set it after reading
the check. Not verified here: vLLM was not run on a T4 when this was written.
"""
    find = """
from pathlib import Path

ids = notebook.find_input("**/doc_ids.json")
assert ids, "attach the folder with doc_ids.json and sentences.jsonl"
INPUT = Path(ids).parent / "sentences.jsonl"
OLD = notebook.find_input("**/shard0/documents.jsonl")  # an earlier run attached as input
OLD = str(Path(OLD).parents[1]) if OLD else ""
COMPARE = True  # the check on about 80 sentences
FULL = False  # the whole input: set True after reading the check
LIMIT_DOCS = 0  # 0 = all documents
MAX_HOURS = 10.5
print("input:", INPUT, "| earlier run:", OLD or "none")
"""
    compare = """
import json
import subprocess
import time

CMP = "/kaggle/working/compare"
if COMPARE:
    os.makedirs(CMP, exist_ok=True)
    rows = [json.loads(l) for l in open(INPUT)]
    by_doc = {}
    for r in rows:
        by_doc.setdefault(r["doc_id"], []).append(r)
    names = list(by_doc)
    picked, total = [], 0
    for d in names[:: max(len(names) // 12, 1)]:  # spread over the file (the sources come in blocks)
        if total >= 80:
            break
        if len(by_doc[d]) <= 30:
            picked.append(d)
            total += len(by_doc[d])
    with open(CMP + "/input.jsonl", "w") as f:
        for d in picked:
            f.writelines(json.dumps(r) + "\\n" for r in by_doc[d])
    print(len(picked), "documents,", total, "sentences:", picked)
    env = dict(os.environ, PYTHONPATH=PROJECT, VLLM_USE_V1="0")
    for name, module in (("hf", "pipeline.batch_run"), ("vllm", "pipeline.vllm_run")):
        start = time.time()
        subprocess.run([sys.executable, "-m", module, "--input", CMP + "/input.jsonl", "--out", f"{CMP}/{name}"]
                       + (["--vllm-python", VLLM_PY] if name == "vllm" else []),
                       cwd=PROJECT, env=env, check=True)
        print(name, "total seconds incl. model loading:", round(time.time() - start))
    subprocess.run([sys.executable, "-m", "pipeline.compare_runs", "--a", CMP + "/hf", "--b", CMP + "/vllm",
                    "--names", "hf", "vllm", "--out", CMP + "/report.json"], cwd=PROJECT, env=env, check=True)
"""
    run = """
OUT = "/kaggle/working/out"
SHARDS = 2
if FULL:
    parallel = notebook.gpu_count() >= 2
    os.makedirs(OUT, exist_ok=True)

    def launch(k):
        args = [sys.executable, "-m", "pipeline.vllm_run", "--input", str(INPUT), "--shard", f"{k}/{SHARDS}",
                "--out", f"{OUT}/shard{k}", "--vllm-python", VLLM_PY,
                "--max-hours", str(MAX_HOURS if parallel else MAX_HOURS / SHARDS)]
        if OLD:
            args += ["--resume-from", f"{OLD}/shard{k}"]
        if LIMIT_DOCS:
            args += ["--limit-docs", str(LIMIT_DOCS)]
        env = dict(os.environ, PYTHONPATH=PROJECT, VLLM_USE_V1="0",
                   CUDA_VISIBLE_DEVICES=str(k % notebook.gpu_count()) if parallel else "0")
        return subprocess.Popen(args, cwd=PROJECT, env=env, stdout=open(f"{OUT}/shard{k}.log", "w"),
                                stderr=subprocess.STDOUT, text=True)

    def last_line(k):
        lines = [l for l in open(f"{OUT}/shard{k}.log").read().splitlines() if l.startswith("[")]
        return lines[-1] if lines else "(starting)"

    def wait(procs):
        while any(p.poll() is None for p in procs.values()):
            time.sleep(60)
            for k in procs:
                print(f"shard {k}:", last_line(k), flush=True)

    if parallel:
        procs = {k: launch(k) for k in range(SHARDS)}
        wait(procs)
    else:
        for k in range(SHARDS):
            procs = {k: launch(k)}
            wait(procs)
    for k in range(SHARDS):
        print(f"shard {k} finished:", last_line(k))
"""
    merge = """
if FULL:
    for name in ("sentences", "documents", "errors"):
        with open(f"{OUT}/{name}.jsonl", "w") as merged:
            for k in range(SHARDS):
                path = f"{OUT}/shard{k}/{name}.jsonl"
                if os.path.exists(path):
                    merged.write(open(path).read())
    rows = [json.loads(l) for l in open(f"{OUT}/sentences.jsonl")]
    docs = [json.loads(l) for l in open(f"{OUT}/documents.jsonl")]
    summary = {
        "documents": len(docs),
        "sentences": len(rows),
        "no_valid_graph": sum(not r["valid"] for r in rows),
        "hf_fallback": sum(r.get("decoder") == "hf_fallback" for r in rows),
        "beam_retry": sum(r["beam_retry"] for r in rows),
        "gate_issues": sum("gate_issues" in r["flags"] for r in rows),
        "documents_with_validator_problems": sum(d["n_problems"] > 0 for d in docs),
        "documents_with_left_out_sentences": sum(bool(d["left_out"]) for d in docs),
        "errors": sum(1 for _ in open(f"{OUT}/errors.jsonl")),
    }
    json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))
    notebook.zip_outputs(OUT, "/kaggle/working/pipeline_out.zip")
elif COMPARE:
    notebook.zip_outputs(CMP, "/kaggle/working/compare.zip")
"""
    cells = [markdown(description), code(VLLM_BOOTSTRAP), code(VLLM_INSTALL), code(find), code(GPUS)]
    return cells + [code(compare), code(run), code(merge)]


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
    write_notebook("pipeline_batch", pipeline_batch_cells())
    write_notebook("pipeline_vllm", pipeline_vllm_cells())


if __name__ == "__main__":
    main()
