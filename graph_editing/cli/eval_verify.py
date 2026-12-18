"""Does the sentence parser read the negation back from the edited text?

For events of our documents that are made negative, the edited text is parsed and we look for the same
predicate with `:polarity -` (graph_editing/verify.py). Reported for the two ways of executing the edit
(`span`: only the event's words are rewritten; `plain`: the whole sentence is rewritten), and for two
controls that say how far the check can be trusted:

  original   the unedited sentences: the negation must NOT be found
  gold       sentences whose annotated graph already negates an event: the parser should find it

    venv/bin/python -m graph_editing.cli.eval_verify [--tasks 60] [--model Qwen/Qwen3-1.7B]
"""

import argparse
import os
import random

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.cli.eval_execute import make_tasks
from graph_editing.execute import plain_rewrite, rewrite_span
from graph_editing.graph import dataset
from graph_editing.verify import negated_predicates, negation_recovered, predicate


def gold_negations(count, rng):
    """(sentence text, predicate) where the annotated graph negates an event."""
    pool = []
    for doc_id in dataset.document_ids():
        for sentence in dataset.load_document(doc_id, align=False).sentences:
            if 6 <= len(sentence.text.split()) <= 35:
                for name in negated_predicates(sentence.graph):
                    pool.append((sentence.text, name))
    rng.shuffle(pool)
    return pool[:count]


def rate(values):
    seen = [v for v in values if v is not None]
    return f"{sum(seen) / len(seen):.2f} of {len(seen)}" if seen else "n/a"


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tasks", type=int, default=60)
    parser.add_argument("--model", default="Qwen/Qwen3-1.7B")
    parser.add_argument(
        "--show", type=int, default=6, help="edits whose negation was not read back, to print"
    )
    args = parser.parse_args()
    from graph_editing.insert import pipeline_parser
    from graph_editing.writer import QwenWriter

    rng = random.Random(0)
    tasks = make_tasks(args.tasks, rng)
    writer = QwenWriter(args.model)
    edits = []
    for sentence, var in tasks:
        concept = sentence.nodes[var]
        word = sentence.text.split()[sentence.align[var][0] - 1]
        edits.append(
            (
                concept,
                sentence.text,
                rewrite_span(sentence, var, "negate", writer)[0],
                plain_rewrite(sentence, word, "negate", writer),
            )
        )
    del writer
    parse = pipeline_parser()
    rows = {"span": [], "plain": [], "original": []}
    for concept, original, span_text, plain_text in edits:
        rows["span"].append(
            negation_recovered(span_text, concept, parse) if span_text != original else False
        )
        rows["plain"].append(
            negation_recovered(plain_text, concept, parse) if plain_text != original else False
        )
        rows["original"].append(negation_recovered(original, concept, parse))
    gold = [negation_recovered(text, name + "-00", parse) for text, name in gold_negations(40, rng)]
    print(
        f"model {args.model}, {len(tasks)} events made negative, read back by the sentence parser\n"
    )
    for name in ("span", "plain"):
        print(f"{name:9} the negation is read back in {rate(rows[name])} edits")
    print(
        f"{'original':9} the negation is found in {rate(rows['original'])} unedited sentences (should be near 0)"
    )
    print(
        f"{'gold':9} the parser finds a negation that the annotation has in {rate(gold)} sentences (the check's own recall)"
    )


if __name__ == "__main__":
    main()
