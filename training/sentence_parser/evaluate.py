"""Score a predictions file against the FROZEN original test graphs
(dataset/data/frozen_40_v0/ours_test.jsonl), so the number is comparable with the 0.717 of the
first run, and against the v1 test graphs (a few of them were fixed since).

    python -m sentence_parser.evaluate RUN/predictions.jsonl [--baseline OTHER/predictions.jsonl]

A predictions file has one JSON object per line with `uid` and `constrained` (the graph). Both
sides are put in canonical form (variables a, b, c, ...); a prediction that is missing or that
Smatch cannot read is scored as the empty graph "(a / thing)". Smatch is micro F1 over the
sentences, seeded per sentence so the number is the same every time."""

import argparse
from pathlib import Path

from umr_training import jsonl, metrics
from umr_training.graphs import canonicalize

ROOT = Path(__file__).resolve().parents[2]
FROZEN = ROOT / "dataset/data/frozen_40_v0/ours_test.jsonl"
V1 = ROOT / "dataset/data/v1/old40/ours_test.jsonl"
EMPTY = "(a / thing)"
NOISE_NOTE = (
    "noise: 170 sentences, one seed: differences of 1-2 points are noise. "
    "Reference run (first parser): 0.717 vs the frozen test."
)


def read_graphs(path, field="graph"):
    """{uid: graph} of a jsonl file."""
    return {r["uid"]: r.get(field) or "" for r in jsonl.read(path)}


def canonical_or_empty(graph):
    """The canonical form of a graph; EMPTY when there is no graph or it cannot be read."""
    try:
        return canonicalize(graph) if graph else EMPTY
    except Exception:
        return EMPTY


def readable(pred, gold):
    """False when Smatch cannot score this pair."""
    return metrics.smatch_corpus([pred], [gold])["unscored"] == 0


def score(preds, gold):
    """(Smatch F1, number of sentences, number of invalid graphs) of {uid: graph} against {uid: gold}."""
    uids = [u for u in gold if u in preds]
    if not uids:
        return 0.0, 0, 0
    pairs = [(canonical_or_empty(preds[u]), canonicalize(gold[u])) for u in uids]
    invalid = sum(1 for u in uids if not preds[u])
    if metrics.smatch_corpus(*zip(*pairs))["unscored"]:
        for i, (pred, ref) in enumerate(pairs):
            if not readable(pred, ref):
                pairs[i] = (EMPTY, ref)
                invalid += 1
    result = metrics.smatch_corpus(*zip(*pairs))
    return result["f1"], len(uids), invalid


def differing(frozen, v1):
    """Number of sentences whose graph differs between two gold files (ignoring white space)."""
    return sum(1 for u in frozen if " ".join(frozen[u].split()) != " ".join(v1[u].split()))


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("predictions", help="jsonl with uid and constrained")
    ap.add_argument("--baseline", default="", help="a second predictions file to score too")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    frozen, v1 = read_graphs(FROZEN), read_graphs(V1)
    print(
        f"frozen test: {len(frozen)} sentences; v1 test graphs differ from the frozen ones in "
        f"{differing(frozen, v1)}"
    )
    runs = [("this run", args.predictions)] + ([("baseline", args.baseline)] * bool(args.baseline))
    for name, path in runs:
        preds = read_graphs(path, "constrained")
        on_frozen, n, invalid = score(preds, frozen)
        on_v1, _, _ = score(preds, v1)
        print(
            f"{name}: Smatch vs FROZEN test {on_frozen:.4f} | vs v1 test {on_v1:.4f} | "
            f"sentences {n} | invalid graphs {invalid}"
        )
    print(NOISE_NOTE)


if __name__ == "__main__":
    main()
