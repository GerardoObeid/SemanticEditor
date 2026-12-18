"""The basic metrics of every model generation, computed the same way, in one table.

    venv/bin/python -m evaluation.scoring.metrics_history

Writes evaluation/scoring/METRICS.md and evaluation/scoring/metrics_history.json (do not edit them by hand: edit RUNS
below and run this again). Sentence parser: Smatch precision, recall and F1, share of valid graphs,
concept F1, share of numbered roles that PropBank does not allow, share of predicates with an
unknown sense, all on the 170 FROZEN test sentences (the same ones for every generation).
Document level: precision, recall and F1 per link type on the 122 test samples, next to a baseline
that needs no model. A generation with no predictions file is listed as not measured."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training"))

from evaluation.scoring import eval_baselines  # noqa: E402
from sentence_parser import evaluate as sentence_eval  # noqa: E402
from umr_training import jsonl, metrics  # noqa: E402
from umr_training.graphs import Inventory, canonicalize, try_parse  # noqa: E402

RUNS = [
    {
        "generation": 0,
        "date": "2026-11 (first model)",
        "model": "BART-large trained on the UMR release",
        "trained_on": "release sentences (1,789 train)",
        "predictions": None,
        "note": "never run on our 170 test sentences; on the release test it scored 0.467",
    },
    {
        "generation": 1,
        "date": "2026-11-28",
        "model": "Qwen3-1.7B + LoRA",
        "trained_on": "628 sentences of 30 documents",
        "predictions": "models/sentence_parser/2026-11-28/1.7B_modal/predictions.jsonl",
    },
    {
        "generation": 2,
        "date": "2026-12-05",
        "model": "Qwen3-1.7B + LoRA",
        "trained_on": "2,035 sentences of 89 documents",
        "predictions": "models/sentence_parser/predictions_frozen_test.jsonl",
    },
]
DOC_RUN = {"date": "2026-12-08", "predictions": "models/doclevel/predictions.jsonl"}
INVENTORY = ROOT / "umr_curated/data/inventory.jsonl"


def sentence_metrics(predictions_path):
    frozen = sentence_eval.read_graphs(sentence_eval.FROZEN)
    v1 = sentence_eval.read_graphs(sentence_eval.V1)
    preds = sentence_eval.read_graphs(ROOT / predictions_path, "constrained")
    smatch_frozen, n, invalid = sentence_eval.score(preds, frozen)
    smatch_v1, _, _ = sentence_eval.score(preds, v1)
    uids = list(frozen)
    gold = [canonicalize(frozen[u]) for u in uids]
    pred = [sentence_eval.canonical_or_empty(preds.get(u, "")) for u in uids]
    detail = metrics.smatch_corpus(pred, gold)
    inventory = Inventory(INVENTORY)
    # a graph that cannot be read again counts as "no graph" for these four rates
    readable = [p if preds.get(u) and try_parse(p) else None for p, u in zip(pred, uids)]
    other = metrics.evaluate(readable, gold, inventory)
    return {
        "sentences": n,
        "invalid_graphs": invalid,
        "smatch_precision": detail["p"],
        "smatch_recall": detail["r"],
        "smatch_f1_frozen_test": round(smatch_frozen, 4),
        "smatch_f1_v1_test": round(smatch_v1, 4),
        "valid_rate": other["valid_rate"],
        "concept_f1": other["concept_f1"]["f1"],
        "role_violation_rate": other["role_violation_rate"],
        "unknown_predicate_rate": other["unknown_predicate_rate"],
    }


def document_metrics(split):
    rows = eval_baselines.read_rows(ROOT / "trainsets/doclevel", split)
    return {
        "samples": len(rows),
        "baseline_no_model": eval_baselines.baseline_scores(rows),
        "model": eval_baselines.model_scores(rows, ROOT / DOC_RUN["predictions"], split),
    }


def data_by_generation():
    frozen = jsonl.read(ROOT / "dataset/data/frozen_40_v0/train.jsonl")
    final = jsonl.read(ROOT / "dataset/data/v1/clean_docs.jsonl")
    sentence_train = jsonl.read(ROOT / "trainsets/sentence/train.jsonl")
    doc = lambda r: r["doc_id"]
    return {
        "first_40_documents_frozen": {
            "documents_train_part": len({doc(r) for r in frozen}),
            "sentences_train_part": len(frozen),
        },
        "final_data_v1": {
            "documents": len({doc(r) for r in final}),
            "sentences": len(final),
        },
        "sentence_parser_trainset_now": {
            "documents": len({doc(r) for r in sentence_train}),
            "sentences": len(sentence_train),
        },
    }


def pct(x):
    return f"{100 * x:.1f}%"


def sentence_table(results):
    head = (
        "| gen | date | model | trained on | Smatch P | R | F1 (frozen test) | valid graphs | concept F1 "
        "| role violations | unknown predicates |\n|---|---|---|---|---|---|---|---|---|---|---|\n"
    )
    lines = []
    for run, m in results:
        if m is None:
            lines.append(
                f"| {run['generation']} | {run['date']} | {run['model']} | {run['trained_on']} "
                "| not measured | | | | | | |"
            )
            continue
        lines.append(
            f"| {run['generation']} | {run['date']} | {run['model']} | {run['trained_on']} "
            f"| {m['smatch_precision']:.3f} | {m['smatch_recall']:.3f} | **{m['smatch_f1_frozen_test']:.4f}** "
            f"| {pct(m['valid_rate'])} | {m['concept_f1']:.3f} | {pct(m['role_violation_rate'])} "
            f"| {pct(m['unknown_predicate_rate'])} |"
        )
    return head + "\n".join(lines) + "\n"


def document_table(split, block):
    head = (
        f"| link type | gold links ({split}) | baseline P | R | F1 | model P | R | F1 |\n"
        "|---|---|---|---|---|---|---|---|\n"
    )
    lines = []
    for kind, (gold, bp, br, bf) in block["baseline_no_model"].items():
        _, mp, mr, mf = block["model"].get(kind, (gold, 0, 0, 0))
        lines.append(
            f"| {kind} | {gold} | {bp:.3f} | {br:.3f} | {bf:.3f} | {mp:.3f} | {mr:.3f} | **{mf:.3f}** |"
        )
    return head + "\n".join(lines) + "\n"


def main():
    sentence = [
        (run, sentence_metrics(run["predictions"]) if run["predictions"] else None) for run in RUNS
    ]
    documents = {split: document_metrics(split) for split in ("test", "dev")}
    data = data_by_generation()
    (ROOT / "evaluation/scoring/metrics_history.json").write_text(
        json.dumps(
            {
                "sentence_parser": [{**run, "metrics": m} for run, m in sentence],
                "document_level": {"run": DOC_RUN, **documents},
                "data": data,
            },
            indent=1,
        )
    )
    text = f"""# Metrics of every generation (generated by `evaluation/scoring/metrics_history.py`, do not edit)

