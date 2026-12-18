# doclevel: document-level links

We fine-tune Qwen3 with LoRA to write the document-level links (coreference, same event, temporal,
modal, relation) of one sentence, from `trainsets/doclevel`. The labels are Gemini SILVER
annotations, so the F1 measures agreement with Gemini on held-out documents, not correctness.

| file | what |
|---|---|
| `data.py` | read the splits, encode (loss on the completion only), batch, score links |
| `model.py` | Qwen + LoRA, and the loss over the reduced output vocabulary (about 11k of 151k tokens) |
| `decode.py` | greedy decoding over the kept tokens, evaluation split over processes, examples |
| `train.py` | the command line and the epoch loop |

We run it from `training/` (the folder that holds `umr_training/` and `doclevel/`):

    python -m doclevel.train --data ../trainsets/doclevel --out runs/doclevel          # one process
    torchrun --nproc_per_node=2 -m doclevel.train --data ... --out ... --max-hours 8   # two GPUs
    python -m doclevel.train --data ... --out ... --smoke --model Qwen/Qwen3-0.6B      # quick check

Flags: `--model --epochs --lr --bs (--batch-size) --accum --max-len --r (--lora-r) --max-new --seed
--max-hours --resume --log-every --smoke`. `--bs x --accum` is the batch per optimizer step; with
two processes each does half of the batches.

Output folder: `metrics.json` (config, epochs, dev, test), `predictions.jsonl` (with the `set`
field), `adapter/`, `keep_tokens.json`, `ckpt/state.pt`. To continue a run that stopped, we use `--resume
<earlier output folder>` (or run the same command again: `<out>/ckpt` is used when it exists).
We cannot resume checkpoints written by the old `train_doclevel.py`, because they use other key names.
We score the predictions with `venv/bin/python -m evaluation.scoring.eval_baselines --data trainsets/doclevel --pred
<out>/predictions.jsonl --set test`.
