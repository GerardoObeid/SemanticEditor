"""Train the window parser (pilot): same model, data, recipe and trainer as the sentence parser, but
every example is a window of consecutive sentences of one document and the model writes all their
graphs in one answer. Scores are per sentence, on the same dev and test sentences.

    python -m window_parser.train --data ../trainsets/sentence --out runs/win
    torchrun --nproc_per_node=2 -m window_parser.train --data DIR --out DIR

Output folder: metrics.json, predictions.jsonl (one row per test sentence), windows_test.jsonl,
dev_evolution.jsonl, adapter/, best_adapter/, keep_tokens.json, ckpt/state.pt."""

import argparse
import dataclasses
import json
import logging
import random
import time
from pathlib import Path

import torch

from sentence_parser import data as sdata, model as model_lib, scores
from sentence_parser.config import Config
from sentence_parser import train as base
from umr_training import devices, distributed, jsonl
from umr_training.graphs import Inventory

from . import data, decode

SMOKE_MAX_NEW_TOKENS = 400


class WindowTrainer(base.Trainer):
    """The sentence trainer with window decoding and scoring."""

    def evaluate(self, examples, label):
        started = time.time()
        devices.free_memory(self.device)
        texts = decode.generate_all(
            self.d, self.model, self.tok, examples, self.cfg, self.device, self.amp, label
        )
        devices.free_memory(self.device)
        res, results = decode.score_windows(examples, texts, self.inv)
        if self.d.main:
            scores.report(label, res, (time.time() - started) / 60)
            print(f"  windows answered {res['windows']}", flush=True)
        constrained = ["\n".join(g or "" for g in r[1]) for r in results]
        raw = ["\n".join(g or "" for g in r[0]) for r in results]
        return res, constrained, raw, texts


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    d = Config(batch_size=1, accum=2, epochs=4, max_len=2400, max_new_tokens=2600, gen_batch=6)
    ap.add_argument("--model", default=d.model)
    ap.add_argument("--epochs", type=int, default=d.epochs)
    ap.add_argument("--lr", type=float, default=d.lr)
    ap.add_argument("--lora-r", type=int, default=d.lora_r)
    ap.add_argument("--max-len", type=int, default=d.max_len)
    ap.add_argument("--max-new-tokens", type=int, default=d.max_new_tokens)
    ap.add_argument("--batch-size", type=int, default=d.batch_size)
    ap.add_argument("--accum", type=int, default=d.accum)
    ap.add_argument("--gen-batch", type=int, default=d.gen_batch)
    ap.add_argument("--seed", type=int, default=d.seed)
    ap.add_argument("--max-hours", type=float, default=0.0)
    ap.add_argument("--resume", default="")
    ap.add_argument("--log-every", type=int, default=d.log_every)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--device", default="")
    ap.add_argument("--win-low", type=int, default=4, help="smallest training window (sentences)")
    ap.add_argument("--win-high", type=int, default=8, help="largest training window = eval window")
    args = vars(ap.parse_args(argv))
    win = (args.pop("win_low"), args.pop("win_high"))
    args["data_dir"] = args.pop("data")
    args["out_dir"] = args.pop("out")
    return Config(**args), win


def build_splits(cfg, tok, win):
    train, dev, test = base.load_splits(cfg)
    low, high = win
    return {
        "train": data.build(train, tok, cfg.max_len, True, low, high, cfg.seed),
        "dev": data.build(dev, tok, cfg.max_len, False, low, high),
        "test": data.build(test, tok, cfg.max_len, False, low, high),
    }


def write_results(out, cfg, d, win, log, splits, dev_res, test_res, test_texts, test_results):
    metrics = {
        "config": {**cfg.as_dict(), "window_low": win[0], "window_high": win[1]},
        "processes": d.world,
        "epochs": log,
        "best_epoch": base.best_epoch(log),
        "train_stats": splits["train"][1],
        "eval_stats": splits["test"][1],
        "metrics": test_res,
        "dev_metrics": dev_res,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    rows, windows = [], []
    for ex, text, (raw, cons, segs) in zip(splits["test"][0], test_texts, test_results):
        windows.append({"uids": ex["uids"], "generated": text})
        for k, uid in enumerate(ex["uids"]):
            rows.append(
                {
                    "uid": uid,
                    "text": ex["texts"][k],
                    "gold": ex["golds"][k],
                    "raw": raw[k],
                    "constrained": cons[k],
                    "generated": segs[k],
                }
            )
    jsonl.write(out / "predictions.jsonl", rows)
    jsonl.write(out / "windows_test.jsonl", windows)


def final_evaluation(trainer, cfg, win, out, log, splits):
    d = trainer.d
    trainer.optimizer.zero_grad(set_to_none=True)
    if d.main:
        trainer.model.save_pretrained(out / "adapter")
    dev_res, _, _, _ = trainer.evaluate(trainer.dev_set, "final dev")
    test_set = splits["test"][0]
    test_res, _, _, texts = trainer.evaluate(test_set, "final test")
    if d.main:
        _, results = decode.score_windows(test_set, texts, trainer.inv)
        write_results(out, cfg, d, win, log, splits, dev_res, test_res, texts, results)


def run(cfg, win, d):
    out = Path(cfg.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    random.seed(cfg.seed)
    torch.manual_seed(cfg.seed)
    if cfg.smoke:
        cfg = dataclasses.replace(cfg, epochs=1, max_new_tokens=SMOKE_MAX_NEW_TOKENS)
    tok = model_lib.load_tokenizer(cfg.model)
    splits = build_splits(cfg, tok, win)
    inv = Inventory(Path(cfg.data_dir) / "inventory.jsonl")
    keep = base.output_vocabulary(tok, inv, splits)
    if d.main:
        (out / "keep_tokens.json").write_text(json.dumps(keep))
    for name, (_, stats) in splits.items():
        distributed.say(d, f"[data] {name} {stats}", flush=True)
    distributed.say(d, f"[vocab] output layer over {len(keep)} of {len(tok)} tokens", flush=True)
    trainer = WindowTrainer(cfg, d, tok, inv, splits, keep)
    distributed.say(
        d,
        f"[model] {cfg.model} device {d.device} precision {trainer.amp or 'fp32'} processes "
        f"{d.world} accumulation per process {trainer.accum} steps/epoch {trainer.steps_per_epoch}",
        flush=True,
    )
    log = base.train_loop(trainer, cfg, out)
    final_evaluation(trainer, cfg, win, out, log, splits)


def main(argv=None):
    logging.getLogger("penman").setLevel(logging.ERROR)
    cfg, win = parse_args(argv)
    d = distributed.setup(device=cfg.device)
    try:
        run(cfg, win, d)
    finally:
        distributed.teardown(d)


if __name__ == "__main__":
    main()
