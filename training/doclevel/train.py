"""LoRA fine-tuning of Qwen to write the document-level links of one sentence (DL9 mode), from data
built by dataset/code/doclevel/build_doc_training.py. The labels are Gemini SILVER annotations: the F1
printed at the end measures agreement with Gemini on held-out DOCUMENTS, not correctness.

    python -m doclevel.train --data <dir with train.jsonl, dev.jsonl, test.jsonl> --out <dir>
    torchrun --nproc_per_node=2 -m doclevel.train --data ... --out ...      (one process per GPU)

Run it from the folder that holds umr_training/ and doclevel/. Output: metrics.json, predictions.jsonl,
adapter/, keep_tokens.json, ckpt/state.pt (the end-of-epoch checkpoint, for --resume)."""

import argparse
import gc
import json
import os
import random
import time
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
from transformers import AutoTokenizer, get_cosine_schedule_with_warmup

from umr_training import checkpoint, devices, distributed, jsonl, progress, tokens

from . import data, decode, model as model_lib


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-1.7B")
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--bs", "--batch-size", dest="bs", type=int, default=1)
    ap.add_argument("--accum", type=int, default=8)
    ap.add_argument("--max-len", type=int, default=4096)
    ap.add_argument("--r", "--lora-r", dest="r", type=int, default=32)
    ap.add_argument("--max-new", type=int, default=400)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--max-hours",
        type=float,
        default=0,
        help="stop starting new epochs when the next one would not fit in this many hours of "
        "training (0 = no limit); the run then goes on to the evaluation",
    )
    ap.add_argument(
        "--resume",
        default="",
        help="folder with a ckpt/ made by an earlier run (default: <out>/ckpt if it exists)",
    )
    ap.add_argument(
        "--log-every",
        type=int,
        default=25,
        help="print one progress line every this many samples per process",
    )
    ap.add_argument("--smoke", action="store_true", help="8 train, 2 dev, 2 test, 1 epoch")
    return ap.parse_args(argv)


@dataclass
class Run:
    """Everything the training and evaluation functions share."""

    args: argparse.Namespace
    d: distributed.Dist
    amp: str
    tokenizer: object
    model: object
    head: model_lib.ReducedHead
    dev: list

    def autocast(self):
        return devices.autocast(self.d.device, self.amp)


def build_run(args, d, train, dev, test):
    """Load the tokenizer and the model and make the reduced output head."""
    amp = devices.amp_mode(d.device)
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    tokenizer.padding_side = "right"
    model = model_lib.load_model(args.model, args.r, d.device, amp)
    model_lib.sync_adapters(d, model)
    n_params = sum(p.numel() for p in model_lib.trainable(model)) / 1e6
    distributed.say(
        d,
        f"[model] {args.model} device {d.device} processes {d.world} trainable {n_params:.1f}M "
        f"| train {len(train)} dev {len(dev)} samples",
        flush=True,
    )
    keep = tokens.keep_set(
        tokenizer,
        [r["prompt"] for r in train + dev + test],
        [r["completion"] for r in train],
    )
    head = model_lib.ReducedHead(model, keep)
    report_vocabulary(d, tokenizer, head, dev, keep, args.out)
    return Run(args, d, amp, tokenizer, model, head, dev)


def report_vocabulary(d, tokenizer, head, dev, keep, out):
    """Print the size of the reduced vocabulary and save it for the prediction script."""
    outside = 0
    for row in dev:
        ids = tokenizer(row["completion"], add_special_tokens=False)["input_ids"]
        outside += sum(1 for t in ids if t not in keep)
    distributed.say(
        d,
        f"[vocab] output layer over {len(head.keep)} of {len(tokenizer)} tokens | dev answer tokens "
        f"outside the list: {outside} (diagnostic: the dev answers were not used to build it)",
        flush=True,
    )
    if d.main:
        with open(Path(out) / "keep_tokens.json", "w") as f:
            json.dump(head.keep, f)


