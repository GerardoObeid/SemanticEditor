"""Put our parser's graph next to the release gold graph for the same sentences.

    venv/bin/python -m evaluation.shared_task.compare_with_release [--n 5] [--min-words 8] [--max-words 14]

Sentences come from the English test of the 2026 UMR shared task (evaluation/shared_task/ref/en_gold.umr, not
uploaded: see evaluation/README.md). For each one it prints the text, the release gold graph, our
parser's graph, and the Smatch between them.

How to read it: Smatch against another team's gold mixes real errors with differences of
convention (which role names a participant, whether `now` is :temporal or :manner, which sense a
verb gets). It says how far apart two graphs are, not which one is right. A person has to look at
the differences."""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

GOLD = ROOT / "evaluation/shared_task/ref/en_gold.umr"


def read_gold(path):
    """[(text, graph)] of every sentence of a UMR file."""
    text = Path(path).read_text()
    if not text.startswith("#" * 80):
        text = "#" * 80 + "\n" + text
    pairs = []
    for block in re.split(r"(?m)^#{80}\n", text)[1:]:
        words = re.search(r"(?m)^Words:\s*(.*)$", block)
        graph = re.search(r"# sentence level graph:\n(.*?)(?:\n\s*\n|\Z)", block, re.S)
        if words and graph:
            pairs.append((" ".join(words.group(1).split()), graph.group(1)))
    return pairs


def pick(pairs, n, min_words, max_words, max_nodes=9):
    """The n shortest graphs among sentences with min_words to max_words words."""
    chosen = [
        (graph, text)
        for text, graph in pairs
        if min_words <= len(text.split()) <= max_words and graph.count("/") <= max_nodes
    ]
    chosen.sort(key=lambda pair: len(pair[0]))
    return [(text, graph) for graph, text in chosen[:n]]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--min-words", type=int, default=8)
    ap.add_argument("--max-words", type=int, default=14)
    args = ap.parse_args()

    from pipeline import Pipeline
    from umr_training import metrics
    from umr_training.graphs import canonicalize

    pairs = pick(read_gold(GOLD), args.n, args.min_words, args.max_words)
    parser = Pipeline(doclevel=False).sentence_parser
    ours = parser.parse([text for text, _ in pairs])
    for (text, gold), result in zip(pairs, ours):
        graph = result["graph"]
        pred = [canonicalize(graph)] if graph else [None]
        smatch = metrics.smatch_corpus(pred, [canonicalize(gold)])["f1"]
        print(f"TEXT: {text}")
        print(f"SMATCH against the release gold: {smatch:.2f}")
        print(f"RELEASE GOLD:\n{gold}")
        print(f"OUR PARSER:\n{graph or '(no valid graph)'}")
        print("=" * 70)


if __name__ == "__main__":
    main()
