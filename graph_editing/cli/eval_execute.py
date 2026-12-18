"""Can a very small local model execute an edit, and does it leave the rest of the sentence alone?

Tasks come from OUR documents: an event of a sentence (a verb the aligner gave words to) that is made
negative or put in the future. Two ways of executing the same edit with the same model are compared:

  span   the model rewrites only the event's words (the verb and the two words before it); the rest of
         the sentence is copied (graph_editing/execute.py)
  plain  the model rewrites the whole sentence

    venv/bin/python -m graph_editing.cli.eval_execute [--tasks 60] [--models Qwen/Qwen3-0.6B Qwen/Qwen3-1.7B]

Reported per model, method and change: how often the edit shows (the cue is there: a negation word, or
"will"), how often the sentence outside the event's words is untouched (collateral = 0), the mean number
of words changed outside the allowed region, and seconds per edit. The cues are a crude check of
success: they do not tell that the new sentence is grammatical or means what was asked.
"""

import argparse
import difflib
import os
import random
import re
import time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.execute import CHANGES, event_window, plain_rewrite, rewrite_span
from graph_editing.graph import dataset

NEGATION = {
    "not",
    "n't",
    "never",
    "no",
    "cannot",
    "neither",
    "nor",
    "without",
    "didn't",
    "doesn't",
    "don't",
    "wasn't",
    "weren't",
}
FUTURE = {"will", "'ll", "won't", "going"}


def cue_count(text, change):
    words = {w.lower().strip(',.;:!?"()') for w in text.split()}
    words |= {w.lower().strip(',.;:!?"()') for w in re.findall(r"\w+n't|'ll", text.lower())}
    return len(words & (NEGATION if change == "negate" else FUTURE))


def collateral(original, edited, window):
    """Words of the original changed outside the allowed window, plus words inserted outside it."""
    before, after = original.split(), edited.split()
    allowed = set(range(window[0] - 1, window[1]))
    outside = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        None, before, after, autojunk=False
    ).get_opcodes():
        if tag == "equal":
            continue
        if tag == "insert":
            outside += 0 if window[0] - 1 <= i1 <= window[1] else j2 - j1
        else:
            outside += sum(1 for i in range(i1, i2) if i not in allowed)
    return outside


def make_tasks(count, rng):
    from graph_editing.routing.ground import nlp

    parse = nlp()
    pool = []
    for doc_id in dataset.document_ids():
        document = dataset.load_document(doc_id)
        for sentence in document.sentences:
            words = sentence.text.split()
            if not 6 <= len(words) <= 35:
                continue
            for var, attributes in sentence.attrs.items():
                first, last = sentence.align.get(var, (0, 0))
                if (
                    ":aspect" in attributes
                    and ":polarity" not in attributes
                    and first
                    and first == last
                ):
                    pool.append((sentence, var))
    rng.shuffle(pool)
    tasks = []
    for sentence, var in pool:
        token = next(
            (
                t
                for t in parse(sentence.text)
                if t.text == sentence.text.split()[sentence.align[var][0] - 1].strip(',.;:!?"()')
            ),
            None,
        )
        if token is not None and token.pos_ in ("VERB", "AUX"):
            tasks.append((sentence, var))
        if len(tasks) == count:
            break
    return tasks


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--tasks", type=int, default=60)
    parser.add_argument("--models", nargs="+", default=["Qwen/Qwen3-0.6B", "Qwen/Qwen3-1.7B"])
    parser.add_argument("--show", type=int, default=4, help="examples to print per model")
    args = parser.parse_args()
    from graph_editing.writer import QwenWriter

    tasks = make_tasks(args.tasks, random.Random(0))
    print(f"{len(tasks)} events from {len({s.sid.split('-')[0] for s, _ in tasks})} documents\n")
    for model in args.models:
        writer = QwenWriter(model)
        rows, shown = {}, 0
        for sentence, var in tasks:
            window = event_window(sentence, var)
            old = " ".join(sentence.text.split()[window[0] - 1 : window[1]])
            for change in ("negate", "future"):
                for method in ("span", "plain"):
                    started = time.time()
                    if method == "span":
                        text, report = rewrite_span(sentence, var, change, writer)
                        usable = report["ok"]
                    else:
                        text = plain_rewrite(
                            sentence,
                            sentence.text.split()[sentence.align[var][0] - 1],
                            change,
                            writer,
                        )
                        usable = bool(text)
                    seconds = time.time() - started
                    row = rows.setdefault(
                        (method, change),
                        dict(n=0, usable=0, shows=0, untouched=0, words=0, seconds=0.0),
                    )
                    row["n"] += 1
                    row["seconds"] += seconds
                    if usable:
                        row["usable"] += 1
                        row["shows"] += cue_count(text, change) > cue_count(sentence.text, change)
                        lost = collateral(sentence.text, text, window)
                        row["untouched"] += lost == 0
                        row["words"] += lost
                    if shown < args.show and method == "plain" and change == "negate":
                        shown += 1
                        print(
                            f"  [{change}] {sentence.text}\n    span : {rewrite_span(sentence, var, change, writer)[0]}\n    plain: {text}\n"
                        )
        print(f"== {model}")
        print(
            f"{'method':6} {'change':7} {'tasks':>5} {'usable':>7} {'edit shows':>11} {'rest untouched':>15} {'words changed outside':>22} {'s/edit':>7}"
        )
        for (method, change), r in sorted(rows.items()):
            usable = max(r["usable"], 1)
            print(
                f"{method:6} {change:7} {r['n']:5d} {r['usable'] / r['n']:7.2f} {r['shows'] / r['n']:11.2f} {r['untouched'] / r['n']:15.2f} {r['words'] / usable:22.2f} {r['seconds'] / r['n']:7.2f}"
            )
        print()
        del writer


if __name__ == "__main__":
    main()
