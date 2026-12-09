"""Reading the document-level samples, turning them into token ids, batching, and scoring links.

A sample is {"doc_id", "sent", "prompt", "completion"}. The completion is one link per line (or
"none"). The loss is computed on the completion only: the prompt part of the labels is -100."""

import collections
from pathlib import Path

import torch

from umr_training import jsonl

IGNORE = -100


def load_splits(data_dir, smoke=False):
    """(train, dev, test). The test file is optional. smoke keeps 8 train, 2 dev and 2 test rows."""
    data_dir = Path(data_dir)
    train = jsonl.read(data_dir / "train.jsonl")
    dev = jsonl.read(data_dir / "dev.jsonl")
    test_path = data_dir / "test.jsonl"
    test = jsonl.read(test_path) if test_path.exists() else []
    if smoke:
        return train[:8], dev[:2], test[:2]
    return train, dev, test


def encode(tokenizer, row, max_len):
    """(ids, labels) of prompt + completion + end token, cut to the last max_len tokens."""
    prompt = tokenizer(row["prompt"], add_special_tokens=False)["input_ids"]
    answer_text = row["completion"] + tokenizer.eos_token
    answer = tokenizer(answer_text, add_special_tokens=False)["input_ids"]
    ids = (prompt + answer)[-max_len:]
    labels = ([IGNORE] * len(prompt) + answer)[-max_len:]
    return ids, labels


def collate(items, pad_id, device):
    """Right-pad a list of (ids, labels) into (ids, labels, attention mask) tensors on `device`."""
    longest = max(len(ids) for ids, _ in items)
    ids = [i + [pad_id] * (longest - len(i)) for i, _ in items]
    labels = [lab + [IGNORE] * (longest - len(lab)) for _, lab in items]
    mask = [[1] * len(i) + [0] * (longest - len(i)) for i, _ in items]
    return tuple(torch.tensor(x).to(device) for x in (ids, labels, mask))


def prompt_ids(tokenizer, row, max_len, device):
    """The prompt as a (1, n) tensor, cut to its last max_len tokens."""
    ids = tokenizer(row["prompt"], add_special_tokens=False, return_tensors="pt")["input_ids"]
    return ids[:, -max_len:].to(device)


def links(text):
    """The set of link lines of an answer. A relation's cue text (after '|') is not compared."""
    found = set()
    for line in (text or "").splitlines():
        line = line.strip()
        if line and line != "none":
            found.add(" ".join(line.split("|")[0].split()))
    return found


def _scores(correct, predicted, gold):
    precision = correct / predicted if predicted else 0.0
    recall = correct / gold if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "gold": gold,
        "predicted": predicted,
        "correct": correct,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
    }


def link_scores(predictions):
    """Precision, recall and F1 of the exact link lines, per link type and over all (key ALL)."""
    gold_n = collections.Counter()
    pred_n = collections.Counter()
    ok_n = collections.Counter()
    for item in predictions:
        gold, pred = links(item["gold"]), links(item["prediction"])
        gold_n.update(line.split()[0] for line in gold)
        pred_n.update(line.split()[0] for line in pred)
        ok_n.update(line.split()[0] for line in gold & pred)
    result = {t: _scores(ok_n[t], pred_n[t], gold_n[t]) for t in sorted(set(gold_n) | set(pred_n))}
    result["ALL"] = _scores(sum(ok_n.values()), sum(pred_n.values()), sum(gold_n.values()))
    return result
