"""Windows of consecutive sentences of one document: prompts, answers, windowing.

Prompt:  "Sentences:\n[1] <text>\n[2] <text>\n...\nGraphs:\n"
Answer:  "[1] <canonical one-line graph>\n[2] <graph>\n...<end token>"
Every graph is written exactly as in the sentence parser (own variables a, b, c, ...), so the
sentence scores of the two models are comparable."""

import random
import re
from collections import OrderedDict

from umr_training.graphs import canonicalize

MARKER = re.compile(r"(?m)^\[(\d+)\] ")


def prompt_for(texts):
    lines = "".join(f"[{i}] {t}\n" for i, t in enumerate(texts, 1))
    return f"Sentences:\n{lines}Graphs:\n"


def answer_for(graphs):
    return "\n".join(f"[{i}] {g}" for i, g in enumerate(graphs, 1))


def split_answer(text, n):
    """The n graph strings (None when a number is missing) of a generated answer."""
    marks = list(MARKER.finditer(text))
    found = {}
    for k, m in enumerate(marks):
        end = marks[k + 1].start() if k + 1 < len(marks) else len(text)
        found.setdefault(int(m.group(1)), text[m.end() : end].strip())
    return [found.get(i) or None for i in range(1, n + 1)]


def by_document(rows):
    """{doc_id: rows in file order}."""
    docs = OrderedDict()
    for row in rows:
        docs.setdefault(row["uid"].rsplit("-", 1)[0], []).append(row)
    return docs


def chunk(rows, rng, low, high):
    """Consecutive pieces of one document, each with a size drawn from [low, high] (rng) or fixed
    to `high` when rng is None."""
    out, i = [], 0
    while i < len(rows):
        size = rng.randint(low, high) if rng else high
        out.append(rows[i : i + size])
        i += size
    return out


def window_example(piece, tok):
    graphs = [canonicalize(r["graph"]) for r in piece]
    prompt = tok(prompt_for([r["text_raw"] for r in piece]), add_special_tokens=False)["input_ids"]
    answer = tok(answer_for(graphs), add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
    return {
        "uid": piece[0]["uid"],
        "uids": [r["uid"] for r in piece],
        "texts": [r["text_raw"] for r in piece],
        "text": "\n".join(r["text_raw"] for r in piece),
        "golds": graphs,
        "gold": "\n".join(graphs),
        "prompt": prompt,
        "completion": answer,
    }


def build(rows, tok, max_len, train, low=4, high=8, seed=0):
    """(examples, stats). Training windows have random sizes in [low, high] and the ones longer than
    max_len are split in halves until they fit; evaluation windows have `high` sentences (the last
    one of a document can be shorter) and are never dropped."""
    rng = random.Random(seed) if train else None
    examples, longest, splits = [], 0, 0
    for doc in by_document(rows).values():
        pending = chunk(doc, rng, low, high)
        while pending:
            piece = pending.pop(0)
            ex = window_example(piece, tok)
            size = len(ex["prompt"]) + len(ex["completion"])
            if train and size > max_len and len(piece) > 1:
                half = len(piece) // 2
                pending[:0] = [piece[:half], piece[half:]]
                splits += 1
                continue
            longest = max(longest, size)
            examples.append(ex)
    stats = {
        "sentences": len(rows),
        "windows": len(examples),
        "split_for_length": splits,
        "longest_tokens": longest,
        "mean_sentences": round(len(rows) / max(len(examples), 1), 2),
    }
    return examples, stats
