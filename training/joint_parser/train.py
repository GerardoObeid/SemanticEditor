"""Train the sentence parser together with the alignment head.

Loss = graph loss (as in sentence_parser) + lam * span loss of the head, which reads the hidden
states after layer 16 at the node and word positions of the gold graph (teacher forcing). The
epoch is chosen by dev Smatch of the generated graphs, as before; the alignment is reported next
to it (dev and test, gold graph as input, exact match by span length).

    python -m joint_parser.train --data DIR --alignments FILE --out DIR [--lam 1.0] [--layer 16]
    torchrun --nproc_per_node=2 -m joint_parser.train ...

Output: everything sentence_parser.train writes, plus head.pt, best_head.pt, align_metrics.json.
There is no resume (the checkpoint of sentence_parser does not hold the head)."""

import argparse
import json
import logging
import random
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import get_cosine_schedule_with_warmup

from alignment_probe.extract import locate
from alignment_probe.span import SpanHead, span_loss, span_predict
from alignment_probe.train import score as align_score
from sentence_parser import data as sdata, model as model_lib, train as base
from umr_training import checkpoint, devices, distributed, jsonl
from umr_training.graphs import Inventory


def read_alignments(path):
    """{uid: (tokens, {variable: [first, last]})} from a jsonl with sent_id (or uid), tokens, alignment."""
    return {
        r.get("sent_id") or r["uid"]: (r["tokens"], r["alignment"]) for r in jsonl.read(path)
    }


def attach(examples, rows, alignments, tok):
    """Add node_pos, word_pos and labels to every example that has an alignment (others get None)."""
    by_uid = {r["uid"]: r for r in rows}
    missing = 0
    for ex in examples:
        ex["node_pos"] = None
        found = alignments.get(ex["uid"])
        row = by_uid[ex["uid"]]
        loc = locate(row["text_raw"], found[0], row["graph"], tok) if found else None
        if loc is None or loc["ids"] != ex["prompt"] + ex["completion"]:
            missing += 1
            continue
        ex["node_pos"], ex["word_pos"] = loc["node_pos"], loc["word_pos"]
        ex["labels"] = [found[1].get(v, [0, 0]) for v in loc["order"]]
    return missing


