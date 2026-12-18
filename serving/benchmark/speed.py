"""Speed benchmark of the parser and the document pipeline. Measures, never changes, the models.

    venv/bin/python serving/benchmark/speed.py --out RUN_DIR [--sentences 50] [--batches 1,8,32]
                                               [--docs d0320,d0467] [--skip-docs]

Reads serving/models.json (the models the page uses). Writes RUN_DIR/speed.json.
1. Sentence stage: the first N sentences of the v2 test split decoded with each generation batch
   size (same decoder, same constraints). Per variant: seconds, generated tokens, ms per token
   (total time / tokens, padding steps included), sentences per second, peak GPU memory, and how
   many graphs differ from the first variant (a batch size may change fp16 numerics slightly;
   anything else is a bug).
2. Documents: the whole pipeline on each document, with the time of the sentence stage and of the
   document-level stage apart (the aligner and the rest are the remainder).
The first run of each variant is not counted (warm-up on 3 sentences). Single run, no repeats:
differences of a few percent are noise."""

import argparse
import dataclasses
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def gpu_peak(torch):
    if torch.cuda.is_available():
        return round(torch.cuda.max_memory_allocated() / 2**30, 2)
    return None


def sync(torch):
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    elif torch.backends.mps.is_available():
        torch.mps.synchronize()


def test_sentences(n):
    rows = [json.loads(l) for l in open(ROOT / "trainsets/sentence/ours_test.jsonl")]
    return [r["text"] for r in rows[:n]]


def document_sentences(doc_id):
    rows = [json.loads(l) for l in open(ROOT / "dataset/data/v2/sentences.jsonl")]
    mine = sorted((int(r["sent_id"].split("-s")[1]), r["text"]) for r in rows if r["doc_id"] == doc_id)
    return [t for _, t in mine]


def sentence_stage(parser, torch, n, batches):
    from sentence_parser import data, decoding

    sentences = test_sentences(n)
    examples = data.prompt_examples(parser.tok, sentences)
    warm = examples[:3]
    results, base = [], None
    for batch in batches:
        cfg = dataclasses.replace(
            parser._config(), gen_batch=batch, max_new_tokens=int(parser.cfg["max_new_tokens"]), beams=1
        )
        with parser.lock:
            decoding.generate(parser.model, parser.tok, warm, cfg, parser.device, parser.inv, parser.amp)
            if torch.cuda.is_available():
                torch.cuda.reset_peak_memory_stats()
            sync(torch)
            t0 = time.time()
            _, graphs, texts = decoding.generate(
                parser.model, parser.tok, examples, cfg, parser.device, parser.inv, parser.amp
            )
            sync(torch)
            seconds = time.time() - t0
        tokens = sum(len(parser.tok(t, add_special_tokens=False)["input_ids"]) for t in texts)
        base = graphs if base is None else base
        results.append(
            {
                "gen_batch": batch,
                "sentences": len(sentences),
                "seconds": round(seconds, 2),
                "generated_tokens": tokens,
                "ms_per_token": round(1000 * seconds / max(tokens, 1), 2),
                "sentences_per_second": round(len(sentences) / seconds, 3),
                "peak_gpu_gib": gpu_peak(torch),
                "graphs_different_from_first_variant": sum(a != b for a, b in zip(graphs, base)),
            }
        )
        print(json.dumps(results[-1]), flush=True)
    return results


def document_runs(pipeline, torch, docs):
    timers = {"sentence_stage": 0.0, "document_stage": 0.0}
    parse, generate = pipeline.sentence_parser.parse, None

    def timed_parse(sentences):
        sync(torch)
        t0 = time.time()
        out = parse(sentences)
        sync(torch)
        timers["sentence_stage"] += time.time() - t0
        return out

    pipeline.sentence_parser.parse = timed_parse
    if pipeline.use_doclevel:
        dm = pipeline.doc_model
        generate = dm.generate

        def timed_generate(prompts):
            sync(torch)
            t0 = time.time()
            out = generate(prompts)
            sync(torch)
            timers["document_stage"] += time.time() - t0
            return out

        dm.generate = timed_generate
    out = []
    for doc in docs:
        sentences = document_sentences(doc)
        for k in timers:
            timers[k] = 0.0
        t0 = time.time()
        r = pipeline.parse_document(sentences=sentences, doc_id=doc)
        total = time.time() - t0
        row = {
            "doc": doc,
            "sentences": len(sentences),
            "valid_graphs": len(sentences) - len(r["left_out"]),
            "total_seconds": round(total, 1),
            "sentence_stage_seconds": round(timers["sentence_stage"], 1),
            "document_stage_seconds": round(timers["document_stage"], 1),
            "other_seconds": round(total - timers["sentence_stage"] - timers["document_stage"], 1),
            "seconds_per_sentence": round(total / len(sentences), 2),
            "validator_problems": len(r["problems"]),
        }
        out.append(row)
        print(json.dumps(row), flush=True)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--sentences", type=int, default=50)
    ap.add_argument("--batches", default="1,8,32")
    ap.add_argument("--docs", default="")
    ap.add_argument("--skip-docs", action="store_true")
    a = ap.parse_args()
    import torch
    from pipeline import Pipeline

    pipeline = Pipeline(doclevel=not a.skip_docs)
    parser = pipeline.sentence_parser
    report = {
        "models": {k: pipeline.cfg[k].get("adapter") for k in ("parser", "doclevel")},
        "device": str(parser.device),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "torch": torch.__version__,
        "sentence_stage": sentence_stage(
            parser, torch, a.sentences, [int(b) for b in a.batches.split(",")]
        ),
    }
    if not a.skip_docs and a.docs:
        report["documents"] = document_runs(pipeline, torch, a.docs.split(","))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "speed.json").write_text(json.dumps(report, indent=1))
    print(f"[done] {out / 'speed.json'}")


if __name__ == "__main__":
    main()
