# Running experiments

How to build the data, train a sentence parser with any model, and report the result in the same table as
everyone else. `TRAINING_GUIDE.md` has the details (install, every option, SLURM). Run all commands from
`training/`. We use one seed (0).

## The data

| | sentences | documents | train | validation | test |
|---|---|---|---|---|---|
| Gold (`dataset/data/v3/reviewed`, every graph reviewed) | 7,599 | 350 | 6,293 (281 docs, 83%) | 436 (24 docs, 6%) | 870 (45 docs, 11%) |
| Silver (the expansion, `dataset/data/v3/expansion`) | 12,635 | 569 | 8,616 (390 docs, 68%) | 1,606 (67 docs, 13%) | 2,413 (112 docs, 19%) |

All the gold is used. The silver graphs were written by our own parser and not reviewed one by one (blind
samples suggest about 17% of its sentences have a major error), so the gold test is the main number and the
silver test is a secondary check. The gold test is large (870 sentences) on purpose: with a few hundred sentences,
differences of one or two points were noise.

On 2026-12-31, 150 silver train documents (3,237 sentences) that models had reviewed at both levels, not a person, joined the
gold train part (`set` = `expansion_reviewed_2026_12`). The gold validation and test have the same documents and sentence
graphs as before. A SHORT run made before that date had 3,056 training sentences: say which one you used.

Two setups:

- **SHORT**: gold only. Train 6,293, validation 436, test 870.
- **FULL**: gold plus the silver train part. Train 14,909; the gold validation and test stay the same, and the
  silver validation (1,606) and test (2,413) are scored separately.

```
python -m sentence_parser.prepare_data --source v3 --out runs/data_short             # SHORT
python -m sentence_parser.prepare_data --source v3+expansion --out runs/data_full    # FULL
```

The split is in `dataset/data/v3/splits.json`. It is made by document (no document is in two parts), with the
shares counted in sentences and stratified by source (news, wikipedia, cosmopedia stories and how-to,
tinystories, arxiv); the gold test includes the older `test_frozen` (180 sentences) and `test_extra` (131)
documents, which `ours_test.jsonl` marks in its `subset` field. The build stops if a validation or test
document is also in train.

The shares of the draw are gold 70 / 10 / 20 and silver 75 / 10 / 15 (train / validation / test); the 150 documents joined
the gold after it, which gives the shares of the table above. They are respected: the
split tool stops if a real share is more than one point away from the one asked for, or if gold is missing
from train, validation or test. Overall, the test is 16.2% and the validation 10.1% of the 20,234 kept
sentences.

### Another split

`project_split` makes the splits file; `prepare_data` builds the data folders from it. The split is stratified by
source group, by document, with the shares counted in sentences:

```
python -m umr_training.project_split --seed 1 --out runs/splits_s1.json
python -m sentence_parser.prepare_data --source v3 --splits runs/splits_s1.json --out runs/data_short_s1
python -m sentence_parser.prepare_data --source v3+expansion --splits runs/splits_s1.json --out runs/data_full_s1
```

Options of `project_split`: `--gold-test` (0.20), `--gold-dev` (0.10), `--silver-test` (0.15), `--silver-dev`
(0.10), `--tolerance` (0.01, one point) and `--seed`. The shares are respected: if the real share of a part is
further than the tolerance from the one asked for, or gold is missing from a part, the command stops and says why.
By default the earlier `test_frozen`, `test_extra` and dev documents stay where they were (about 7% of the gold
in the test), so a gold test smaller than about 10% cannot be reached. With `--free` nothing is pinned and every
document is drawn at random (still within its source group), for example a 15% gold test with another seed:

```
python -m umr_training.project_split --free --seed 1 --gold-test 0.15 --gold-dev 0.10 --out runs/splits_15.json
```

The command prints the real numbers and writes `<out>_report.json` with the table per source. A custom split
gives its own numbers: they cannot be compared with the shipped split. Only the shipped `splits.json` is the
reference for the shared table.

## Train

A run is a config file plus a data folder. Configs can be JSON or YAML (`configs/example.yml` is a commented
example); any option of `python -m sentence_parser.train --help` is a key, and the command line wins over the
file.

```
python -m sentence_parser.train --config configs/example.yml --data runs/data_short --out runs/my_run
```

