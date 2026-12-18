"""Score the document-level model against trivial baselines on the same samples, so an F1 can be
read: is it better than a guess that needs no model?

    venv/bin/python -m evaluation.scoring.eval_baselines --data trainsets/doclevel [--pred PREDICTIONS] [--set test]

Baselines (they use only the node list of the prompt, never the gold links):
  modal-majority : every EVENT node of the sentence gets `modal author full-affirmative`
  temporal-chain : every EVENT node after the first of its sentence gets `temporal <node> overlap
                   <first event of the sentence>`
  coref, same_event, relation : nothing
Scoring as in the trainer: a link is the line text without the `| cue`; per type and over all links.
"""

import argparse
import collections
import json
from pathlib import Path


def read_rows(data_dir, split):
    with open(Path(data_dir) / f"{split}.jsonl") as f:
        return [json.loads(line) for line in f]


def links(text):
    """The set of link lines of an answer (without the cue after `|`)."""
    return {
        " ".join(line.split("|")[0].split())
        for line in (text or "").splitlines()
        if line.strip() and line.strip() != "none"
    }


def events_of_this_sentence(prompt):
    block = prompt.split("Nodes of this sentence:")[-1].split("Links whose newer end")[0]
    events = []
    for line in block.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == "EVENT":
            events.append(parts[0])
    return events


def baseline_links(row):
    events = events_of_this_sentence(row["prompt"])
    found = {f"modal author full-affirmative {e}" for e in events}
    found |= {f"temporal {e} overlap {events[0]}" for e in events[1:]}
    return found


def score(pairs):
    """{link type or ALL: (gold links, precision, recall, F1)} for pairs of (gold set, predicted set)."""
    tp, fp, fn = collections.Counter(), collections.Counter(), collections.Counter()
    for gold, pred in pairs:
        for link in gold & pred:
            tp[link.split()[0]] += 1
            tp["ALL"] += 1
        for link in pred - gold:
            fp[link.split()[0]] += 1
            fp["ALL"] += 1
        for link in gold - pred:
            fn[link.split()[0]] += 1
            fn["ALL"] += 1
    result = {}
    for kind in sorted(set(tp) | set(fp) | set(fn), key=lambda k: (k == "ALL", k)):
        p = tp[kind] / max(tp[kind] + fp[kind], 1)
        r = tp[kind] / max(tp[kind] + fn[kind], 1)
        f1 = 2 * p * r / max(p + r, 1e-9)
        result[kind] = (tp[kind] + fn[kind], round(p, 3), round(r, 3), round(f1, 3))
    return result


def baseline_scores(rows):
    return score([(links(r["completion"]), baseline_links(r)) for r in rows])


def model_scores(rows, predictions_path, split):
    predicted = {}
    with open(predictions_path) as f:
        for line in f:
            p = json.loads(line)
            if p.get("set", split) == split:
                predicted[(p["doc_id"], p["sent"])] = p
    pairs = [
        (links(r["completion"]), links(predicted[(r["doc_id"], r["sent"])]["prediction"]))
        for r in rows
        if (r["doc_id"], r["sent"]) in predicted
    ]
    return score(pairs)


def print_table(results, split, n_samples):
    kinds = sorted({k for v in results.values() for k in v}, key=lambda k: (k == "ALL", k))
    print(f"{split}: {n_samples} samples. per link type: gold links | precision recall F1")
    for kind in kinds:
        cells = []
        for name, values in results.items():
            if kind in values:
                gold, p, r, f1 = values[kind]
                cells.append(f" | {name:20s} {gold:4d} | {p:.3f} {r:.3f} {f1:.3f}")
            else:
                cells.append(f" | {name:20s}  -")
        print(f"{kind:11s}" + "".join(cells))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--pred", default="")
    ap.add_argument("--set", default="test")
    args = ap.parse_args()
    rows = read_rows(args.data, args.set)
    results = {"baseline (no model)": baseline_scores(rows)}
    if args.pred:
        results["model"] = model_scores(rows, args.pred, args.set)
    print_table(results, args.set, len(rows))


if __name__ == "__main__":
    main()
