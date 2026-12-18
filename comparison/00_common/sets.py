"""The test sets, training pools and datasets of the comparison, read once and in one place.

Every row is a dict with at least uid, doc_id, text, graph. Nothing here parses or scores anything.

    T-ours      v2 test, 311 sentences of 18 documents (frozen 180 + extra 131)
    T-release   release gold test, 61 sentences of 30 documents
"""

import json

from config import ROOT


def _jsonl(path):
    with open(ROOT / path) as f:
        return [json.loads(line) for line in f]


def t_ours():
    return _jsonl("trainsets/sentence/ours_test.jsonl")


def t_release():
    return _jsonl("umr_curated/data/test.jsonl")


def release_dev():
    return _jsonl("umr_curated/data/dev.jsonl")


def ours_train():
    return _jsonl("trainsets/sentence/train.jsonl")


def ours_dev():
    return _jsonl("trainsets/sentence/dev.jsonl")


def release_train():
    """1,789 sentences: 287 gold + 1,502 silver (auto-converted from AMR); see the `tier` field."""
    return _jsonl("umr_curated/data/train.jsonl")


def v1_all():
    return _jsonl("dataset/data/v1/clean_docs.jsonl")


def v2_all():
    return _jsonl("dataset/data/v2/sentences.jsonl")


def release_gold_all():
    """Every deduplicated release gold sentence (cache written by evaluation/tgf/full.py's reader)."""
    with open(ROOT / "evaluation/shared_task/ref/release_gold_sentences.json") as f:
        return json.load(f)


def documents(rows):
    return sorted({r["doc_id"] for r in rows})
