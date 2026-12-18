# Running experiments with other models

For people who already have this repo. You build the data yourself from it, train, and report one
table that is the same for every model. Read `TRAINING_GUIDE.md` for install, SLURM and the meaning of
each option; this page is the short path. Run everything from `training/`. Use seed 0 (one seed only).

## 1. Build the data

The split is committed: `dataset/data/v3/splits.json` (by document, shares in sentences, stratified by source,
seed 0). If you need to regenerate it: `python -m umr_training.project_split` (same file back).

**SHORT: v3 gold only**

```
python -m sentence_parser.prepare_data --source v3 --out runs/data_short
```

Expected: `train 2833 sentences / 120 docs, dev 435 / 22, test 1094 / 58`. `ours_test.jsonl` holds the
gold test with a `subset` field: `test_frozen` 180, `test_extra` 131, `test` 783.

**FULL: v3 gold + expansion (silver)**

```
python -m sentence_parser.prepare_data --source v3+expansion --out runs/data_full
```

Expected: `train 17127 sentences / 766 docs` (gold 2,833 + silver 14,294), `dev 435 / 22`, `test 1094 / 58`
(gold, as above) and two more files: `silver_dev.jsonl` 595 and `silver_test.jsonl` 983 sentences. The silver
graphs were written by our own parser and have, according to the dataset team's review, about 17% of major errors: the silver files are only
a secondary check, never the main number. Rows of the expansion marked `excluded` are skipped. The build
stops if any dev or test document is also in train.

The gate runs on the reviewed graphs; `--skip-gate` turns it off.

## 2. Try another model

Copy a config and change keys (any `--option` of `python -m sentence_parser.train --help` can be a key; the
command line wins over the file; an unknown key is an error):

| key | what | note |
|---|---|---|
| `model` | Hugging Face id or a folder on disk | |
| `lora-r` | LoRA rank (alpha is 2 x r) | 32 in our runs |
| `lr` | learning rate | 2e-4 for 1.7B; for bigger models try lower (1e-4 in the 4B example is a guess, not tuned) |
| `epochs` | epochs | 5 on SHORT; 8 was used on the 19k-sentence data |
| `max-len` | longest example (prompt + graph) in tokens; longer training examples are dropped and counted | 2048 |
| `batch-size`, `accum` | per-process batch and gradient accumulation; effective batch = batch x accum (accum is divided by the number of GPUs) | |
| `patience` | early stopping on the gold-validation score: stop after N epochs without improvement (0 = off); the best epoch is still restored and scored | e.g. `epochs 10`, `patience 2` |
| `progress`, `tensorboard` | `auto` (bar on a terminal, lines in a log file), `bar`, `lines`; TensorBoard folder (optional) | |
| `save-every` | checkpoint every N epochs (resumes automatically from `OUT/ckpt`) | 1 |

**A model already on disk (no download):** `configs/offline_local_model.json` has `model` (a folder),
`offline: true`, `tokenizer` (a different folder or empty) and `attn-impl`. Pass it as the config, or put
the same keys in your own file. Offline is also on when the environment variable `HF_HUB_OFFLINE=1` is set.

**Worked example, Qwen3-4B** (`configs/sentence_qwen3-4b.json` is ready; same family, so nothing else changes):

```
python -m sentence_parser.train --config configs/sentence_qwen3-4b.json --data runs/data_short --out runs/short_qwen3-4b
```

**What depends on the model family.** Only Qwen3 (1.7B) has been trained by us; for any other family check
these points first, and run `--smoke` (8 train, 2 dev, 2 test examples, 1 epoch):

- *Tokenizer*: the prompt is plain text (`Sentence: ...\nGraph:\n`) and there is NO chat template; an instruct
  or a base model both work. The end token is the tokenizer's `eos_token`; the pad token falls back to the end
  token when missing. A model whose `eos_token` is a chat marker will stop on it. Use `tokenizer` in the config if the
  tokenizer is in another folder.
- *Reduced output vocabulary*: the loss is computed over about 11,000 tokens (the tokens of the data, the
  PropBank concepts and roles, single ASCII characters, byte pieces and the 50,000 lowest token ids that look
  like English words). The "lowest ids = most frequent" rule is true for Qwen and similar BPE vocabularies;
  it is only a heuristic for others. The model must expose `model.lm_head` and `config.vocab_size`.