def make_optimizer(run, n_samples):
    """AdamW over the adapters, cosine schedule with 5% warm-up, and a gradient scaler for fp16."""
    args = run.args
    params = model_lib.trainable(run.model)
    optimizer = torch.optim.AdamW(params, lr=args.lr, weight_decay=0.0)
    per_step = args.bs * accumulation(run)
    steps = max(1, ((n_samples // run.d.world) // per_step + 1) * args.epochs)
    scheduler = get_cosine_schedule_with_warmup(optimizer, int(0.05 * steps), steps)
    scaler = devices.grad_scaler(run.d.device, run.amp)
    return optimizer, scheduler, scaler


def accumulation(run):
    """Batches per optimizer step on one process: bs x accum stays the same as with one GPU."""
    return max(1, run.args.accum // run.d.world)


def epoch_order(samples, seed, epoch):
    """The order of epoch N does not depend on the earlier ones (so a resumed run repeats it)."""
    order = list(samples)
    random.Random(seed * 1000 + epoch).shuffle(order)
    return order


def optimizer_step(run, optimizer, scheduler, scaler):
    """Average the gradients over the processes (before unscaling, so an fp16 overflow on one GPU
    is seen by all), clip, step."""
    params = model_lib.trainable(run.model)
    distributed.average_gradients(run.d, params)
    scaler.unscale_(optimizer)
    torch.nn.utils.clip_grad_norm_(params, 1.0)
    scaler.step(optimizer)
    scaler.update()
    scheduler.step()
    optimizer.zero_grad(set_to_none=True)


def log_progress(run, epoch, done, total, loss_sum, started):
    """One line with a newline (a saved Kaggle run shows only complete lines)."""
    memory = distributed.peak_memory_per_process(run.d, devices.peak_memory_gb(run.d.device))
    line = progress.line("train", epoch, run.args.epochs, done, total, loss_sum, started, memory)
    distributed.say(run.d, line, flush=True)


def train_epoch(run, samples, epoch, optimizer, scheduler, scaler):
    """One pass over this process's share of the samples. Returns the mean loss."""
    args = run.args
    run.model.train()
    started = time.time()
    order = epoch_order(samples, args.seed, epoch)
    mine = distributed.shard(run.d, order)
    accum = accumulation(run)
    loss_sum = 0.0
    done = 0
    for start in range(0, len(mine), args.bs):
        batch = data.collate(
            mine[start : start + args.bs], run.tokenizer.pad_token_id, run.d.device
        )
        with run.autocast():
            loss = run.head.loss(*batch) / accum
        scaler.scale(loss).backward()
        loss_sum += loss.item() * accum
        done += 1
        last = start + args.bs >= len(mine)
        if done % args.log_every == 0 or last:
            log_progress(run, epoch, done, len(mine), loss_sum, started)
        if done % accum == 0 or last:
            optimizer_step(run, optimizer, scheduler, scaler)
    return loss_sum / max(done, 1)


def out_of_time(args, started, epoch_minutes):
    """True when another epoch (as long as the longest so far) would pass --max-hours."""
    if not args.max_hours or not epoch_minutes:
        return False
    return (time.time() - started) / 3600 + max(epoch_minutes) / 60 > args.max_hours


def resume_path(args):
    """--resume may point to a read-only earlier output (a Kaggle input)."""
    base = Path(args.resume) if args.resume else Path(args.out)
    return base / "ckpt" / "state.pt"


def fit(run, samples, optimizer, scheduler, scaler):
    """The epoch loop with a checkpoint after every epoch. Returns the log of epochs."""
    args = run.args
    path = resume_path(args)
    start_epoch, log = checkpoint.resume(
        path, run.model, optimizer, scheduler, scaler, run.d.device
    )
    if start_epoch > 1:
        message = f"[resume] checkpoint of epoch {start_epoch - 1} loaded from {path}; "
        distributed.say(run.d, message + f"going on at epoch {start_epoch}", flush=True)
    started = time.time()
    minutes = []
    for epoch in range(start_epoch, args.epochs + 1):
        if out_of_time(args, started, minutes):
            message = f"[time] {args.max_hours} h of training reached: stopping before epoch "
            message += (
                f"{epoch} of {args.epochs}; the checkpoint of epoch {epoch - 1} is used below"
            )
            distributed.say(run.d, message, flush=True)
            break
        epoch_start = time.time()
        loss = train_epoch(run, samples, epoch, optimizer, scheduler, scaler)
        minutes.append((time.time() - epoch_start) / 60)
        log.append({"epoch": epoch, "train_loss": round(loss, 4), "minutes": round(minutes[-1], 1)})
        distributed.say(run.d, "[epoch]", log[-1], flush=True)
        save_checkpoint(run, epoch, log, optimizer, scheduler, scaler)
        devices.free_memory(run.d.device)
        if epoch in (1, args.epochs):
            decode.show_examples(run, f"epoch {epoch}")
    return log


def save_checkpoint(run, epoch, log, optimizer, scheduler, scaler):
    """Main process only, into <out>/ckpt/state.pt."""
    if run.d.main:
        path = Path(run.args.out) / "ckpt" / "state.pt"
        checkpoint.save(path, epoch, log, run.model, optimizer, scheduler, scaler)


def evaluate_all(run, dev, test):
    """Scores per split and all predictions."""
    scores = {}
    predictions = []
    for name, rows in (("dev", dev), ("test", test)):
        if rows:
            scores[name], part = decode.evaluate(run, rows, name)
            predictions += part
    return scores, predictions


def write_results(run, log, scores, predictions):
    """metrics.json and predictions.jsonl (main process)."""
    if not run.d.main:
        return
    out = Path(run.args.out)
    metrics = {"config": vars(run.args), "epochs": log, **scores}
    with open(out / "metrics.json", "w") as f:
        json.dump(metrics, f, indent=1)
    jsonl.write(out / "predictions.jsonl", predictions)
    print(json.dumps(scores, indent=1))


def main(argv=None):
    args = parse_args(argv)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    d = distributed.setup(timeout_hours=3.0)
    train, dev, test = data.load_splits(args.data, args.smoke)
    if args.smoke:
        args.epochs = 1
    run = build_run(args, d, train, dev, test)
    samples = [data.encode(run.tokenizer, r, args.max_len) for r in train]
    longest = max(len(ids) for ids, _ in samples)
    distributed.say(
        d, f"[data] longest sample {longest} tokens (max_len {args.max_len})", flush=True
    )
    optimizer, scheduler, scaler = make_optimizer(run, len(samples))
    log = fit(run, samples, optimizer, scheduler, scaler)
    optimizer.zero_grad(set_to_none=True)
    del optimizer, scheduler, scaler  # free the optimizer state before the long decoding
    gc.collect()
    devices.free_memory(d.device)
    if d.main:
        run.model.save_pretrained(Path(args.out) / "adapter")  # saved before the long decoding
    run.model.eval()
    scores, predictions = evaluate_all(run, dev, test)
    write_results(run, log, scores, predictions)
    distributed.teardown(d)


if __name__ == "__main__":
    main()
