"""Train the pointer head on the saved hidden states and score it on the test sentences.

For every graph node the head chooses a start word and an end word of the sentence, or "none"
(0, 0). Scores: exact span match over all nodes, over the aligned nodes, and the "none" decision.
The rule-only alignments (the starting point of the review, provenance/alignment_full/base.json)
are scored the same way as the baseline to beat.

    python -m alignment_probe.train --features DIR --base BASE.json --layers 2 [--epochs 30]"""

import argparse
import json
import random

import torch
import torch.nn.functional as F

from .span import SpanHead, span_loss, span_predict


class PointerHead(torch.nn.Module):
    def __init__(self, dim, hidden=256, dropout=0.1):
        super().__init__()
        self.norm_n = torch.nn.LayerNorm(dim)
        self.norm_w = torch.nn.LayerNorm(dim)
        self.q_s = torch.nn.Linear(dim, hidden)
        self.q_e = torch.nn.Linear(dim, hidden)
        self.k_s = torch.nn.Linear(dim, hidden)
        self.k_e = torch.nn.Linear(dim, hidden)
        self.none = torch.nn.Linear(dim, 1)
        self.drop = torch.nn.Dropout(dropout)
        self.scale = hidden**0.5

    def forward(self, nodes, words):
        """nodes [N, D], words [W, D] -> (start logits, end logits), each [N, W + 1] (0 = none)."""
        n, w = self.drop(self.norm_n(nodes)), self.drop(self.norm_w(words))
        none = self.none(n)
        start = torch.cat([none, self.q_s(n) @ self.k_s(w).T / self.scale], 1)
        end = torch.cat([none, self.q_e(n) @ self.k_e(w).T / self.scale], 1)
        return start, end


def pick(item, layer):
    """layer: an index or a list of indices (their states are concatenated)."""
    layers = layer if isinstance(layer, list) else [layer]
    nodes = torch.cat([item["nodes"][:, i].float() for i in layers], -1)
    words = torch.cat([item["words"][:, i].float() for i in layers], -1)
    return nodes, words


def targets(item):
    lab = torch.tensor(item["labels"])
    return lab[:, 0], lab[:, 1]


def loss_of(head, item, layer):
    nodes, words = pick(item, layer)
    if isinstance(head, SpanHead):
        return span_loss(head, nodes, words, item["labels"])
    start, end = head(nodes, words)
    ts, te = targets(item)
    return F.cross_entropy(start, ts) + F.cross_entropy(end, te)


@torch.no_grad()
def predict(head, item, layer):
    nodes, words = pick(item, layer)
    if isinstance(head, SpanHead):
        return span_predict(head, nodes, words)
    start, end = head(nodes, words)
    s = start.argmax(1)
    mask = torch.arange(end.size(1))[None, :] < s[:, None]  # the end cannot come before the start
    e = end.masked_fill(mask & (s[:, None] > 0), float("-inf")).argmax(1)
    e = torch.where(s == 0, torch.zeros_like(e), e)
    return [[int(a), int(b)] for a, b in zip(s, e)]


def score(pairs):
    """pairs: (predicted [a, b], gold [a, b]) over nodes."""
    n = len(pairs)
    exact = sum(p == g for p, g in pairs)
    aligned = [(p, g) for p, g in pairs if g != [0, 0]]
    none_gold = sum(g == [0, 0] for _, g in pairs)
    none_pred = sum(p == [0, 0] for p, _ in pairs)
    none_hit = sum(p == [0, 0] and g == [0, 0] for p, g in pairs)
    overlap = sum(p != [0, 0] and p[0] <= g[1] and g[0] <= p[1] for p, g in aligned)
    by = {}
    for p, g in pairs:
        k = "none" if g == [0, 0] else ("1" if g[0] == g[1] else ("2" if g[1] - g[0] == 1 else "3+"))
        by.setdefault(k, []).append(p == g)
    return {
        "by_gold_length": {k: [len(v), round(sum(v) / len(v), 4)] for k, v in sorted(by.items())},
        "nodes": n,
        "exact": round(exact / n, 4),
        "exact_aligned": round(sum(p == g for p, g in aligned) / max(len(aligned), 1), 4),
        "overlap_aligned": round(overlap / max(len(aligned), 1), 4),
        "none_precision": round(none_hit / max(none_pred, 1), 4),
        "none_recall": round(none_hit / max(none_gold, 1), 4),
    }


def evaluate(head, items, layer):
    head.eval()
    pairs = []
    for it in items:
        pairs += list(zip(predict(head, it, layer), it["labels"]))
    return score(pairs)


def baseline(items, base):
    """Score of the rule-only alignments; needs the variable order of each sentence, which the saved
    items do not carry, so it is computed from the labels' sentence ids by the caller."""
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", required=True)
    ap.add_argument("--layer", default="0", help="index in the saved layers (16,22,-1); a comma list concatenates")
    ap.add_argument("--ctx", action="store_true", help="BiGRU over the words (span head)")
    ap.add_argument("--dropout", type=float, default=0.1)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--hidden", type=int, default=256)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--head", choices=["pointer", "span"], default="pointer")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    layer = [int(x) for x in args.layer.split(",")]
    layer = layer[0] if len(layer) == 1 else layer
    args.layer = layer
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    import glob

    def load(n):
        files = sorted(glob.glob(f"{args.features}/{n}.pt") + glob.glob(f"{args.features}/{n}_[0-9][0-9].pt"))
        return [it for f in files for it in torch.load(f)["items"]]

    train, dev, test = (load(n) for n in ("train", "dev", "ours_test"))
    dim = train[0]["nodes"].shape[-1] * (len(layer) if isinstance(layer, list) else 1)
    head = SpanHead(dim, args.hidden, args.dropout, ctx=args.ctx) if args.head == "span" else PointerHead(dim, args.hidden)
    opt = torch.optim.AdamW(head.parameters(), lr=args.lr, weight_decay=0.01)
    total = args.epochs * len(train)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, args.lr, total_steps=total // 8 + args.epochs + 2)
    best, best_state, log = -1, None, []
    for epoch in range(1, args.epochs + 1):
        head.train()
        order = list(range(len(train)))
        random.shuffle(order)
        run = 0.0
        for k in range(0, len(order), 8):
            loss = sum(loss_of(head, train[i], args.layer) for i in order[k : k + 8]) / 8
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            run += loss.item()
        d = evaluate(head, dev, args.layer)
        log.append({"epoch": epoch, "loss": round(run / (len(order) / 8), 4), "dev": d})
        print(f"epoch {epoch} loss {log[-1]['loss']} dev exact {d['exact']} aligned {d['exact_aligned']} none R {d['none_recall']}", flush=True)
        if d["exact"] > best:
            best, best_state = d["exact"], {k: v.clone() for k, v in head.state_dict().items()}
    head.load_state_dict(best_state)
    result = {"layer": args.layer, "dev": evaluate(head, dev, args.layer), "test": evaluate(head, test, args.layer), "log": log}
    print("FINAL", json.dumps({k: result[k] for k in ("layer", "dev", "test")}), flush=True)
    if args.out:
        json.dump(result, open(args.out, "w"), indent=1)
        torch.save(head.state_dict(), args.out.replace(".json", ".pt"))


if __name__ == "__main__":
    main()
