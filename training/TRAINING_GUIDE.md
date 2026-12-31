# Training guide

How to train the two models (sentence parser and document-level model) on your own machine, on a GPU
server or on a cluster, with your own model, your own data and your own splits. Run every command from
this folder (`training/`).

Both trainers use LoRA on a causal language model (default `Qwen/Qwen3-1.7B`). The scripts are the
source of truth; the notebooks in `kaggle/` only unpack and call them.

## 1. Install

```
pip install -r requirements.txt     # torch, transformers>=5, peft, penman, smatch, numpy
```

Python 3.11, one CUDA GPU or more (nccl), or CPU / Apple MPS for smoke tests.

## 2. Configure a run: JSON file + command line

Every option can live in a JSON file and be overridden on the command line.

```
python -m sentence_parser.train --config configs/sentence_qwen3-1.7b.json
python -m sentence_parser.train --config configs/sentence_qwen3-1.7b.json --epochs 3 --batch-size 8
```

Precedence: **command line > JSON file > defaults of the script.**

- A key is any long option name, with dashes or underscores (`"batch-size"` or `"batch_size"`).
- Keys that start with `_` are comments.
- An unknown key is an error, so a typo cannot silently change a run.
- `--data` and `--out` may be in the file.
- Each run writes `OUT/run_config.json` with the options it really used. Copy it to repeat the run.

Examples: `configs/sentence_qwen3-1.7b.json`, `configs/doclevel_qwen3-1.7b.json`,
`configs/offline_local_model.json`.

## 3. Options

Both trainers (`sentence_parser.train`, `doclevel.train`). The two differ in a few names, shown as
sentence / document-level.

| option | default | meaning |
|---|---|---|
| `--config FILE` | | JSON file with any of the options below |
| `--data DIR` | required | folder with the training files (section 5) |
| `--out DIR` | required | output folder |
| `--model ID_OR_PATH` | `Qwen/Qwen3-1.7B` | Hugging Face id **or a local folder** |
| `--tokenizer ID_OR_PATH` | the model's | only if the tokenizer is somewhere else |
| `--offline` | off | never contact the hub (also on when `HF_HUB_OFFLINE=1`) |
| `--attn-impl` | library default | `sdpa`, `eager` or `flash_attention_2` |
| `--lora-targets a,b,c` | q,k,v,o,gate,up,down projections | module names that get LoRA |
| `--trust-remote-code` | off | allow the model's own code |
| `--epochs` | 5 / 4 | |
| `--lr` | 2e-4 | |
| `--lora-r` (`--r`) | 32 | LoRA rank; alpha is always 2 x rank |
| `--max-len` | 2048 / 4096 | prompt + answer tokens (longer sentence examples are dropped and counted) |
| `--batch-size` (`--bs`) | 4 / 1 | examples per GPU per forward pass |
| `--accum` | 2 / 8 | batches per optimizer step (see the note below) |
| `--seed` | 0 | |
| `--save-every N` | 1 | write a checkpoint every N epochs and after the last (0 = never) |
| `--resume DIR` | `OUT` | earlier output folder with `ckpt/state.pt` |
| `--max-hours H` | 0 | do not start an epoch that would end after H hours (0 = no limit) |
| `--log-every N` | 25 | progress line (and one row of `train_log.jsonl`) every N samples per process |
| `--progress auto\|bar\|lines` | auto | auto: a tqdm bar when stdout is a terminal, plain lines (one per `--log-every`) when it is a file (srun/sbatch logs, Kaggle); or force one |
| `--patience N` | 0 (off) | early stopping: stop when the gold-validation score (Smatch for the sentence parser, link F1 for document level) has not improved for N epochs; the best epoch is still restored and scored. Example: `--epochs 10 --patience 2` |
| `--tensorboard DIR` | none | also write the step history as TensorBoard scalars (needs the `tensorboard` package; without it a warning is printed and the option is ignored) |
| `--device cpu` | auto | sentence parser only; document level picks the GPU, then MPS, then CPU |
| `--smoke` | off | 8 train, 2 dev, 2 test examples: checks that everything runs |
| `--dev-from E` | 2 | document level: decode dev from epoch E on and keep the best epoch |