class JointTrainer(base.Trainer):
    def __init__(self, cfg, d, tok, inv, splits, keep, layer, lam, head_lr):
        super().__init__(cfg, d, tok, inv, splits, keep)
        self.layer, self.lam = layer, lam
        dim = self.model.config.hidden_size
        self.head = SpanHead(dim, 256, 0.3, 12, True).to(self.device)
        head_params = list(self.head.parameters())
        distributed.broadcast_params(d, head_params)
        lora = self.params
        self.params = lora + head_params
        total = max(1, self.steps_per_epoch * cfg.epochs)
        self.optimizer = torch.optim.AdamW(
            [
                {"params": lora, "lr": cfg.lr},
                {"params": head_params, "lr": head_lr},
            ],
            weight_decay=cfg.weight_decay,
        )
        self.scheduler = get_cosine_schedule_with_warmup(
            self.optimizer, int(cfg.warmup_ratio * total), total
        )
        self.align_loss = torch.zeros(())

    def _span_loss(self, hidden, batch):
        losses = []
        for b, e in enumerate(batch):
            if e.get("node_pos") is None:
                continue
            h = hidden[b]
            nodes = h[e["node_pos"]].float()
            words = torch.stack([h[w].float().mean(0) for w in e["word_pos"]])
            losses.append(span_loss(self.head, nodes, words, e["labels"]))
        if not losses:
            return hidden.new_zeros((), dtype=torch.float32)
        return sum(losses) / len(losses)

    def batch_logits(self, batch):
        ids, mask, labels = sdata.collate(batch, self.tok.pad_token_id)
        self.head.train(self.model.training)
        with devices.autocast(self.device, self.amp):
            out = self.model(
                input_ids=ids.to(self.device),
                attention_mask=mask.to(self.device),
                output_hidden_states=True,
            )
        if torch.is_grad_enabled():
            self.align_loss = self._span_loss(out.hidden_states[self.layer], batch)
        logits = out.logits[:, :-1].float()
        head = model_lib.find_head(self.model)
        targets = head.targets(labels[:, 1:].to(self.device))
        return logits.reshape(-1, logits.size(-1)), targets.reshape(-1)

    def train_epoch(self, epoch):
        """As sentence_parser's, with the span loss added to the graph loss."""
        self.model.train()
        chunks = sdata.epoch_batches(self.train_set, self.cfg.batch_size, self.cfg.seed, epoch)
        mine = distributed.shard(self.d, chunks)
        total = sum(len(c) for c in mine)
        every = max(1, self.cfg.log_every // self.cfg.batch_size)
        loss_sum = span_sum = 0.0
        done, started = 0, time.time()
        for b, idx in enumerate(mine, 1):
            batch = [self.train_set[i] for i in idx]
            logits, targets = self.batch_logits(batch)
            lm = F.cross_entropy(logits, targets, ignore_index=-100)
            loss = lm + self.lam * self.align_loss
            self.scaler.scale(loss / self.accum).backward()
            loss_sum += lm.item() * len(batch)
            span_sum += float(self.align_loss) * len(batch)
            done += len(batch)
            if b % self.accum == 0 or b == len(mine):
                self.step()
            if b % every == 0 or b == len(mine):
                self.log_progress(epoch, done, total, loss_sum, started)
        sums = distributed.gather_objects(self.d, (loss_sum, span_sum, done))
        n = max(sum(s[2] for s in sums), 1)
        self.last_span_loss = sum(s[1] for s in sums) / n
        return sum(s[0] for s in sums) / n

    @torch.no_grad()
    def align_eval(self, examples):
        """Alignment scores on gold graphs (teacher forced): over all nodes, by span length."""
        self.model.eval()
        self.head.eval()
        pairs = []
        mine = distributed.shard(self.d, [e for e in examples if e.get("node_pos")], equal=False)
        for k in range(0, len(mine), 8):
            batch = mine[k : k + 8]
            ids, mask, _ = sdata.collate(batch, self.tok.pad_token_id)
            with devices.autocast(self.device, self.amp):
                out = self.model(
                    input_ids=ids.to(self.device),
                    attention_mask=mask.to(self.device),
                    output_hidden_states=True,
                )
            h = out.hidden_states[self.layer]
            for b, e in enumerate(batch):
                nodes = h[b][e["node_pos"]].float()
                words = torch.stack([h[b][w].float().mean(0) for w in e["word_pos"]])
                pairs += list(zip(span_predict(self.head, nodes, words), e["labels"]))
        gathered = distributed.gather_objects(self.d, pairs)
        return align_score([p for part in gathered for p in part])


def parse_args(argv=None):
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("--alignments", required=True)
    ap.add_argument("--layer", type=int, default=16)
    ap.add_argument("--lam", type=float, default=1.0)
    ap.add_argument("--head-lr", type=float, default=1e-3)
    mine, rest = ap.parse_known_args(argv)
    cfg = base.parse_args(rest)
    return cfg, mine


def build_splits(cfg, tok, alignments):
    train, dev, test = base.load_splits(cfg)
    splits = {}
    for name, rows, is_train in (("train", train, True), ("dev", dev, False), ("test", test, False)):
        examples, stats = sdata.build(rows, tok, cfg.max_len, is_train)
        stats["no_alignment"] = attach(examples, rows, alignments, tok)
        splits[name] = (examples, stats)
    return splits


def train_loop(trainer, cfg, out):
    d = trainer.d
    started, minutes, log = time.time(), [], []
    for epoch in range(1, cfg.epochs + 1):
        if base.time_is_up(cfg, started, minutes):
            distributed.say(d, f"[time] {cfg.max_hours} h reached: stopping before epoch {epoch}")
            break
        t0 = time.time()
        row = {"epoch": epoch, "loss": round(trainer.train_epoch(epoch), 4)}
        row["span_loss"] = round(trainer.last_span_loss, 4)
        row["dev_loss"] = round(trainer.dev_loss(), 4)
        base.monitor_dev(trainer, out, epoch, row)
        row["dev_align"] = trainer.align_eval(trainer.dev_set)
        minutes.append((time.time() - t0) / 60)
        row["minutes"] = round(minutes[-1], 1)
        log.append(row)
        distributed.say(d, "[epoch]", row, flush=True)
        if base.best_epoch(log) == epoch and d.main:
            trainer.model.save_pretrained(out / "best_adapter")
            torch.save(trainer.head.state_dict(), out / "best_head.pt")
        distributed.barrier(d)
    base.restore_best(trainer, out, log)
    state = torch.load(out / "best_head.pt", map_location=trainer.device)
    trainer.head.load_state_dict(state)
    return log


def run(cfg, extra, d):
    out = Path(cfg.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    random.seed(cfg.seed)
    torch.manual_seed(cfg.seed)
    if cfg.smoke:
        import dataclasses

        cfg = dataclasses.replace(cfg, epochs=1, max_new_tokens=base.SMOKE_MAX_NEW_TOKENS)
    tok = model_lib.load_tokenizer(cfg.model)
    splits = build_splits(cfg, tok, read_alignments(extra.alignments))
    inv = Inventory(Path(cfg.data_dir) / "inventory.jsonl")
    keep = base.output_vocabulary(tok, inv, splits)
    if d.main:
        (out / "keep_tokens.json").write_text(json.dumps(keep))
    for name, (_, stats) in splits.items():
        distributed.say(d, f"[data] {name} {stats}", flush=True)
    trainer = JointTrainer(cfg, d, tok, inv, splits, keep, extra.layer, extra.lam, extra.head_lr)
    distributed.say(
        d,
        f"[model] {cfg.model} device {d.device} precision {trainer.amp or 'fp32'} processes {d.world} "
        f"layer {extra.layer} lam {extra.lam} head lr {extra.head_lr}",
        flush=True,
    )
    log = train_loop(trainer, cfg, out)
    base.final_evaluation(trainer, cfg, out, log, splits)
    align = {
        "dev": trainer.align_eval(trainer.dev_set),
        "test": trainer.align_eval(splits["test"][0]),
        "note": "gold graph as input (teacher forced); same scores as alignment_probe",
    }
    if d.main:
        torch.save(trainer.head.state_dict(), out / "head.pt")
        (out / "align_metrics.json").write_text(json.dumps(align, indent=1))
        distributed.say(d, "[align test]", json.dumps(align["test"]), flush=True)
    distributed.barrier(d)


def main(argv=None):
    logging.getLogger("penman").setLevel(logging.ERROR)
    cfg, extra = parse_args(argv)
    d = distributed.setup(device=cfg.device)
    try:
        run(cfg, extra, d)
    finally:
        distributed.teardown(d)


if __name__ == "__main__":
    main()