The keys you will change most:

| key | meaning |
|---|---|
| `model` | Hugging Face id, or a folder on disk (add `offline: true`; see `configs/offline_local_model.json`) |
| `lr`, `lora-r` | learning rate (2e-4 for the 1.7B model) and LoRA rank (32) |
| `epochs`, `patience` | number of epochs; stop early after N epochs without improvement on the gold validation (0 = off). For example 10 and 2 |
| `max-len` | longest training example in tokens; longer ones are dropped and counted |
| `batch-size`, `accum` | the effective batch is their product (`accum` is divided by the number of GPUs) |
| `save-every` | checkpoint every N epochs; running the same command again resumes from `OUT/ckpt` |

### Another model

`configs/sentence_qwen3-4b.json` is a ready example (Qwen3-4B, smaller batch and more accumulation). For a model
of another family, first run it with `--smoke` (8 training examples, one epoch) and check these points:

- The prompt is plain text (`Sentence: ...` then `Graph:`), with no chat template, so base and instruct models
  both work. The end token is the tokenizer's `eos_token`; if the pad token is missing it falls back to it.
- The loss is computed over a reduced vocabulary of about 11,000 tokens (the data, the PropBank concepts and
  roles, ASCII characters and byte pieces, and the 50,000 lowest token ids that look like English words). The
  last part assumes low ids are frequent tokens, which holds for Qwen-style BPE vocabularies. The model needs
  `model.lm_head` and `config.vocab_size`.
- LoRA goes on the `q,k,v,o,gate,up,down` projections. If your model names them differently, set `lora-targets`.
- `attn-impl` can be `sdpa` (default), `eager` or `flash_attention_2`. Precision is automatic: bf16 on Ampere or
  newer, fp16 on T4/P100, fp32 on CPU. Gradient checkpointing is always on.

### Examples

A different model, more epochs and early stopping, as command-line options:

```
python -m sentence_parser.train --config configs/example.yml --data runs/data_short --out runs/qwen3-4b \
    --model Qwen/Qwen3-4B --epochs 12 --patience 3 --batch-size 2 --accum 4 --lr 1e-4
```

or as a copy of `configs/example.yml` with these lines changed (the command line still wins over the file):

```
model: Qwen/Qwen3-4B        # or a folder on disk, with `offline: true`
epochs: 12
patience: 3
batch-size: 2
accum: 4
lr: 0.0001
```

### Choosing the batch size

Memory per GPU is about `fixed + batch-size x per-sample`. Fixed is the weights in half precision (2 bytes per
parameter), the LoRA training state (about 16 bytes per trainable parameter, 0.3 to 1 GB) and about 1.5 GB for
CUDA itself. Per sample, with gradient checkpointing, it is about `tokens x (layers x hidden x 2 + (8 x hidden + 3
x ffn) x 2 + 11,000 x 12)` bytes. The training examples have a median of 262 tokens, 90% are under 453, 99% under
705 and the longest has 1,145 (Qwen3 tokenizer); batches are grouped by length, so we plan for about 700 tokens.
With a 20% margin:

| model | fixed | per sample (700 tokens) | batch 4 | batch 8 | batch 16 |
|---|---|---|---|---|---|
| Qwen3-0.6B | 3.0 GB | 0.16 GB | 4 GB | 5 GB | 7 GB |
| Qwen3-1.7B | 5.5 GB | 0.22 GB | 8 GB | 9 GB | 11 GB |
| Qwen3-4B | 10.5 GB | 0.29 GB | 14 GB | 15 GB | 18 GB |

These numbers come from the formula; we have not measured them on a GPU (we ran only on a Mac). The training
log prints `peak GPU GB per process`, which is the real figure: use it after the first few hundred samples. If a
run runs out of memory, halve `batch-size` and double `accum`: the effective batch (their product) stays the same,
so the recipe does not change, only the speed. With several GPUs, memory depends on `batch-size` alone. Lowering
`max-len` to 1024 caps the longest batches and drops only the few longer examples (they are counted in the log).

## Evaluate and report

```
python -m sentence_parser.report runs/my_run
```