Effective batch = `batch-size x accum` **whatever the number of GPUs**: `accum` is divided by the
number of processes. With `--batch-size 4 --accum 8` you train with 32 examples per step on 1 GPU, and
each of 4 GPUs does `accum = 2`. If you want the batch to grow with the GPUs, raise `accum` yourself.
If memory runs out lower `--batch-size` and raise `--accum` by the same factor.

Precision is chosen from the GPU: bf16 on Ampere or newer, fp16 with a gradient scaler on older CUDA
(T4, P100), fp32 on CPU and Mac. LoRA weights are always fp32.

## 4. Use a model that is already on disk (no download)

```
python -m sentence_parser.train --data DATA --out OUT \
    --model /shared/models/Qwen3-1.7B --offline
```

With a local folder nothing is downloaded. `--offline` additionally forbids any call to the hub, which
is what you want on a compute node without internet. Download once on a login node:

```
huggingface-cli download Qwen/Qwen3-1.7B --local-dir /shared/models/Qwen3-1.7B
```

Notes:
- The adapter stores the base model path you trained with (`adapter_config.json`,
  `base_model_name_or_path`). If you move the adapter to another machine, edit that field or pass the
  base explicitly where the tool accepts it (`serving/models.json` has `base`).
- Other model families (Llama, Mistral, ...) normally work as they use the same projection names. If
  your model names them differently, pass `--lora-targets`. This was **not tested** with any model other
  than Qwen3.

## 5. Make the splits

The trainers read `train.jsonl`, `dev.jsonl` and a test file. Splits are made **by document** (no
document in two splits).

### 5a. The project's data (default): split of dataset v3

```
python -m umr_training.project_split                              # writes dataset/data/v3/splits.json (+ _report.json)
python -m sentence_parser.prepare_data --source v3                # gold only: 6,293 / 436 / 870 sentences
python -m sentence_parser.prepare_data --source v3+expansion      # + silver: train 14,909, silver_dev 1,606, silver_test 2,413
```

`splits.json` is the committed split: by document, shares in sentences, stratified by source group
(news, wikipedia, cosmopedia stories / how-to, tinystories, arxiv), seed 0. Gold (v3 reviewed): drawn as train 70%,
validation 10%, test 20%, and now 83 / 6 / 11 because 150 reviewed silver train documents joined its train part afterwards; the earlier `test_frozen` and `test_extra` documents are inside the gold test and the earlier
dev documents inside the gold validation, so old numbers stay comparable on those subsets (`subset` field of
`ours_test.jsonl`). Silver (expansion, rows with `excluded` skipped): drawn as train 75%, validation 10%, test 15%, now 68 / 13 / 19. Overall: test
16.2%, validation 10.1% of the 20,234 kept sentences. The shares are enforced (one point of tolerance). Score the gold test and the silver test **separately**
(gold is the main number); choose checkpoints on the gold validation (`dev.jsonl`), report the silver one
(`silver_dev.jsonl`, `silver_test.jsonl`) only. The build stops if any dev or test document is in train.
The structure gate (`dataset/code/v2/check_v2.py`) runs on the reviewed graphs; `--skip-gate` turns it off.

To make another stratified split of this data, pass the shares and a seed to `project_split`:
`--gold-test`, `--gold-dev`, `--silver-test`, `--silver-dev`, `--tolerance`, `--seed`. The earlier test and dev documents stay
pinned unless you add `--free` (then any share is reachable, but old scores stop being comparable). Example:
`python -m umr_training.project_split --free --seed 1 --gold-test 0.15 --out runs/splits_15.json`, then
`prepare_data --source v3+expansion --splits runs/splits_15.json --out runs/data_full_15`.

### 5b. Your own data, or a percentage split

The share you ask for is measured in **sentences**, because documents range from 1 to 100 sentences and
"20% of the documents" is not 20% of the data.

```
python -m umr_training.splits \
    --input my_sentences.jsonl --out runs/splits.json \
    --dev-frac 0.1 --test-frac 0.2 --seed 0
```

