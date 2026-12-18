"""Tool classifier before and after the generated phrasings.

    venv/bin/python -m graph_editing.cli.eval_classifier

Three measures, each with and without data/generated_exemplars.jsonl:
  heldout   generated phrasings of documents the classifier never saw (add_subgraph / insert_sentence);
            written by the same small model as the training ones, so it is the EASY test
  real      data/eval_prompts.jsonl, run through the classifier alone: must not get worse
  mine      prompts written by hand for this check (statements and requests in the user's style)
"""

import json
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.graph import dataset
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.tool_select import ToolSelector

DATA = Path(__file__).resolve().parents[1] / "data"
MINE = [
    ("And in Italy im going to dolomites", {"add_subgraph", "insert_sentence"}),
    ("And in Italy we will also visit Rome", {"add_subgraph", "insert_sentence"}),
    (
        "I am excited because next week we are going to see genetic algorithms",
        {"insert_sentence", "add_subgraph"},
    ),
    ("The professor was present", {"insert_sentence", "add_subgraph", "assert_claim"}),
    (
        "can you add that im excited because next week we are going to see genetic algorithms",
        {"insert_sentence", "add_subgraph"},
    ),
    ("Replace Mousepox with smallpox", {"change_name", "replace_subgraph"}),
    ("Remove the part about the slides", {"remove_subgraph"}),
    ("Make the second sentence negative", {"set_polarity"}),
]


def accuracy(selector, rows, accept):
    top1 = top3 = 0
    for text, good in rows:
        ranked = [t for t, _ in selector.rank(text)]
        top1 += ranked[0] in good
        top3 += any(t in good for t in ranked[:3])
    n = len(rows)
    return round(top1 / n, 3), round(top3 / n, 3)


def leave_one_style_out(index, per_tool=30, seed=0):
    """Train without one style of generated phrasing and test on it: does a phrasing unlike the training ones work?"""
    import random

    import numpy as np
    from sklearn.linear_model import LogisticRegression

    embed = lambda texts: index._embedder().encode(
        texts, batch_size=64, normalize_embeddings=True, convert_to_numpy=True
    )
    base = [json.loads(l) for l in open(DATA / "tool_exemplars.jsonl")]
    gen = [
        json.loads(l)
        for f in ("generated_exemplars", "generated_heldout")
        for l in open(DATA / f"{f}.jsonl")
    ]
    tools = sorted({r["tool"] for r in base})
    base_x, gen_x = embed([r["text"] for r in base]), embed([r["text"] for r in gen])
    for left in sorted({r["style"] for r in gen}):
        rng, keep = random.Random(seed), []
        for tool in ("add_subgraph", "insert_sentence"):
            ids = [i for i, r in enumerate(gen) if r["style"] != left and r["tool"] == tool]
            rng.shuffle(ids)
            keep += ids[:per_tool]
        x = np.vstack([base_x, gen_x[keep]])
        y = [tools.index(r["tool"]) for r in base] + [tools.index(gen[i]["tool"]) for i in keep]
        clf = LogisticRegression(C=10, max_iter=3000, class_weight="balanced").fit(x, y)
        test = [i for i, r in enumerate(gen) if r["style"] == left]
        pred = [tools[clf.classes_[j]] for j in clf.predict_proba(gen_x[test]).argmax(1)]
        exact = sum(p == gen[i]["tool"] for p, i in zip(pred, test)) / len(test)
        print(f"left out: {left[:50]:50s} n={len(test):3d} exact tool {exact:.2f}")


def main():
    import sys

    if "--leave-style-out" in sys.argv:
        index = GraphIndex([dataset.load_document(dataset.document_ids()[0])])
        return leave_one_style_out(index)
    first = dataset.document_ids()[0]
    index = GraphIndex([dataset.load_document(first)])
    held = [json.loads(l) for l in open(DATA / "generated_heldout.jsonl")]
    held_rows = [(r["text"], {r["tool"]}) for r in held]
    real = [json.loads(l) for l in open(DATA / "eval_prompts.jsonl")]
    real_rows = [(r["prompt"], set(r["tools"])) for r in real]
    for name, generated in (("before", False), ("after", 30)):
        selector = ToolSelector(index, generated=generated)
        print(
            name,
            "| examples",
            len(selector.labels),
            "| heldout (top1, top3)",
            accuracy(selector, held_rows, None),
            "| real 40",
            accuracy(selector, real_rows, None),
            "| mine",
            accuracy(selector, MINE, None),
        )
        for text, good in MINE[:5]:
            print("   ", [(t, round(p, 2)) for t, p in selector.rank(text)[:2]], "|", text[:60])


if __name__ == "__main__":
    main()
