"""Training data: read the splits, build prompts and answers, drop examples that are too long, make
batches.

Prompt:  "Sentence: <text>\nGraph:\n"   (the loss is not computed on the prompt)
Answer:  "<canonical one-line PENMAN><end token>"   (variables renamed a, b, c, ...)"""

import random
from pathlib import Path

import torch

from umr_training import jsonl
from umr_training.graphs import canonicalize

TEST_FILES = ("ours_test.jsonl", "test.jsonl")


def prompt_for(text):
    """The text the model is given for one sentence."""
    return f"Sentence: {text}\nGraph:\n"


def prompt_examples(tok, texts):
    """Examples (prompt ids only) for sentences to parse, as `decoding.generate` takes them."""
    return [{"prompt": tok(prompt_for(t), add_special_tokens=False)["input_ids"]} for t in texts]


def read_split(data_dir, name, limit=0):
    """Rows of `<data_dir>/<name>.jsonl` (the first `limit` when limit > 0)."""
    rows = jsonl.read(Path(data_dir) / f"{name}.jsonl")
    return rows[:limit] if limit else rows


def read_test(data_dir, limit=0):
    """Rows of the test split (ours_test.jsonl, or test.jsonl when that is the name used)."""
    for name in TEST_FILES:
        if (Path(data_dir) / name).exists():
            return read_split(data_dir, name[:-6], limit)
    raise FileNotFoundError(f"no {' or '.join(TEST_FILES)} in {data_dir}")


def build(rows, tok, max_len, train):
    """(examples, stats). An example holds token ids of the prompt and of the answer (with the end
    token). With train=True, examples longer than max_len are dropped and counted."""
    examples, dropped, longest = [], 0, 0
    for row in rows:
        prompt = tok(prompt_for(row["text_raw"]), add_special_tokens=False)["input_ids"]
        gold = canonicalize(row["graph"])
        answer = tok(gold, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
        longest = max(longest, len(prompt) + len(answer))
        if train and len(prompt) + len(answer) > max_len:
            dropped += 1
            continue
        examples.append(
            {
                "uid": row["uid"],
                "text": row["text_raw"],
                "prompt": prompt,
                "completion": answer,
                "gold": gold,
            }
        )
    stats = {
        "n": len(rows),
        "kept": len(examples),
        "dropped_too_long": dropped,
        "longest_tokens": longest,
    }
    return examples, stats


def length(example):
    return len(example["prompt"]) + len(example["completion"])


def batches(examples, batch_size, rng):
    """Lists of example indices. Shuffled, then sorted by length inside groups of 8 batches (so a
    batch holds similar lengths), then the batches are shuffled."""
    idx = list(range(len(examples)))
    rng.shuffle(idx)
    group = batch_size * 8
    pools = [
        sorted(idx[i : i + group], key=lambda j: length(examples[j]))
        for i in range(0, len(idx), group)
    ]
    idx = [j for pool in pools for j in pool]
    chunks = [idx[i : i + batch_size] for i in range(0, len(idx), batch_size)]
    rng.shuffle(chunks)
    return chunks


def epoch_batches(examples, batch_size, seed, epoch):
    """The batches of one epoch. The order depends only on (seed, epoch), so a resumed run repeats
    the order it would have had."""
    return batches(examples, batch_size, random.Random(seed * 1000 + epoch))


def collate(items, pad_id):
    """(ids, attention mask, labels) of a batch, right padded. Labels are -100 on the prompt and on
    the padding. The length is rounded up to a multiple of 32 so there are few distinct shapes (the
    MPS allocator keeps one buffer per shape)."""
    longest = max(length(e) for e in items)
    longest = -(-longest // 32) * 32
    ids = torch.full((len(items), longest), pad_id)
    labels = torch.full((len(items), longest), -100)
    mask = torch.zeros((len(items), longest), dtype=torch.long)
    for k, e in enumerate(items):
        seq = e["prompt"] + e["completion"]
        ids[k, : len(seq)] = torch.tensor(seq)
        mask[k, : len(seq)] = 1
        labels[k, len(e["prompt"]) : len(seq)] = torch.tensor(e["completion"])
    return ids, mask, labels
