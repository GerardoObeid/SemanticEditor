"""Fine-tune the embedding model so that prompts of the same action sit together, and measure it.

    venv/bin/python -m graph_editing.cli.train_actions [--epochs 3] [--out graph_editing/.cache/action_encoder]

Data: data/action_dataset.jsonl; labels = data/actions.json 'label' (similar actions merged).
Train = rows with split 'train', test = split 'heldout' (different DOCUMENTS). Loss: supervised contrastive
(prompts of one label attract, the others repel); batches hold the same number of prompts per label.
Reports, on the held-out documents, the frozen bge-base and the fine-tuned model, each with a logistic
regression and with nearest neighbours (what a FAISS index would return).
"""

import argparse
import collections
import json
import os
import random
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import numpy as np
import torch
import torch.nn.functional as F

DATA = Path(__file__).resolve().parents[1] / "data"
BASE = "BAAI/bge-base-en-v1.5"


def load():
    label = {a["id"]: a["label"] for a in json.load(open(DATA / "actions.json"))["actions"]}
    rows = [json.loads(l) for l in open(DATA / "action_dataset.jsonl")]
    for r in rows:
        r["label"] = label[r["action"]]
    return rows


def supcon(z, y, tau=0.1):
    z = F.normalize(z, dim=1)
    sim = z @ z.T / tau
    eye = torch.eye(len(y), device=z.device, dtype=torch.bool)
    sim = sim.masked_fill(eye, -1e9)
    pos = (y[:, None] == y[None, :]) & ~eye
    logp = sim - torch.logsumexp(sim, dim=1, keepdim=True)
    n = pos.sum(1)
    ok = n > 0
    return -((logp * pos).sum(1)[ok] / n[ok]).mean()


def batches(rows, per_label, rng, steps):
    by = collections.defaultdict(list)
    for r in rows:
        by[r["label"]].append(r)
    labels = sorted(by)
    for _ in range(steps):
        yield [r for lab in labels for r in rng.sample(by[lab], per_label)]


def encode(model, texts):
    return model.encode(texts, batch_size=64, normalize_embeddings=True, show_progress_bar=False)


def report(name, tr, te, ytr, yte):
    from sklearn.linear_model import LogisticRegression

    lr = LogisticRegression(C=10, max_iter=500, class_weight="balanced").fit(tr, ytr)
    acc_lr = (lr.predict(te) == yte).mean()
    sim = te @ tr.T
    ytr = np.array(ytr)
    ok1 = ok3 = 0
    for i, row in enumerate(np.argsort(-sim, 1)[:, :15]):
        w = collections.Counter()
        for j in row:
            w[ytr[j]] += sim[i, j]
        top = [a for a, _ in w.most_common(3)]
        ok1 += top[0] == yte[i]
        ok3 += yte[i] in top
    print(
        f"{name:12s} logistic {acc_lr:.3f}   neighbours top-1 {ok1 / len(yte):.3f} top-3 {ok3 / len(yte):.3f}"
    )
    return lr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=1)
    ap.add_argument("--per-label", type=int, default=4)
    ap.add_argument("--steps", type=int, default=120, help="batches per epoch")
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--out", default=str(DATA.parent / ".cache" / "action_encoder"))
    A = ap.parse_args()
    from sentence_transformers import SentenceTransformer

    rows = load()
    tr = [r for r in rows if r["split"] == "train"]
    te = [r for r in rows if r["split"] == "heldout"]
    ytr, yte = [r["label"] for r in tr], np.array([r["label"] for r in te])
    print(f"{len(tr)} train, {len(te)} held-out, {len({r['label'] for r in rows})} labels")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = SentenceTransformer(BASE, device=device)
    report(
        "frozen",
        encode(model, [r["prompt"] for r in tr]),
        encode(model, [r["prompt"] for r in te]),
        ytr,
        yte,
    )

    rng = random.Random(0)
    opt = torch.optim.AdamW(model.parameters(), lr=A.lr, weight_decay=0.01)
    names = sorted({r["label"] for r in tr})
    for ep in range(A.epochs):
        model.train()
        tot = 0
        for b in batches(tr, A.per_label, rng, A.steps):
            feats = model.tokenize([r["prompt"] for r in b])
            feats = {k: (v.to(device) if torch.is_tensor(v) else v) for k, v in feats.items()}
            z = model(feats)["sentence_embedding"]
            y = torch.tensor([names.index(r["label"]) for r in b], device=device)
            loss = supcon(z, y)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item()
        model.eval()
        print(f"epoch {ep + 1}: loss {tot / A.steps:.3f}")
        etr, ete = encode(model, [r["prompt"] for r in tr]), encode(
            model, [r["prompt"] for r in te]
        )
        lr = report(f"tuned ep{ep + 1}", etr, ete, ytr, yte)

    pred = lr.predict(ete)
    conf = collections.defaultdict(collections.Counter)
    for a, b in zip(yte, pred):
        conf[a][b] += 1
    print("\nper label (tuned, logistic): recall and main confusion")
    for a in sorted(conf):
        n = sum(conf[a].values())
        wrong = [(b, c / n) for b, c in conf[a].most_common(3) if b != a][:2]
        print(f"  {a:18s} {conf[a][a] / n:.2f}  " + "  ".join(f"{b} {p:.2f}" for b, p in wrong))
    model.save(A.out)
    print("saved", A.out)


if __name__ == "__main__":
    main()
