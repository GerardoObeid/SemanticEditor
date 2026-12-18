"""LoRA fine-tuning of Qwen to write the document-level links of one sentence (DL9 mode), from data
built by doclevel/prepare_data.py from the v2 data (200 documents, same split by document as the
sentence parser). The labels are the v2 document layer (written by models, checked by rules and by
model reviewers, not by people): the F1 measures agreement with it on held-out DOCUMENTS, not correctness.

From epoch --dev-from on, the dev set is decoded after every epoch and the adapter of the best dev F1
is kept in best_adapter/ and used for the final scores (the dev loss is not used: it rises while the
links still improve, as it did for the sentence parser).

    python -m doclevel.train --data <dir with train.jsonl, dev.jsonl, test.jsonl> --out <dir>
    torchrun --nproc_per_node=2 -m doclevel.train --data ... --out ...      (one process per GPU)

Run it from the folder that holds umr_training/ and doclevel/. Output: metrics.json, predictions.jsonl,
adapter/ (last epoch), best_adapter/, keep_tokens.json, ckpt/state.pt (the end-of-epoch checkpoint, for --resume)."""

import argparse
import gc
import json
import os
import random
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import torch
from transformers import get_cosine_schedule_with_warmup

from umr_training import checkpoint, devices, distributed, hf, jsonl, progress, runconfig, runstats, steplog, tokens

from . import data, decode, model as model_lib


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-1.7B")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument(
        "--dev-from",
        type=int,
        default=2,
        help="decode the dev set after every epoch from this one on (0 = never) to keep the best",
    )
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
    ap.add_argument("--smoke", action="store_true", help="8 train, 2 dev, 2 test, 2 epochs")
    ap.add_argument("--device", default="", help='"cpu" forces the CPU (default: GPU, mps, cpu)')
    runconfig.add_common(ap)
    return runconfig.parse(ap, argv)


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
    best_dev: tuple = None  # (epoch, scores, predictions) of the best epoch seen in this process
    mode: str = "lines"  # progress: "bar" or "lines" (the same on every process)
    steplog: object = None  # umr_training.steplog.StepLog
    global_step: int = 0
    last_norm: object = None
    last_epoch: dict = None  # samples and tokens of the last epoch, all processes
    stats: object = None  # umr_training.runstats.RunStats

    def autocast(self):
        return devices.autocast(self.d.device, self.amp)


def build_run(args, d, train, dev, test):
    """Load the tokenizer and the model and make the reduced output head."""
    amp = devices.amp_mode(d.device)
    tokenizer = hf.load_tokenizer(args.model)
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
    run = Run(args, d, amp, tokenizer, model, head, dev)
    run.mode = distributed.gather_objects(d, progress.resolve(args.progress))[0]
    run.steplog = steplog.StepLog(Path(args.out) / "train_log.jsonl", args.tensorboard, d.main)
    return run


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
    run.last_norm = torch.nn.utils.clip_grad_norm_(params, 1.0)
    scaler.step(optimizer)
    scaler.update()
    scheduler.step()
    optimizer.zero_grad(set_to_none=True)
    run.global_step += 1


def log_progress(run, epoch, done, total, loss_sum, started):
    """One line with a newline (a saved Kaggle run shows only complete lines)."""
    memory = distributed.peak_memory_per_process(run.d, devices.peak_memory_gb(run.d.device))
    line = progress.line("train", epoch, run.args.epochs, done, total, loss_sum, started, memory)
    distributed.say(run.d, line, flush=True)