Real output on the first 4,362 reviewed sentences / 200 documents: test 20.04%, dev 10.09%, train 69.88% (it
prints the real shares and writes `runs/splits_report.json`). It is repeatable for the same `--seed`.

| option | meaning |
|---|---|
| `--input` | jsonl with one row per sentence and a document id column |
| `--group-by doc_id` | rows with the same value stay together |
| `--dev-frac`, `--test-frac` | share of the sentences (0.2 = 20%) |
| `--eval-pool FIELD=v1,v2` | only documents whose rows all have FIELD in {v1, v2} can go to dev or test, for example only the gold ones |
| `--stratify-by FIELD` | keep the share inside every value of FIELD, so dev and test mirror the training mix |
| `--allow-silver-eval` | allow dev/test from rows marked expansion/silver (not recommended) |
| `--seed` | 0 |

**Never split a file that mixes gold and silver rows without `--eval-pool`.** Dev and test would be drawn
from the silver documents and gold test documents would move into train, so the score could not be
compared with earlier ones (this happened in the 2026-12-16 run). The tool refuses when a row's `tier`,
`source`, `part` or `set` says expansion/silver and no pool is given. If the pool is smaller than the share
asked for, you get fewer sentences and a WARNING that says by how much.

Then build the trainer files from a flat splits file (`train`/`dev`/test keys of document ids) with the
`v2` reader, which takes any such file and any sentences file:

```
python -m sentence_parser.prepare_data --source v2 --splits runs/splits.json --sentences my_sentences.jsonl --out runs/data_sentence
```

(`--source v3` reads only the project split of 5a.) The document-level builder has no option for your own
files: it reads the project's `documents.jsonl`.

`--skip-gate` on `sentence_parser.prepare_data` turns off our structure gate (use it for your own data,
whose graphs do not follow our conventions).

Your own data: a jsonl with `doc_id`, `sent_id`, `text`, `graph` (PENMAN) per sentence, and for the
sentence parser an `inventory.jsonl` of allowed concepts in the data folder. Document-level data needs
the document-level annotation as well (`documents.jsonl`); see `../dataset/README.md`.

## 6. Train

One GPU, CPU or Mac:

```
python -m sentence_parser.train --config configs/sentence_qwen3-1.7b.json --data runs/data_sentence --out runs/sentence
python -m doclevel.train        --config configs/doclevel_qwen3-1.7b.json --data runs/data_doclevel --out runs/doclevel
```

Several GPUs on one machine (one process per GPU, the whole model in each):

```
torchrun --nproc_per_node=4 -m sentence_parser.train --config configs/sentence_qwen3-1.7b.json ...
```

First check that everything runs (a few minutes on CPU): add `--smoke`.

### Checkpoints and resuming

- `OUT/ckpt/state.pt` holds the trainable weights, optimizer, scheduler, scaler, epoch and log. It is
  written to a temporary name and renamed, so a kill in the middle never leaves a broken file.
- `--save-every N` sets how often (every N epochs and after the last one; 0 = never).
- Continue: run the same command again with the same `--out`; both trainers pick up `OUT/ckpt` by
  themselves. `--resume DIR` reads the checkpoint of another folder instead, for example a read-only
  earlier output.
- A resumed run repeats the batch order of its epoch, because it depends only on (seed, epoch).
- Checkpoints are per epoch. There is **no checkpoint inside an epoch**: with a very large dataset an
  epoch that is killed is repeated from its start.
- `--max-hours H` stops cleanly before an epoch that would not fit, then runs the final evaluation. Set
  it a bit below the job's wall time and resubmit the same command.

### What a run writes in `OUT`

`run_config.json` (options used), `metrics.json` (config, per-epoch log, dev and test scores),
`predictions.jsonl`, `adapter/` (last epoch), `best_adapter/` (best dev epoch, used for the final
scores), `keep_tokens.json` (the reduced output vocabulary, needed to use the adapter), `ckpt/state.pt`.

## 7. SLURM

