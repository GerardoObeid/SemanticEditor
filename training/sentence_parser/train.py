"""Train the sentence parser (Qwen3 + LoRA), watch the dev split every epoch and score the dev and
test splits at the end.

    python -m sentence_parser.train --data ../trainsets/sentence --out runs/one
    torchrun --nproc_per_node=2 -m sentence_parser.train --data DIR --out DIR   (two GPUs)

One process per GPU, each holds the whole model and takes its share of every batch; the adapter
gradients are averaged at every optimizer step. The effective batch is batch-size x accum
whatever the number of processes (accum is divided by it). A checkpoint is written after every
epoch; --resume continues from the checkpoint of an earlier output folder.

The dev split is decoded after every epoch (dev Smatch). The weights of the best epoch are kept in
best_adapter/ and are the ones scored on test and saved as adapter/ (the first epoch wins a tie).

Output folder: metrics.json, predictions.jsonl (test), dev_evolution.jsonl, adapter/ (best epoch),
best_adapter/, keep_tokens.json, ckpt/state.pt."""

import argparse
import dataclasses
import json
import logging
import random
import shutil
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import get_cosine_schedule_with_warmup

from umr_training import checkpoint, devices, distributed, jsonl, progress, runconfig, runstats, steplog
from umr_training.graphs import Inventory

from . import data, model as model_lib, scores
from .config import Config
from .decoding import generate_all

SMOKE_SIZES = {"train": 8, "dev": 2, "test": 2}
SMOKE_MAX_NEW_TOKENS = 300


