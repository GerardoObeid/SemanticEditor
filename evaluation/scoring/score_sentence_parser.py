"""Score a sentence parser on the same sets, plain and with role-agnostic Smatch.

    # 1. write the input files (text and gold of each set) once
    venv/bin/python -m evaluation.scoring.score_sentence_parser make-inputs --out runs/eval_sets
    # 2. parse a set with an adapter (from training/)
    python -m sentence_parser.predict --adapter ADAPTER --input runs/eval_sets/v2_test.jsonl --out runs/NAME/v2_test
    # 3. score it
    venv/bin/python -m evaluation.scoring.score_sentence_parser score --parsed runs/NAME/v2_test/parsed.jsonl \\
        --gold runs/eval_sets/v2_test.jsonl [--release]

Sets:
  frozen170     the 170 test sentences of the first 40 documents with their FROZEN graphs
                (dataset/data/frozen_40_v0/ours_test.jsonl; the earlier runs were scored on these)
  v2_test       the 311 test sentences of the v2 data (trainsets/sentence/ours_test.jsonl; the rows
                have `subset` = test_frozen or test_extra, scored apart)
  release60     60 sentences of the shared-task English test with the release gold
                (evaluation/shared_task/ref/release_sample60.json, not uploaded). Use --release: it drops :wiki
                and writes :poss as :possessor on both sides. The release conventions that differ
                from ours (:actor/:theme, say-91 with :quote) are NOT converted.

Role-agnostic Smatch writes every participant relation (:ARG0-:ARG9, :actor, :theme, :undergoer,
:experiencer, :stimulus, :goal, :recipient and the -of inverses) as one label in both graphs
(guidelines section 10), so a different choice of participant role does not cost anything. Smatch
itself is `training/umr_training/metrics.py` (colons inside quoted values are protected, duplicated
variables are renamed; a graph it still cannot read counts as 0 and is reported)."""

import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training"))

from umr_training import jsonl, metrics  # noqa: E402


def read_rows(path):
    path = Path(path)
    if path.suffix == ".json":
        return json.loads(path.read_text())
    return jsonl.read(path)


def input_row(uid, doc_id, text, gold, subset=""):
    row = {"uid": uid, "doc_id": doc_id, "text": text, "gold": gold}
    if subset:
        row["subset"] = subset
    return row


def make_inputs(out):
    out = Path(out)
    frozen = jsonl.read(ROOT / "dataset/data/frozen_40_v0/ours_test.jsonl")
    sets = {
        "frozen170": [input_row(r["uid"], r["doc_id"], r["text_raw"], r["graph"]) for r in frozen],
        "v2_test": [
            input_row(r["uid"], r["doc_id"], r["text_raw"], r["graph"], r.get("subset", ""))
            for r in jsonl.read(ROOT / "trainsets/sentence/ours_test.jsonl")
        ],
        "release60": [
            input_row(r["uid"], "release", r["text"], r["gold"])
            for r in read_rows(ROOT / "evaluation/shared_task/ref/release_sample60.json")
        ],
    }
    for name, rows in sets.items():
        jsonl.write(out / f"{name}.jsonl", rows)
        print(f"{name}: {len(rows)} sentences -> {out / (name + '.jsonl')}")


def score_rows(rows, parsed, release):
    """{"plain": {...}, "role_agnostic": {...}} of the rows (gold) against parsed[uid]."""
    preds = [(parsed.get(r["uid"]) or {}).get("graph") for r in rows]
    golds = [r["gold"] for r in rows]
    return {
        "n": len(rows),
        "no_graph": sum(p is None for p in preds),
        "plain": metrics.smatch_corpus(preds, golds, release=release),
        "role_agnostic": metrics.smatch_corpus(preds, golds, release=release, agnostic=True),
    }


def show(label, res):
    plain, agnostic = res["plain"], res["role_agnostic"]
    print(
        f"{label:14} n {res['n']:4} no graph {res['no_graph']:3} | plain F1 {plain['f1']:.4f} "
        f"(P {plain['p']:.3f} R {plain['r']:.3f}) | role-agnostic F1 {agnostic['f1']:.4f} "
        f"| unscored {plain['unscored']}, unreadable predictions {plain['unreadable_predictions']}"
    )


def score(parsed_path, gold_path, release, out):
    parsed = {r["uid"]: r for r in jsonl.read(parsed_path)}
    rows = read_rows(gold_path)
    groups = collections.OrderedDict([("all", rows)])
    for subset in sorted({r["subset"] for r in rows if r.get("subset")}):
        groups[subset] = [r for r in rows if r.get("subset") == subset]
    results = {name: score_rows(group, parsed, release) for name, group in groups.items()}
    for name, res in results.items():
        show(name, res)
    if out:
        Path(out).write_text(json.dumps(results, indent=1))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    make = sub.add_parser("make-inputs")
    make.add_argument("--out", required=True)
    run = sub.add_parser("score")
    run.add_argument("--parsed", required=True, help="parsed.jsonl of sentence_parser.predict")
    run.add_argument("--gold", required=True, help="an input file of make-inputs")
    run.add_argument("--release", action="store_true", help="drop :wiki, :poss -> :possessor")
    run.add_argument("--out", default="", help="also write the numbers as json")
    args = ap.parse_args(argv)
    if args.command == "make-inputs":
        make_inputs(args.out)
    else:
        score(args.parsed, args.gold, args.release, args.out)


if __name__ == "__main__":
    main()