Process ids: `torchrun` sets `RANK`, `WORLD_SIZE` and `LOCAL_RANK` and the trainers read them (this also covers
`srun torchrun`). With a plain `srun` (one task per GPU) there is no `torchrun`: if those variables are absent the
trainers read `SLURM_PROCID`, `SLURM_NTASKS` and `SLURM_LOCALID`, and when more than one task runs they fill in
`MASTER_ADDR` (first node of `SLURM_JOB_NODELIST`) and `MASTER_PORT` (10000 + job id mod 20000) if you did not set
them. If SLURM binds one GPU to each task (`--gpus-per-task=1`), the process uses the GPU it sees as `cuda:0`.

**Option A: one node, `torchrun` (the whole job is one task)**

```
#!/bin/bash
#SBATCH --job-name=umr-sentence
#SBATCH --nodes=1
#SBATCH --gres=gpu:4
#SBATCH --cpus-per-task=16
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out

module load cuda   # whatever your site uses
source /path/to/venv/bin/activate
export HF_HUB_OFFLINE=1            # compute nodes without internet
export OMP_NUM_THREADS=4
cd /path/to/SEMPROJ/training

# --max-hours stops cleanly before the wall time; resubmit the same command to continue
torchrun --standalone --nproc_per_node=4 -m sentence_parser.train \
    --config configs/sentence_qwen3-1.7b.json \
    --data runs/data_sentence --out runs/sentence \
    --model /shared/models/Qwen3-1.7B --offline \
    --batch-size 4 --accum 8 --max-hours 11.5 --epochs 10 --patience 2
```

**Option B: plain `srun`, one task per GPU (one or more nodes)**

```
#!/bin/bash
#SBATCH --job-name=umr-sentence
#SBATCH --nodes=2
#SBATCH --ntasks-per-node=4
#SBATCH --gpus-per-task=1
#SBATCH --cpus-per-task=8
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out

source /path/to/venv/bin/activate
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=4
cd /path/to/SEMPROJ/training

srun python -m sentence_parser.train \
    --config configs/sentence_qwen3-1.7b.json --data runs/data_sentence --out runs/sentence \
    --model /shared/models/Qwen3-1.7B --offline --batch-size 4 --accum 8 --max-hours 11.5
```

`srun torchrun --nnodes=$SLURM_NNODES --nproc_per_node=4 --rdzv-backend=c10d --rdzv-endpoint=$HEAD:29500 -m ...`
(one task per node) works too. The log file of a job is not a terminal, so `--progress auto` writes plain lines;
add `--progress bar` only for an interactive `srun --pty`.

On the first submission there is no checkpoint and it starts at epoch 1; resubmitting the same script
continues from `runs/sentence/ckpt`.

What a run records in `OUT` besides the results: `train_log.jsonl` (one row per `--log-every` samples of the main
process: `epoch`, `step`, `samples`, `loss` (mean since the previous row), `lr`, `grad_norm`, `elapsed_s`) and in
`metrics.json` a `run_stats` section: start and end time, wall minutes, GPU name and visible GPUs, number of
processes, and per epoch the minutes of training and of the dev decoding, samples/s and tokens/s (all processes
together; tokens are the prompt + answer tokens of the examples seen). The epoch rows of `metrics.json` carry the
same numbers.

## 8. What is and is not verified

Verified (2026-12-16, one Mac, CPU): `--smoke` run of the sentence parser with a JSON config, a local
model name and `--offline`; JSON config parsing for both trainers; the split tool; the checkpoint
schedule; the existing CPU tests plus `tests/test_cluster_options.py`.

Not verified: the progress bars, early stopping, step log and SLURM variables were tested on CPU and with unit tests only (not under SLURM, not with several processes or on CUDA); any run on CUDA with these changes, several GPUs or several nodes (for more than one node
use `torchrun --nnodes N --rdzv-backend c10d --rdzv-endpoint HOST:PORT`; the code reads `RANK`,
`WORLD_SIZE` and `LOCAL_RANK` but we never ran it), `--attn-impl flash_attention_2`, models other than
Qwen3, and `--lora-targets` with another architecture. The model is replicated on every GPU
(data parallel); models that do not fit on one GPU would need FSDP or quantization, which the trainers
do not have.