def train_epoch(run, samples, epoch, optimizer, scheduler, scaler):
    """One pass over this process's share of the samples. Returns the mean loss. Progress: a tqdm bar or
    plain lines (--progress); every --log-every batches a row goes to train_log.jsonl."""
    args = run.args
    run.model.train()
    started = time.time()
    order = epoch_order(samples, args.seed, epoch)
    mine = distributed.shard(run.d, order)
    accum = accumulation(run)
    loss_sum, window, window_n, tokens_seen = 0.0, 0.0, 0, 0
    done = 0
    bar = progress.bar(run.mode, len(mine), f"epoch {epoch}/{args.epochs}", run.d.main)
    for start in range(0, len(mine), args.bs):
        chunk = mine[start : start + args.bs]
        batch = data.collate(chunk, run.tokenizer.pad_token_id, run.d.device)
        with run.autocast():
            loss = run.head.loss(*batch) / accum
        scaler.scale(loss).backward()
        loss_sum += loss.item() * accum
        window += loss.item() * accum
        window_n += 1
        done += 1
        tokens_seen += sum(len(ids) for ids, _ in chunk)
        last = start + args.bs >= len(mine)
        if done % accum == 0 or last:
            optimizer_step(run, optimizer, scheduler, scaler)
        if bar:
            bar.update(len(chunk))
            bar.set_postfix(loss=f"{loss_sum / done:.3f}")
        if done % args.log_every == 0 or last:
            if run.mode == "lines":
                log_progress(run, epoch, done, len(mine), loss_sum, started)
            if run.steplog.enabled:
                norm = float(run.last_norm) if run.last_norm is not None else None
                run.steplog.write(
                    epoch=epoch,
                    step=run.global_step,
                    batches=done,
                    loss=round(window / max(window_n, 1), 5),
                    lr=scheduler.get_last_lr()[0],
                    grad_norm=None if norm is None else round(norm, 4),
                )
            window, window_n = 0.0, 0
    if bar:
        bar.close()
    sums = distributed.gather_objects(run.d, (len(mine), tokens_seen))
    run.last_epoch = {"samples": sum(n for n, _ in sums), "tokens": sum(t for _, t in sums)}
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
        earlier = path.parent.parent / "best_adapter"
        out_best = Path(args.out) / "best_adapter"
        if run.d.main and earlier.exists() and not out_best.exists():
            shutil.copytree(earlier, out_best)
        distributed.barrier(run.d)
    run.global_step = scheduler.last_epoch  # optimizer steps already taken (0 on a new run)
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
        trained = time.time()
        row = {"epoch": epoch, "train_loss": round(loss, 4), "train_minutes": round((trained - epoch_start) / 60, 2)}
        row |= runstats.epoch_speed(run.last_epoch["samples"], run.last_epoch["tokens"], trained - epoch_start)
        log.append(row)
        monitor_dev(run, epoch, log)  # before the checkpoint, so the log in it holds dev_f1
        log[-1]["dev_minutes"] = round((time.time() - trained) / 60, 2)
        minutes.append((time.time() - epoch_start) / 60)
        log[-1]["minutes"] = round(minutes[-1], 1)
        save_checkpoint(run, epoch, log, optimizer, scheduler, scaler)
        devices.free_memory(run.d.device)
        distributed.say(run.d, "[epoch]", log[-1], flush=True)
        if epoch in (1, args.epochs):
            decode.show_examples(run, f"epoch {epoch}")
        if runstats.should_stop(log, "dev_f1", args.patience):
            message = f"[early stop] dev F1 has not improved for {args.patience} epochs "
            distributed.say(run.d, message + f"(best epoch {best_epoch(log)}): stopping after epoch {epoch}", flush=True)
            break
    return log


def best_epoch(log):
    """The epoch with the highest dev F1 (the first one on a tie), or 0 without any score."""
    scored = [row for row in log if "dev_f1" in row]
    return max(scored, key=lambda row: (row["dev_f1"], -row["epoch"]))["epoch"] if scored else 0


def monitor_dev(run, epoch, log):
    """Decode the dev set (all processes), add dev_f1 to the log row and keep the best adapter."""
    args = run.args
    if not args.dev_from or epoch < args.dev_from:
        return
    run.model.eval()
    scores, predictions = decode.evaluate(run, run.dev, f"dev epoch {epoch}")
    log[-1]["dev_f1"] = scores["ALL"]["f1"]
    log[-1]["dev_by_type"] = {k: v["f1"] for k, v in scores.items() if k != "ALL"}
    devices.free_memory(run.d.device)
    if best_epoch(log) == epoch:
        run.best_dev = (epoch, scores, predictions)
        if run.d.main:
            run.model.save_pretrained(Path(args.out) / "best_adapter")
        distributed.say(run.d, f"[best] epoch {epoch} dev F1 {scores['ALL']['f1']}", flush=True)
    distributed.barrier(run.d)


