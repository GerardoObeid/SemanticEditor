"""Split a prompt into its steps: syntax alone against syntax + the action classifier.

    venv/bin/python -m graph_editing.cli.eval_split [--lam 0.15] [--encoder graph_editing/.cache/action_encoder]

Truth: data/multistep_dataset.jsonl (each prompt with its ordered steps and the words of each).
  syntax      split_clauses(): regex on sentence ends and ';' plus spaCy coordinated verbs (what runs today).
  classifier  candidate cuts = punctuation, connectors and the syntax cuts; every contiguous piece is scored by
              the action classifier (fine-tuned bge + logistic regression, calibrated by the training set);
              the cut set that maximises  sum(top-1 probability of each piece) - lam * (pieces - 1)  wins.
Scores: right number of steps, boundary precision/recall/F1 (a cut counts if it is within TOL characters of a
true one: connectors like 'and then' sit between the steps), and the action of each recovered step.
"""

import argparse
import itertools
import json
import os
import re
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import numpy as np

from graph_editing.routing import tool_select

DATA = Path(__file__).resolve().parents[1] / "data"
TOL = 8
MIN_WORDS = 3
CONNECTOR = re.compile(
    r"\b(and then|and also|and|then|also|plus|but|after that|next|finally|while you are at it|as well)\b",
    re.I,
)


def gold_cuts(row):
    p = row["prompt"]
    return [p.find(s["text"]) for s in row["steps"][1:]]


def pieces_from(prompt, cuts):
    b = [0] + list(cuts) + [len(prompt)]
    return [prompt[x:y].strip(" ,;.") for x, y in zip(b, b[1:])]


def syntax_cuts(prompt):
    pieces = tool_select.split_clauses(prompt)
    cuts, at = [], 0
    for piece in pieces[1:]:
        at = prompt.find(piece[:12], at + 1)
        cuts.append(at)
    return cuts


def candidate_cuts(prompt):
    c = {m.end() for m in re.finditer(r"[,;.]\s", prompt)}
    c |= {m.start() for m in CONNECTOR.finditer(prompt)}
    c |= set(syntax_cuts(prompt))
    # a cut just before a connector and just after it are the same cut: keep the one before
    return sorted(x for x in c if 0 < x < len(prompt))


def best_split(prompt, score, lam, same=0.0, bonus=0.0):
    """score(texts) -> [(top-1 probability, label)]. Dynamic programming over the candidate cuts; the state is the
    last piece, so two neighbouring pieces with the SAME predicted action cost `same` extra (one action asked
    twice in a row is rare, a comma inside one request is common)."""
    cands = sorted(set([0] + candidate_cuts(prompt) + [len(prompt)]))
    segs, texts = {}, []
    for i, j in itertools.combinations(range(len(cands)), 2):
        t = prompt[cands[i] : cands[j]].strip(" ,;.")
        t = re.sub(r"^(and then|and also|and|then|also|plus|but)\s+", "", t, flags=re.I)
        if len(t.split()) >= MIN_WORDS:
            segs[(i, j)] = len(texts)
            texts.append(t)
    if not texts:
        return []
    sc = score(texts)
    n = len(cands)
    syn = set(syntax_cuts(prompt))
    best = {}  # (i, j) -> (value, previous piece or None)
    for (i, j), k in sorted(segs.items(), key=lambda kv: kv[0][1]):
        p, lab = sc[k]
        if i == 0:
            best[(i, j)] = (p, None)
            continue
        opts = []
        for (h, i2), (v, _) in best.items():
            if i2 == i:
                near = min([abs(cands[i] - s) for s in syn] or [99]) <= TOL
                pen = (
                    lam - (bonus if near else 0.0) + (same if sc[segs[(h, i2)]][1] == lab else 0.0)
                )
                opts.append((v + p - pen, (h, i2)))
        if opts:
            best[(i, j)] = max(opts)
    ends = [(v, key) for key, (v, _) in best.items() if key[1] == n - 1]
    if not ends:
        return []
    key = max(ends)[1]
    cuts = []
    while key is not None:
        if key[0]:
            cuts.append(cands[key[0]])
        key = best[key][1]
    return sorted(cuts)


def match(pred, gold):
    used, hit = set(), 0
    for g in gold:
        for k, p in enumerate(pred):
            if k not in used and abs(p - g) <= TOL:
                used.add(k)
                hit += 1
                break
    return hit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lam", type=float, default=0.15)
    ap.add_argument("--encoder", default=str(DATA.parent / ".cache" / "action_encoder"))
    ap.add_argument("--bonus", type=float, default=0.4)
    ap.add_argument("--same", type=float, default=0.3)
    ap.add_argument("--sweep", action="store_true", help="try several lam values")
    A = ap.parse_args()
    from sentence_transformers import SentenceTransformer
    from sklearn.linear_model import LogisticRegression

    labels = {a["id"]: a["label"] for a in json.load(open(DATA / "actions.json"))["actions"]}
    rows = [json.loads(l) for l in open(DATA / "multistep_dataset.jsonl")]
    single = [
        r for r in map(json.loads, open(DATA / "action_dataset.jsonl")) if r["split"] == "train"
    ]
    model = SentenceTransformer(A.encoder, device="cpu")
    enc = lambda t: model.encode(
        t, batch_size=64, normalize_embeddings=True, show_progress_bar=False
    )
    clf = LogisticRegression(C=10, max_iter=500, class_weight="balanced").fit(
        enc([r["prompt"] for r in single]), [labels[r["action"]] for r in single]
    )
    cache = {}

    def top1(texts):
        new = [t for t in texts if t not in cache]
        if new:
            for t, p in zip(new, clf.predict_proba(enc(new))):
                cache[t] = p
        return [(float(cache[t].max()), clf.classes_[cache[t].argmax()]) for t in texts]

    print(
        f"{len(rows)} multi-step prompts ({sum(len(r['steps']) == 2 for r in rows)} with 2 steps)"
    )

    def evaluate(name, cutter):
        tp = fp = fn = exact = acts = tot = 0
        for r in rows:
            gold, pred = gold_cuts(r), cutter(r["prompt"])
            h = match(pred, gold)
            tp, fp, fn = tp + h, fp + len(pred) - h, fn + len(gold) - h
            exact += len(pred) == len(gold)
            if len(pred) == len(gold):
                texts = pieces_from(r["prompt"], pred)
                got = clf.predict(enc(texts))
                acts += sum(g == labels[s["action"]] for g, s in zip(got, r["steps"]))
                tot += len(gold) + 1
        p, rc = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
        print(
            f"{name:22s} steps right {exact / len(rows):.3f}   boundaries P {p:.2f} R {rc:.2f} "
            f"F1 {2 * p * rc / max(p + rc, 1e-9):.2f}   actions right (when the count is right) {acts / max(tot, 1):.2f}"
        )

    evaluate("syntax (today)", syntax_cuts)
    evaluate("no split (1 step)", lambda p: [])
    grid = (
        [(l, s, b) for l in (0.7, 1.0) for s in (0.3, 0.6) for b in (0.0, 0.4, 0.8)]
        if A.sweep
        else [(A.lam, A.same, A.bonus)]
    )
    for lam, same, bonus in grid:
        evaluate(
            f"clf lam={lam} same={same} syn={bonus}",
            lambda p, lam=lam, same=same, bonus=bonus: best_split(p, top1, lam, same, bonus),
        )


if __name__ == "__main__":
    main()
