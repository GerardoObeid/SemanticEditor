"""Does reading the prompt from its graph find the right content, whatever the wording?

Prompts are generated from OUR documents with different wordings; each is parsed by the project's sentence
parser (slow: seconds per prompt) and read with `graph_editing/intent.py`. The truth is exact: the content a
prompt names is a phrase of a document, the node(s) that express it are known from the graph and the alignment.

  remove    "Remove 'P'." / "Delete the part that says P." / "Take out P." ...
  replace   "Replace 'P' with 'Q'." / "Change 'P' to 'Q'." / "Instead of 'P' write 'Q'." ...

    venv/bin/python -m graph_editing.cli.eval_intent [--tasks 40]

Reported: how often the content is found in the right sentence and at the right node, and, for a
replacement, how often the new graph and the new words are the prompt's. The tool is the structure's for a
replacement (two contents) and the oracle's for a removal, so that the classifier is not part of this number.
"""

import argparse
import os
import random

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing import intent
from graph_editing.graph import dataset
from graph_editing.graph.doc_graph import lemma

REMOVE = [
    "Remove '{p}'.",
    "Delete the part that says {p}.",
    "Take out {p}.",
    "Please get rid of '{p}'.",
    "Drop the words '{p}'.",
]
REPLACE = [
    "Replace '{p}' with '{q}'.",
    "Change '{p}' to '{q}'.",
    "Instead of '{p}' write '{q}'.",
    "Swap '{p}' for '{q}'.",
    "Substitute '{q}' for '{p}'.",
]
SKIP = {"name", "person", "thing", "and", "or", "but-91"}


def phrases(document, rng, count):
    """[(sentence, node, words)]: a node whose phrase (its subtree in the sentence) is 2 to 6 words long."""
    pool = []
    for sentence in document.sentences:
        for var, concept in sentence.nodes.items():
            if concept in SKIP or sentence.names.get(var) or var in sentence.roots:
                continue
            inner, outer = intent.subtree(sentence, var)
            if len(inner - outer) > 4 or not sentence.align.get(var, (0, 0))[0]:
                continue
            span = intent.constituent(sentence, inner - outer, lemma(concept))
            if span and 2 <= span[1] - span[0] + 1 <= 6:
                words = sentence.text.split()[span[0] - 1 : span[1]]
                if words[0][0].isalpha() and words[-1].strip(".,;:!?").isalpha():
                    pool.append((sentence, var, span, " ".join(words).strip(".,;:!?")))
    rng.shuffle(pool)
    return pool[:count]


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tasks", type=int, default=40)
    parser.add_argument("--show", type=int, default=6)
    args = parser.parse_args()
    from graph_editing.insert import pipeline_parser

    rng = random.Random(0)
    documents = [dataset.load_document(d) for d in rng.sample(dataset.document_ids(), 30)]
    pool = [p for d in documents for p in phrases(d, rng, 3)]
    rng.shuffle(pool)
    parse = pipeline_parser()
    rows = {"remove": [0, 0, 0], "replace": [0, 0, 0, 0]}
    failures = []
    for number, (sentence, var, span, words) in enumerate(pool[: args.tasks]):
        document = next(d for d in documents if sentence in d.sentences)
        truth = set(intent.subtree(sentence, var)[0])
        kind = "remove" if number % 2 == 0 else "replace"
        if kind == "remove":
            prompt = REMOVE[number % len(REMOVE)].format(p=words)
        else:
            other = next((p for p in pool if p[0] is not sentence and p[3] != words), None)
            prompt = REPLACE[number % len(REPLACE)].format(p=words, q=other[3])
        graph = parse(prompt)
        row = rows[kind]
        row[0] += 1
        if not graph:
            failures.append((prompt, "the parser gave no graph"))
            continue
        read = intent.read(prompt, graph)
        tool = (
            "replace_subgraph"
            if kind == "replace" and len(read.arguments) >= 2
            else ("remove_subgraph" if kind == "remove" else "")
        )
        if kind == "replace" and len(read.arguments) < 2:
            failures.append(
                (prompt, f"the graph has {len(read.arguments)} content arguments, not 2")
            )
            continue
        plan = intent.plan(document, read, tool) if read.imperative else []
        if not plan:
            failures.append(
                (prompt, f"imperative={read.imperative}, nothing found; root {read.predicate}")
            )
            continue
        item = plan[0]
        right_place = item["index"] == sentence.idx and item["node"] in truth
        row[1] += right_place
        if not right_place:
            failures.append(
                (prompt, f"found {item['old']!r} in sentence {item['index'] + 1}, wanted {words!r}")
            )
        if kind == "replace" and right_place:
            row[2] += item["new"] == other[3]
            row[3] += "replace_subgraph" == item["op"]["tool"]
    print(
        f"{len(pool[: args.tasks])} prompts generated from {len(documents)} documents, parsed by the sentence parser\n"
    )
    r = rows["remove"]
    print(f"remove  prompts {r[0]:3} | content found at the right node {r[1] / max(r[0], 1):.2f}")
    r = rows["replace"]
    print(
        f"replace prompts {r[0]:3} | content found at the right node {r[1] / max(r[0], 1):.2f} | new words equal the prompt's {r[2] / max(r[0], 1):.2f}"
    )
    print("\nfirst failures:")
    for prompt, why in failures[: args.show]:
        print(f"  {prompt}\n      {why}")


if __name__ == "__main__":
    main()