def restore_best(run, log):
    """Load best_adapter/ back into the model (every process reads it); True when it was loaded."""
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file

    distributed.barrier(run.d)
    folder = Path(run.args.out) / "best_adapter"
    if not best_epoch(log) or not folder.exists():
        return False
    set_peft_model_state_dict(run.model, load_file(str(folder / "adapter_model.safetensors")))
    distributed.say(
        run.d, f"[best] using the weights of epoch {best_epoch(log)} for the final scores", flush=True
    )
    return True


def save_checkpoint(run, epoch, log, optimizer, scheduler, scaler):
    """Main process only, into <out>/ckpt/state.pt."""
    if run.d.main and runconfig.should_save(epoch, run.args.epochs, run.args.save_every):
        path = Path(run.args.out) / "ckpt" / "state.pt"
        checkpoint.save(path, epoch, log, run.model, optimizer, scheduler, scaler)


def evaluate_all(run, dev, test, log):
    """Scores per split and all predictions, with the weights of the best epoch (when dev was
    monitored). The dev scores of the best epoch are reused when this process holds them."""
    restored = restore_best(run, log)
    run.model.eval()
    scores = {}
    predictions = []
    for name, rows in (("dev", dev), ("test", test)):
        if not rows:
            continue
        if name == "dev" and run.best_dev and run.best_dev[0] == best_epoch(log):
            _, scores[name], part = run.best_dev
            part = [{**p, "set": "dev"} for p in part]
        else:
            scores[name], part = decode.evaluate(run, rows, name)
        predictions += part
    subsets = sorted({r["subset"] for r in test if r.get("subset")})
    for subset in subsets:
        mine = [p for p in predictions if p["set"] == "test" and p.get("subset") == subset]
        scores[subset] = data.link_scores(mine)
    scores["best_epoch"] = best_epoch(log) if restored else None
    return scores, predictions


def write_results(run, log, scores, predictions):
    """metrics.json and predictions.jsonl (main process)."""
    if not run.d.main:
        return
    out = Path(run.args.out)
    metrics = {"config": vars(run.args), "epochs": log, **scores}
    if run.stats:
        metrics["run_stats"] = run.stats.summary(log)
        print(run.stats.line(log), flush=True)
    with open(out / "metrics.json", "w") as f:
        json.dump(metrics, f, indent=1)
    jsonl.write(out / "predictions.jsonl", predictions)
    print(json.dumps(scores, indent=1))


def main(argv=None):
    args = parse_args(argv)
    runconfig.configure_model(args)
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    Path(args.out).mkdir(parents=True, exist_ok=True)
    d = distributed.setup(timeout_hours=3.0, device=args.device)
    if d.main:
        runconfig.save_resolved(args, args.out)
    train, dev, test = data.load_splits(args.data, args.smoke)
    if args.smoke:
        args.epochs, args.dev_from = 2, 1  # two epochs, so the dev monitor and the best epoch run
    stats = runstats.RunStats(d.world)
    run = build_run(args, d, train, dev, test)
    run.stats = stats
    samples = [data.encode(run.tokenizer, r, args.max_len) for r in train]
    longest = max(len(ids) for ids, _ in samples)
    distributed.say(
        d, f"[data] longest sample {longest} tokens (max_len {args.max_len})", flush=True
    )
    optimizer, scheduler, scaler = make_optimizer(run, len(samples))
    log = fit(run, samples, optimizer, scheduler, scaler)
    run.steplog.close()
    optimizer.zero_grad(set_to_none=True)
    del optimizer, scheduler, scaler  # free the optimizer state before the long decoding
    gc.collect()
    devices.free_memory(d.device)
    if d.main:
        run.model.save_pretrained(Path(args.out) / "adapter")  # saved before the long decoding
    run.model.eval()
    scores, predictions = evaluate_all(run, dev, test, log)
    write_results(run, log, scores, predictions)
    distributed.teardown(d)


if __name__ == "__main__":
    main()
