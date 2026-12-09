# sentence_parser

Our sentence-level UMR parser: Qwen3-1.7B + LoRA (r32) writes the PENMAN graph of one sentence.
We use modal data (`:modal-strength`), a reduced output vocabulary and PropBank-constrained decoding
with balanced brackets, and build on the shared library `umr_training/`. We run everything from the
`training/` folder.

| module | what it does |
|---|---|
| `config.py` | `Config`: the options of a run (the defaults are the chosen run of 2026-12-05) |
| `data.py` | read the splits, build prompts and answers, length filter, batches, padding |
| `model.py` | load Qwen + LoRA, the reduced output head (`ReducedHead`), load a saved adapter |
| `decoding.py` | `generate(...)`: allowed tokens + balanced brackets + choice of the best beam |
| `scores.py` | the extra scores of a split (rare roles, without modal values, modal values apart) |
| `train.py` | training loop, dev check every epoch, checkpoint, final dev and test scores |
| `predict.py` | parse sentences or a text file with a saved adapter (optional alignments) |
| `evaluate.py` | score a predictions file against the frozen test graphs |
| `prepare_data.py` | build `trainsets/sentence/` from `dataset/data/v1` (deterministic) |

## Commands

```
# data (only needed when dataset/data/v1 changed)
python -m sentence_parser.prepare_data [--zip umr_qwen_100.zip]

# training, one GPU or CPU / Mac
python -m sentence_parser.train --data ../trainsets/sentence --out runs/one
# two GPUs: one process per GPU, the whole model in each
torchrun --nproc_per_node=2 -m sentence_parser.train --data ../trainsets/sentence --out runs/one
# options: --model --epochs --lr --lora-r --max-len --batch-size --accum --seed --max-hours
#          --resume DIR (an earlier --out with ckpt/state.pt) --log-every N --smoke --device cpu

# parse new sentences (.jsonl with uid, doc_id, text, or a .txt document)
python -m sentence_parser.predict --adapter ../models/sentence_parser/adapter \
    --input sentences.jsonl --out runs/parsed [--limit N] [--align]

# score a predictions file (uid, constrained) against the frozen test graphs
python -m sentence_parser.evaluate runs/one/predictions.jsonl
```

Output of `train.py` in `--out`: `metrics.json` (config, per-epoch log, `metrics` = test scores,
`dev_metrics`), `predictions.jsonl` (test: uid, text, gold, raw, constrained, generated),
`dev_evolution.jsonl`, `adapter/`, `keep_tokens.json`, `ckpt/state.pt`.

Notes:
- The effective batch is `batch-size x accum` whatever the number of processes (`accum` is divided
  by it).
- Precision comes from `umr_training.devices`: fp16 + GradScaler on a T4, bf16 on Ampere, fp32 on
  CPU and Mac.
- The order of the batches of an epoch depends only on (seed, epoch), so a resumed run repeats it.
  The old trainer drew all epochs from one generator, so a new run does not reproduce the old
  shuffles exactly.
- Tests: `python -m pytest tests/test_sentence_parser.py` (the last one is slow).

## Removed from `training/qwen/train_qwen_lora.py` (it stays there, archived)

We removed retrieval of similar sentences, the role glossary, document mode, previous-sentence context,
alignments in the output, random batches, the comparison on the old 28 sentences, model-size and
experiment sweeps, the `mp.spawn` launcher and `DistributedDataParallel` (replaced by torchrun and
`umr_training.distributed`), notebook-only code, and plain (non-reduced) vocabulary training.