- *LoRA targets*: `q,k,v,o,gate,up,down` projections (and the Qwen3.5 linear-attention names). Models that
  name them differently (fused QKV, for example) need `lora-targets` in the config.
- *Attention*: `attn-impl` = `sdpa` (default), `eager` or `flash_attention_2` if installed.
- *Precision*: bf16 on Ampere or newer, fp16 + GradScaler on T4/P100, fp32 on CPU/MPS (automatic).
- *Memory*: gradient checkpointing is on. Lower `batch-size` and raise `accum` to keep the same effective
  batch; lower `max-len` only if you accept that more long training examples are dropped.
- `trust-remote-code` is off by default; turn it on only for models that need it.

## 3. Train, evaluate and report (the same for every model)

```
python -m sentence_parser.train --config CONFIG.json --data runs/data_full --out runs/NAME
python -m sentence_parser.report runs/NAME
```

The trainer keeps the epoch with the best Smatch on the **gold validation** (`dev.jsonl`), scores the gold
test once with that checkpoint, and (FULL data only) also decodes `silver_dev` and `silver_test`. It writes in
`OUT`: `metrics.json`, `predictions.jsonl` (gold test), `silver_dev_predictions.jsonl`,
`silver_test_predictions.jsonl`, `metrics_silver.json`, `run_config.json` (the exact options), `adapter/` and
`best_adapter/`, `train_log.jsonl` (loss, learning rate and grad norm every `log-every` samples) and, in `metrics.json`, `run_stats` (start/end time, wall minutes, GPU, minutes per epoch, samples/s, tokens/s). `report` then writes `OUT/report.md` and `OUT/report.json`: the table you send back.

| split | Smatch F1 | sentences | invalid graphs |
|---|---|---|---|
| gold test (MAIN number) | | 1,094 | |
| test_frozen | | 180 | |
| test_extra | | 131 | |
| silver test (apart) | | 983 | |

Always report: the model and its config file, the data setup (SHORT or FULL), seed 0, the best epoch and its
gold-validation Smatch. The silver validation is only printed in `metrics_silver.json`; it is never used to
choose a checkpoint. Smatch is micro F1 over sentences and a missing or unreadable graph counts as the empty
graph; the numbers are one seed, so on `test_frozen` and `test_extra` (a few hundred sentences) differences of
1-2 points are noise. Do not average the gold and silver rows.

On SHORT data there is no silver file: the silver row is absent and the other rows are the same.

## 4. Document-level model

It is optional. Our sentence parser and document-level model are separate models; the document-level one
is trained only on the gold documents (the silver expansion has document-level labels that are not
supported here). Its split is the `gold` part of the same `splits.json`, so the same documents are in test
and validation as for the sentence parser:

```
python -m doclevel.prepare_data --out runs/data_doc          # same for SHORT and FULL
python -m doclevel.train --config configs/doclevel_qwen3-1.7b.json --data runs/data_doc --out runs/doc_NAME
```

Expected: `train 2833 samples (120 docs), dev 435 (22), test 1094 (58)`, one sample per sentence; the test
`subset` counts are 180 / 131 / 783. `stats.json` in the output lists any document that failed the
document validator (none for v3). The document-level trainer reports its own metrics (`metrics.json`); it is
not part of the table above, and `sentence_parser.report` does not read it. Check `doclevel/README.md` for what is scored.

## 5. What NOT to compare

- The older 0.802 (2026-12-11 adapter) and the 0.839 of the 2026-12-16 run (919 documents) were measured
  on other splits. In the 919 run, 12 of the 18 `test_frozen`/`test_extra` documents were in its training
  data, so its number is inflated; the old v2 split had a test of 311 sentences. Only `test_frozen` and
  `test_extra` are the same documents as before, and the old models trained on documents that are now in the
  new gold test, so even these are comparable only with care.
- Never compare a gold number with a silver one.
- Never compare runs with different data setups (SHORT vs FULL) as if only the model changed: change one
  thing at a time.

## 6. Alignment head (optional; the sentence parser is the main thing)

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

## What was and was not verified

Verified (2026-12-18): the data counts above; `report` on synthetic predictions; the trainers parse both
example configs; the splits and the no-leak guard are tested (`python -m pytest tests`). NOT verified: no
training was run with this wiring, so the silver decoding at the end of a run and `sentence_parser.report` on a real
run are untested end to end; Qwen3-4B and any other model family are untested; the document-level run on the
new data is untested; the head-training commands of section 6 were read from the code, not run.