The trainer keeps the epoch with the best Smatch on the gold validation, scores the gold test with it, and, on
FULL data, also decodes the silver validation and test. `report` writes `report.md` in the run folder with the
table below; send that file with your results, together with the config you used.

| split | Smatch F1 | sentences | invalid graphs |
|---|---|---|---|
| gold test (main number) | | 870 | |
| test_frozen | | 180 | |
| test_extra | | 131 | |
| silver test (FULL only) | | 2,413 | |

A run folder also holds `metrics.json` (with timings and hardware in `run_stats`), `predictions.jsonl`,
`train_log.jsonl` (loss, learning rate and gradient norm every `log-every` samples), `run_config.json` (the exact
options), `adapter/` and `best_adapter/`. Smatch is micro F1 over the sentences; a missing or unreadable graph
counts as the empty graph.

## Document-level model (optional)

It is a separate model, trained on the gold documents only, with the same documents in validation and test as the
sentence parser:

```
python -m doclevel.prepare_data --out runs/data_doc
python -m doclevel.train --config configs/doclevel_qwen3-1.7b.json --data runs/data_doc --out runs/doc_my_run
```

You get 6,293 / 436 / 870 samples, one per sentence. Its own `metrics.json` is not part of the table above.

## Alignment head (optional)

The pipeline gives every graph node a span of words with a small head that reads the parser's OWN hidden
states (`pipeline/align_head.py`, code in `alignment_probe/`). It is separate from the parser's training, and
**a head only fits the adapter it was trained on**: when you serve another adapter, retrain the head, or remove
`parser.align_head` from `serving/models.json` to use the rule-based aligner (`pipeline/aligner.py`). Today
`serving/models.json` serves the 2026-12-11 v2 adapter with `models/alignment_head/2026-12-11_v2`.

Labels: the gold alignments in `dataset/data/v3/reviewed/sentences.jsonl` (`tokens`, `alignment`). Use the SHORT
data (gold uids; the FULL train file has expansion uids that are not in that file).

```
# 1. hidden states of the frozen parser, teacher forced on the gold graphs (layers 16, 22 and the last)
python -m alignment_probe.extract --adapter ADAPTER_DIR --data runs/data_short \
    --v2 ../dataset/data/v3/reviewed/sentences.jsonl --out runs/head_feats --layers 16,22,-1
# 2. train the span head on layer 16 (index 0 of --layers); settings of the shipped head
python -m alignment_probe.train --features runs/head_feats --layer 0 --head span --ctx \
    --dropout 0.3 --hidden 256 --epochs 30 --seed 0 --out runs/head/result.json
```

`train` keeps the epoch with the best exact-span match on the dev split and writes `result.json` (dev and test
scores, per-epoch log) and `result.pt` (weights). Install it as a folder the pipeline can read:

```
mkdir -p ../models/alignment_head/NAME
cp runs/head/result.pt ../models/alignment_head/NAME/head.pt
# config.json: layer_hidden_state_index 16, dim = hidden size of the parser model (2048 for Qwen3-1.7B),
# hidden 256, max_len 12, ctx true, dropout 0.3, base, adapter (the one used in step 1), tokens, labels
# metrics.json: the "dev" and "test" entries of result.json
```

then set `parser.align_head.dir` in `serving/models.json` to that folder. Copy
`../models/alignment_head/2026-12-11_v2/config.json` and edit it. Report the head's `exact`, `exact_aligned` and
`none_recall` on dev and test (they are measured with the GOLD graph as input, one seed).

Notes: extraction needs the parser model in memory and is slow on a laptop (one forward pass per sentence);
the number of epochs and the learning rate of the shipped head were not recorded, so the command above uses the
script's defaults (30 epochs, 1e-3): expect a similar, not identical, head. The test split of this head is the
gold test of `splits.json`; the shipped 2026-12-11 head was trained and scored on the older split, so its
numbers do not transfer. Alignments of sentences whose graph changed after the alignment was made can be stale;
sentences where a node or word cannot be located are skipped and counted in `skipped` of the saved shards.


## Status

The data counts above were checked. The training wiring (silver decoding at the end of a run, `report` on a real
run, early stopping, SLURM, models other than Qwen3-1.7B, the document-level run on the new data and the
alignment-head commands) was tested on CPU or read from the code, but not run end to end.