All numbers are computed again from saved predictions with the same code, on the same test data.
One seed, 170 sentences: 1 or 2 points of difference are noise. Smatch is against the FROZEN test
graphs of the first 40 documents; the document-level labels are model-made, so those F1 measure
agreement with the labels, not correctness.

## Sentence parser (170 frozen test sentences)
{sentence_table(sentence)}
Columns: Smatch precision, recall and F1 (micro); share of generated graphs that are valid; F1 of the
concept nodes; share of numbered roles that PropBank does not allow for that frame; share of
predicates whose sense is not in the inventory.

## Document level, model of {DOC_RUN['date']}: test set ({documents['test']['samples']} samples)
{document_table('test', documents['test'])}
## Document level: dev set ({documents['dev']['samples']} samples, only used to watch training)
{document_table('dev', documents['dev'])}
The baseline needs no model: every event is full-affirmative, and each later event of a sentence
overlaps the first one.

## Data behind each generation
- first 40 documents (frozen copy): {data['first_40_documents_frozen']['sentences_train_part']} training sentences in {data['first_40_documents_frozen']['documents_train_part']} documents (plus dev and test documents)
- final data `v1`: {data['final_data_v1']['documents']} documents, {data['final_data_v1']['sentences']} sentences
- sentence-parser training set now: {data['sentence_parser_trainset_now']['sentences']} sentences in {data['sentence_parser_trainset_now']['documents']} documents

## Not measured
Generation 0 (BART) on our test sentences; the document-level model of generation 1 (there was none
on the final data); anything on dev for the sentence parser; any run with another seed.
"""
    (ROOT / "evaluation/scoring/METRICS.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