def parse_args(argv=None):
    """The command line -> Config."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True, help="folder with train/dev/ours_test/inventory jsonl")
    ap.add_argument("--out", required=True, help="output folder")
    defaults = Config()
    ap.add_argument("--model", default=defaults.model)
    ap.add_argument("--epochs", type=int, default=defaults.epochs)
    ap.add_argument("--lr", type=float, default=defaults.lr)
    ap.add_argument("--lora-r", type=int, default=defaults.lora_r)
    ap.add_argument("--max-len", type=int, default=defaults.max_len)
    ap.add_argument("--batch-size", type=int, default=defaults.batch_size)
    ap.add_argument("--accum", type=int, default=defaults.accum)
    ap.add_argument("--seed", type=int, default=defaults.seed)
    ap.add_argument(
        "--max-hours",
        type=float,
        default=0.0,
        help="do not start an epoch that would end after this many hours of training (0 = no limit)",
    )
    ap.add_argument("--resume", default="", help="earlier output folder that holds ckpt/state.pt")
    ap.add_argument("--log-every", type=int, default=defaults.log_every)
    ap.add_argument("--smoke", action="store_true", help="8 train, 2 dev, 2 test samples, 1 epoch")
    ap.add_argument("--device", default="", help='"cpu" forces the CPU (default: GPU, mps, cpu)')
    runconfig.add_common(ap)
    args = vars(runconfig.parse(ap, argv))
    args.pop("config")
    args["data_dir"] = args.pop("data")
    args["out_dir"] = args.pop("out")
    return Config(**args)


def load_splits(cfg):
    """(train rows, dev rows, test rows); --smoke keeps a handful of each."""
    size = SMOKE_SIZES if cfg.smoke else {"train": 0, "dev": 0, "test": 0}
    train = data.read_split(cfg.data_dir, "train", size["train"])
    dev = data.read_split(cfg.data_dir, "dev", size["dev"])
    test = data.read_test(cfg.data_dir, size["test"])
    return train, dev, test


SILVER = ("silver_dev", "silver_test")  # written by prepare_data --source v3+expansion; scored at the end only


def build_splits(cfg, tok):
    """Examples and stats of the splits: {"train": (examples, stats), ...}. silver_dev and silver_test
    are added when their files are in the data folder."""
    train, dev, test = load_splits(cfg)
    splits = {
        "train": data.build(train, tok, cfg.max_len, True),
        "dev": data.build(dev, tok, cfg.max_len, False),
        "test": data.build(test, tok, cfg.max_len, False),
    }
    for name in SILVER:
        if (Path(cfg.data_dir) / f"{name}.jsonl").exists():
            rows = data.read_split(cfg.data_dir, name, 2 if cfg.smoke else 0)
            splits[name] = data.build(rows, tok, cfg.max_len, False)
    return splits


def output_vocabulary(tok, inv, splits):
    """Sorted token ids of the reduced output vocabulary: the prompts of every split, the answers of
    the training and dev splits, the PropBank concepts and roles."""
    examples = {name: ex for name, (ex, _) in splits.items()}
    every = examples["train"] + examples["dev"] + examples["test"]
    every += [e for name in SILVER for e in examples.get(name, [])]
    answered = examples["train"] + examples["dev"]
    prompts = [e["prompt"] for e in every]
    completions = [e["completion"] for e in answered]
    return model_lib.keep_tokens(tok, inv, prompts, completions)


class Trainer:
    """The model, the optimizer and everything an epoch and an evaluation need."""

    def __init__(self, cfg, d, tok, inv, splits, keep):
        self.cfg, self.d, self.tok, self.inv = cfg, d, tok, inv
        self.train_set = splits["train"][0]
        self.dev_set = splits["dev"][0]
        self.device = d.device
        self.amp = devices.amp_mode(self.device)
        self.model = model_lib.build_trainable(cfg, keep, self.device, self.amp)
        self.params = model_lib.trainable_parameters(self.model)
        distributed.broadcast_params(d, self.params)
        torch.manual_seed(cfg.seed + 1000 * d.rank)  # different dropout noise per process
        self.accum = max(1, cfg.accum // d.world)
        self.steps_per_epoch = self.count_steps()
        total = max(1, self.steps_per_epoch * cfg.epochs)
        self.optimizer = torch.optim.AdamW(self.params, lr=cfg.lr, weight_decay=cfg.weight_decay)
        self.scheduler = get_cosine_schedule_with_warmup(
            self.optimizer, int(cfg.warmup_ratio * total), total
        )
        self.scaler = devices.grad_scaler(self.device, self.amp)
        # every process must take the same branch (progress lines hold a collective call)
        self.mode = distributed.gather_objects(d, progress.resolve(cfg.progress))[0]
        self.steplog = steplog.StepLog(Path(cfg.out_dir) / "train_log.jsonl", cfg.tensorboard, d.main)
        self.global_step, self.last_norm, self.last_epoch = 0, None, {}

    def count_steps(self):
        """Optimizer steps per epoch (a remainder smaller than the number of processes is dropped)."""
        batches = -(-len(self.train_set) // self.cfg.batch_size)
        per_process = batches // self.d.world
        return -(-per_process // self.accum)

    def batch_logits(self, batch):
        """(logits over the reduced vocabulary, targets) of a list of examples."""
        ids, mask, labels = data.collate(batch, self.tok.pad_token_id)
        with devices.autocast(self.device, self.amp):
            out = self.model(input_ids=ids.to(self.device), attention_mask=mask.to(self.device))
        logits = out.logits[:, :-1].float()
        head = model_lib.find_head(self.model)
        targets = head.targets(labels[:, 1:].to(self.device))
        return logits.reshape(-1, logits.size(-1)), targets.reshape(-1)

    def step(self):
        """One optimizer step: average the gradients of the processes, clip, update."""
        distributed.average_gradients(self.d, self.params)
        self.scaler.unscale_(self.optimizer)
        self.last_norm = torch.nn.utils.clip_grad_norm_(self.params, 1.0)
        self.scaler.step(self.optimizer)
        self.scaler.update()
        self.scheduler.step()
        self.optimizer.zero_grad(set_to_none=True)
        self.global_step += 1

    def train_epoch(self, epoch):
        """One pass over this process's share of the training data. Returns the mean loss per
        sample over all processes. Progress: a tqdm bar or plain lines (--progress); every --log-every
        samples a row goes to train_log.jsonl."""
        self.model.train()
        chunks = data.epoch_batches(self.train_set, self.cfg.batch_size, self.cfg.seed, epoch)
        mine = distributed.shard(self.d, chunks)
        total = sum(len(c) for c in mine)
        every = max(1, self.cfg.log_every // self.cfg.batch_size)
        loss_sum, done, tokens, started = 0.0, 0, 0, time.time()
        window, window_n = 0.0, 0
        bar = progress.bar(self.mode, total, f"epoch {epoch}/{self.cfg.epochs}", self.d.main)
        for b, idx in enumerate(mine, 1):
            batch = [self.train_set[i] for i in idx]
            logits, targets = self.batch_logits(batch)
            loss = F.cross_entropy(logits, targets, ignore_index=-100)
            self.scaler.scale(loss / self.accum).backward()
            loss_sum += loss.item() * len(batch)
            window += loss.item() * len(batch)
            window_n += len(batch)
            done += len(batch)
            tokens += sum(data.length(e) for e in batch)
            if b % self.accum == 0 or b == len(mine):
                self.step()
            if bar:
                bar.update(len(batch))
                bar.set_postfix(loss=f"{loss_sum / done:.3f}")
            if b % every == 0 or b == len(mine):
                if self.mode == "lines":
                    self.log_progress(epoch, done, total, loss_sum, started)
                self.log_step(epoch, done, window / max(window_n, 1), started)
                window, window_n = 0.0, 0
        if bar:
            bar.close()
        sums = distributed.gather_objects(self.d, (loss_sum, done, tokens))
        self.last_epoch = {"samples": sum(n for _, n, _ in sums), "tokens": sum(t for _, _, t in sums)}
        return sum(s for s, _, _ in sums) / max(sum(n for _, n, _ in sums), 1)

    def log_step(self, epoch, done, loss, started):
        """One row of train_log.jsonl (main process): this process's mean loss since the last row."""
        if not self.steplog.enabled:
            return
        norm = float(self.last_norm) if self.last_norm is not None else None
        self.steplog.write(
            epoch=epoch,
            step=self.global_step,
            samples=done,
            loss=round(loss, 5),
            lr=self.scheduler.get_last_lr()[0],
            grad_norm=None if norm is None else round(norm, 4),
        )

    def log_progress(self, epoch, done, total, loss_sum, started):
        memory = distributed.peak_memory_per_process(self.d, devices.peak_memory_gb(self.device))
        line = progress.line(
            "train", epoch, self.cfg.epochs, done, total, loss_sum, started, memory
        )
        distributed.say(self.d, line, flush=True)

    @torch.no_grad()
    def dev_loss(self):
        """Mean cross-entropy of the dev answers (teacher forced, no decoding). Compare it with the
        training loss to see overfitting."""
        self.model.eval()
        total = count = 0
        for example in distributed.shard(self.d, self.dev_set, equal=False):
            logits, targets = self.batch_logits([example])
            total += F.cross_entropy(logits, targets, ignore_index=-100, reduction="sum").item()
            count += int((targets != -100).sum())
        parts = distributed.gather_objects(self.d, (total, count))
        return sum(t for t, _ in parts) / max(sum(c for _, c in parts), 1)

    def parse(self, examples, label):
        """(raw, constrained, texts) for the examples, decoded by all processes."""
        devices.free_memory(self.device)
        result = generate_all(
            self.d, self.model, self.tok, examples, self.cfg, self.device, self.inv, self.amp, label
        )
        devices.free_memory(self.device)
        return result

    def evaluate(self, examples, label):
        """(scores, constrained graphs, raw graphs, generated texts) of one split."""
        started = time.time()
        raw, constrained, texts = self.parse(examples, label)
        golds = [e["gold"] for e in examples]
        res = scores.score_split(raw, constrained, golds, self.inv)
        if self.d.main:
            scores.report(label, res, (time.time() - started) / 60)
        return res, constrained, raw, texts


