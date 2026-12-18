"""Train and score the document-level link network. Run from training/:

    ../venv/bin/python -m doc_coref.train

It prints the data it loaded, one line per epoch (loss of every head, dev F1 of every link type)
and, at the end, the test table next to the document-level LLM (models/doclevel/2026-12-11_v2)."""

import argparse
import json
import random
import time
from pathlib import Path

import torch

from umr_training import devices

from . import data
from .model import DocLinkModel

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SELECT = ("coref", "temporal", "modal")  # the best epoch maximises the mean dev F1 of these types


def evaluate(model, docs, device):
    model.eval()
    gold = {t: [] for t in data.TYPES}
    pred = {t: [] for t in data.TYPES}
    for doc in docs:
        links = model.predict(doc.to(device))
        for t in data.TYPES:
            gold[t].append(doc.gold[t])
            pred[t].append(links[t])
    table = {t: data.scores(gold[t], pred[t]) for t in data.TYPES}
    table["ALL"] = data.scores(
        [{(t, l) for t in data.TYPES for l in gold[t][i]} for i in range(len(docs))],
        [{(t, l) for t in data.TYPES for l in pred[t][i]} for i in range(len(docs))],
    )
    return table


def show(title, table, reference=None):
    print(f"\n{title}")
    print(f"{'type':<11}{'gold':>6}{'pred':>6}{'P':>8}{'R':>8}{'F1':>8}" + ("   LLM F1" if reference else ""))
    for t in (*data.TYPES, "ALL"):
        r = table[t]
        ref = f"{reference[t]['f1']:>9}" if reference and t in reference else ""
        print(f"{t:<11}{r['gold']:>6}{r['predicted']:>6}{r['precision']:>8}{r['recall']:>8}{r['f1']:>8}{ref}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default=str(HERE / "features_L16.pt"))
    ap.add_argument("--documents", default=str(ROOT / "dataset/data/v2/documents.jsonl"))
    ap.add_argument("--sentences", default=str(ROOT / "dataset/data/v2/sentences.jsonl"))
    ap.add_argument("--splits", default=str(ROOT / "dataset/data/v2/splits.json"))
    ap.add_argument("--reference", default=str(ROOT / "models/doclevel/2026-12-11_v2/metrics.json"))
    ap.add_argument("--spans", default="", help="spans_L16.pt: mean state of the words aligned to every node (optional input)")
    ap.add_argument("--no-attr", action="store_true", help="do not feed modal-strength, aspect, polarity and mode of the node")
    ap.add_argument("--hidden", type=int, default=256)
    ap.add_argument("--k", type=int, default=20, help="candidates per node in the second stage")
    ap.add_argument("--layers", type=int, default=1)
    ap.add_argument("--dropout", type=float, default=0.3)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--limit", type=int, default=0, help="train on this many documents only (smoke test)")
    ap.add_argument("--out", default=str(HERE / "runs/latest"))
    args = ap.parse_args()

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    device = devices.pick_device(args.device)
    docs = data.read_jsonl(args.documents)
    sentences = data.read_jsonl(args.sentences)
    feats = data.load_packed(args.features)
    spans = data.load_packed(args.spans) if args.spans else None
    splits = json.loads(Path(args.splits).read_text())
    groups = {"train": ["train"], "dev": ["dev"], "test": ["test_frozen", "test_extra"]}
    names = list(groups)
    print(f"features: {len(feats)} sentences; documents per split: "
          + ", ".join(f"{n} {sum(len(splits[g]) for g in gs)}" for n, gs in groups.items()), flush=True)
    pick = lambda name: [d for d in docs if any(d["doc_id"] in splits[g] for g in groups[name])]
    vocab = data.concept_vocab(sentences, {d["doc_id"] for d in pick("train")})
    parts = {n: data.build(pick(n), sentences, feats, vocab, spans) for n in names}
    if args.limit:
        parts["train"] = parts["train"][: args.limit]
    for n, ds in parts.items():
        total = {t: sum(len(d.gold[t]) for d in ds) for t in data.TYPES}
        print(f"{n}: {len(ds)} documents, {sum(map(len, ds))} nodes, gold links {total}", flush=True)
    print(f"concept vocabulary: {len(vocab) + 2} (concepts seen twice or more in train)", flush=True)

    model = DocLinkModel(parts["train"][0].x.shape[1], len(vocab) + 2, args.hidden, args.k,
                         args.layers, args.dropout, not args.no_attr, bool(args.spans)).to(device)
    print(f"inputs: parser states + graph attributes {'OFF' if args.no_attr else 'on'}, aligned words {'on' if args.spans else 'off'}", flush=True)
    print(f"parameters: {sum(p.numel() for p in model.parameters()):,}", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-2)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    best, history = (-1.0, 0), []
    for epoch in range(1, args.epochs + 1):
        model.train()
        t0, tot = time.time(), {}
        order = list(parts["train"])
        random.shuffle(order)
        for doc in order:
            opt.zero_grad(set_to_none=True)
            loss, parts_loss = model.loss(doc.to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            for k, v in parts_loss.items():
                tot[k] = tot.get(k, 0.0) + v / len(order)
        dev = evaluate(model, parts["dev"], device)
        score = sum(dev[t]["f1"] for t in SELECT) / len(SELECT)
        history.append({"epoch": epoch, "loss": tot, "dev": dev, "select": round(score, 4)})
        mark = ""
        if score > best[0]:
            best, mark = (score, epoch), "  <- best"
            torch.save(model.state_dict(), out / "best.pt")
        print(f"epoch {epoch:>2} {time.time() - t0:>4.0f}s  loss " +
              " ".join(f"{k} {v:.3f}" for k, v in tot.items()) + "  | dev F1 " +
              " ".join(f"{t} {dev[t]['f1']:.3f}" for t in data.TYPES) + f"  | mean({'/'.join(SELECT)}) {score:.3f}{mark}",
              flush=True)

    model.load_state_dict(torch.load(out / "best.pt"))
    ref = None
    if Path(args.reference).exists():
        ref = json.loads(Path(args.reference).read_text()).get("test")
    dev, test = evaluate(model, parts["dev"], device), evaluate(model, parts["test"], device)
    print(f"\nbest epoch {best[1]} (chosen on dev)")
    show("DEV", dev)
    show("TEST (read once, at the end)", test, ref)
    (out / "metrics.json").write_text(json.dumps({"config": vars(args), "best_epoch": best[1], "dev": dev,
                                                  "test": test, "history": history}, indent=1))
    print(f"\nsaved {out / 'metrics.json'}")


if __name__ == "__main__":
    main()