def append_evolution(path, epoch, examples, constrained):
    """Add the dev predictions of this epoch to dev_evolution.jsonl (to follow how graphs change)."""
    rows = [
        {"epoch": epoch, "uid": e["uid"], "text": e["text"], "gold": e["gold"], "prediction": c}
        for e, c in zip(examples, constrained)
    ]
    with open(path, "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def monitor_dev(trainer, out, epoch, row):
    """Greedy-decode the dev split with the current weights and add the scores to the epoch row."""
    res, constrained, _, _ = trainer.evaluate(trainer.dev_set, f"epoch {epoch} dev")
    if trainer.d.main:
        append_evolution(out / "dev_evolution.jsonl", epoch, trainer.dev_set, constrained)
    row["dev_smatch"] = res["constrained"]["smatch"]["f1"]
    row["dev_valid"] = res["constrained"]["valid_rate"]


def time_is_up(cfg, started, minutes):
    """True when another epoch (as long as the longest so far) would pass --max-hours."""
    if not (cfg.max_hours and minutes):
        return False
    return (time.time() - started) / 3600 + max(minutes) / 60 > cfg.max_hours


def best_epoch(log):
    """The epoch with the highest dev Smatch (the first one on a tie), or 0 without any score."""
    scored = [row for row in log if "dev_smatch" in row]
    return max(scored, key=lambda row: (row["dev_smatch"], -row["epoch"]))["epoch"] if scored else 0


def keep_best(trainer, out, log):
    """Save the adapter to best_adapter/ when the epoch just finished is the best so far."""
    d = trainer.d
    if best_epoch(log) != log[-1]["epoch"]:
        return
    if d.main:
        trainer.model.save_pretrained(out / "best_adapter")
    distributed.say(
        d, f"[best] epoch {log[-1]['epoch']} dev Smatch {log[-1]['dev_smatch']}", flush=True
    )
    distributed.barrier(d)


def restore_best(trainer, out, log):
    """Load best_adapter/ back into the model (every process reads it)."""
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file

    distributed.barrier(trainer.d)
    folder = out / "best_adapter"
    if not folder.exists() or not best_epoch(log):
        return
    state = load_file(str(folder / "adapter_model.safetensors"))
    set_peft_model_state_dict(trainer.model, state)
    distributed.say(
        trainer.d,
        f"[best] using the weights of epoch {best_epoch(log)} for the final scores",
        flush=True,
    )


def train_loop(trainer, cfg, out):
    """Epochs with a dev check and a checkpoint after each. Returns the per-epoch log."""
    d = trainer.d
    source = Path(cfg.resume) if cfg.resume else out
    state = source / "ckpt" / "state.pt"
    first, log = checkpoint.resume(
        state, trainer.model, trainer.optimizer, trainer.scheduler, trainer.scaler, d.device
    )
    if first > 1:
        distributed.say(d, f"[resume] epoch {first - 1} loaded from {state}", flush=True)
        earlier = source / "best_adapter"
        if d.main and earlier.exists() and not (out / "best_adapter").exists():
            shutil.copytree(earlier, out / "best_adapter")
        distributed.barrier(d)
    trainer.global_step = trainer.scheduler.last_epoch  # optimizer steps already taken (0 on a new run)
    started, minutes = time.time(), []
    for epoch in range(first, cfg.epochs + 1):
        if time_is_up(cfg, started, minutes):
            distributed.say(d, f"[time] {cfg.max_hours} h reached: stopping before epoch {epoch}")
            break
        t0 = time.time()
        row = {"epoch": epoch, "loss": round(trainer.train_epoch(epoch), 4)}
        t1 = time.time()
        row["train_minutes"] = round((t1 - t0) / 60, 2)
        row |= runstats.epoch_speed(trainer.last_epoch["samples"], trainer.last_epoch["tokens"], t1 - t0)
        row["dev_loss"] = round(trainer.dev_loss(), 4)
        monitor_dev(trainer, out, epoch, row)
        row["dev_minutes"] = round((time.time() - t1) / 60, 2)
        minutes.append((time.time() - t0) / 60)
        row["minutes"] = round(minutes[-1], 1)
        log.append(row)
        distributed.say(d, "[epoch]", row, flush=True)
        keep_best(trainer, out, log)
        if d.main and runconfig.should_save(epoch, cfg.epochs, cfg.save_every):
            checkpoint.save(
                out / "ckpt" / "state.pt",
                epoch,
                log,
                trainer.model,
                trainer.optimizer,
                trainer.scheduler,
                trainer.scaler,
            )
        if runstats.should_stop(log, "dev_smatch", cfg.patience):
            distributed.say(
                d,
                f"[early stop] dev Smatch has not improved for {cfg.patience} epochs "
                f"(best epoch {best_epoch(log)}): stopping after epoch {epoch}",
                flush=True,
            )
            break
    restore_best(trainer, out, log)
    return log


def write_results(out, cfg, d, log, splits, dev_res, test_res, test_parsed, stats=None):
    """metrics.json and predictions.jsonl (test)."""
    metrics = {
        "config": cfg.as_dict(),
        "processes": d.world,
        "epochs": log,
        "best_epoch": best_epoch(log),
        "train_stats": splits["train"][1],
        "eval_stats": splits["test"][1],
        "metrics": test_res,
        "dev_metrics": dev_res,
    }
    if stats:
        metrics["run_stats"] = stats.summary(log)
        print(stats.line(log), flush=True)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    constrained, raw, texts = test_parsed
    rows = [
        {
            "uid": e["uid"],
            "text": e["text"],
            "gold": e["gold"],
            "raw": r,
            "constrained": c,
            "generated": t,
        }
        for e, r, c, t in zip(splits["test"][0], raw, constrained, texts)
    ]
    jsonl.write(out / "predictions.jsonl", rows)


def write_silver(out, splits, silver):
    """metrics_silver.json and <name>_predictions.jsonl for each silver split that was scored."""
    if not silver:
        return
    (out / "metrics_silver.json").write_text(json.dumps({n: r[0] for n, r in silver.items()}, indent=1))
    for name, (_, constrained, raw, texts) in silver.items():
        rows = [
            {"uid": e["uid"], "text": e["text"], "gold": e["gold"], "raw": r, "constrained": c, "generated": t}
            for e, r, c, t in zip(splits[name][0], raw, constrained, texts)
        ]
        jsonl.write(out / f"{name}_predictions.jsonl", rows)


def final_evaluation(trainer, cfg, out, log, splits, stats=None):
    """Save the adapter, score dev and test, write the result files."""
    d = trainer.d
    trainer.optimizer.zero_grad(set_to_none=True)
    if d.main:
        trainer.model.save_pretrained(out / "adapter")
    dev_res, _, _, _ = trainer.evaluate(trainer.dev_set, "final dev")
    test_set = splits["test"][0]
    test_res, constrained, raw, texts = trainer.evaluate(test_set, "final test")
    silver = {}
    for name in SILVER:  # reported only; the checkpoint was chosen on the gold dev
        if name in splits:
            silver[name] = trainer.evaluate(splits[name][0], f"final {name}")
    if d.main:
        write_results(out, cfg, d, log, splits, dev_res, test_res, (constrained, raw, texts), stats)
        write_silver(out, splits, silver)


def run(cfg, d):
    """Everything one process does."""
    out = Path(cfg.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if d.main:
        runconfig.save_resolved(cfg, out)
    run_stats = runstats.RunStats(d.world)
    random.seed(cfg.seed)
    torch.manual_seed(cfg.seed)
    if cfg.smoke:
        cfg = dataclasses.replace(cfg, epochs=1, max_new_tokens=SMOKE_MAX_NEW_TOKENS)
    tok = model_lib.load_tokenizer(cfg.model)
    splits = build_splits(cfg, tok)
    inv = Inventory(Path(cfg.data_dir) / "inventory.jsonl")
    keep = output_vocabulary(tok, inv, splits)
    if d.main:
        (out / "keep_tokens.json").write_text(json.dumps(keep))
    for name, (_, stats) in splits.items():
        distributed.say(d, f"[data] {name} {stats}", flush=True)
    distributed.say(d, f"[vocab] output layer over {len(keep)} of {len(tok)} tokens", flush=True)
    trainer = Trainer(cfg, d, tok, inv, splits, keep)
    distributed.say(
        d,
        f"[model] {cfg.model} device {d.device} precision {trainer.amp or 'fp32'} processes "
        f"{d.world} accumulation per process {trainer.accum}",
        flush=True,
    )
    log = train_loop(trainer, cfg, out)
    trainer.steplog.close()
    final_evaluation(trainer, cfg, out, log, splits, run_stats)


def main(argv=None):
    logging.getLogger("penman").setLevel(logging.ERROR)
    cfg = parse_args(argv)
    runconfig.configure_model(cfg)
    d = distributed.setup(device=cfg.device)
    try:
        run(cfg, d)
    finally:
        distributed.teardown(d)


if __name__ == "__main__":
    main()
