"""Parse sentences with a saved adapter (Qwen3 + LoRA) into UMR graphs.

    python -m sentence_parser.predict --adapter ../models/sentence_parser/adapter \\
        --input sentences.jsonl --out runs/parsed
    python -m sentence_parser.predict --adapter DIR --input article.txt --out runs/one --align

--input   a .jsonl with one sentence per line (uid, doc_id, text) or a .txt file (one document,
          split into sentences)
--out     output folder (resumable: sentences already in parsed.jsonl are skipped)
--limit   only the first N sentences
--align   also write rule-based word alignments (pipeline/aligner.py)

Output: parsed.jsonl, one record per sentence (uid, doc_id, text, tokens, graph, valid, align,
raw_text; graph is None when no valid graph was found) and summary.json. Decoding is greedy
(--beams N for beam search), constrained by the PropBank inventory and by balanced brackets, with
the full output vocabulary."""

import argparse
import dataclasses
import json
import re
import sys
import time
from pathlib import Path


from umr_training import devices, jsonl
from umr_training.graphs import Inventory, duplicate_variables, repair

from . import data, model as model_lib
from .config import Config
from .decoding import generate

ROOT = Path(__file__).resolve().parents[2]
INVENTORY = ROOT / "umr_curated" / "data" / "inventory.jsonl"
CHUNK = 40  # sentences decoded and saved together


def words(sentence):
    """Word tokens of a sentence (the same split as pipeline/sentences.py; the aligner uses it)."""
    return re.findall(r"\w+(?=n't)|n't|'\w+|[\w-]+|[^\w\s]", sentence)


def split_sentences(text):
    """Sentences of a text (nltk when its data is installed, else a plain rule)."""
    text = re.sub(r"\s+", " ", text).strip()
    try:
        import nltk

        return [s.strip() for s in nltk.sent_tokenize(text) if s.strip()]
    except Exception:
        return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", text) if s.strip()]


def load_sentences(path, limit=0):
    """Rows (uid, doc_id, text) of a .jsonl file or of a .txt document."""
    path = Path(path)
    if path.suffix == ".txt":
        doc = path.stem
        sentences = split_sentences(path.read_text(encoding="utf-8"))
        rows = [
            {"uid": f"{doc}-s{i:03d}", "doc_id": doc, "text": s} for i, s in enumerate(sentences, 1)
        ]
    else:
        rows = jsonl.read(path)
    return rows[:limit] if limit else rows


def align_graph(aligner, graph, tokens):
    """[[variable, start, end], ...] of a graph, or (None, error) when it cannot be aligned."""
    try:
        spans = aligner.align(graph, tokens)
        return [[v, a, b] for v, (a, b) in spans.items()], None
    except Exception as error:
        return None, str(error)[:200]


def make_record(row, graph, generated, aligner):
    tokens = " ".join(words(row["text"]))
    record = {
        "uid": row["uid"],
        "doc_id": row["doc_id"],
        "text": row["text"],
        "tokens": tokens,
        "graph": graph,
        "valid": graph is not None,
        "align": None,
        "raw_text": generated,  # what the model wrote, before any repair
    }
    if graph is not None and duplicate_variables(repair(generated)):
        # the model wrote a variable as the instance of two nodes: the decoder renamed the later one
        # (counted from the beam it generated first; with greedy decoding that is the only beam)
        record["repaired"] = ["duplicate_variable"]
    if aligner and graph is not None:
        record["align"], error = align_graph(aligner, graph, tokens)
        if error:
            record["align_error"] = error
    return record


def load_aligner():
    """The rule-based aligner of the pipeline folder."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    import aligner

    return aligner


def parse_rows(rows, tok, model, inv, cfg, device, amp, aligner):
    """Parsed records of `rows`, in order (one decoding call for the whole list)."""
    examples = data.prompt_examples(tok, [r["text"] for r in rows])
    _, graphs, texts = generate(model, tok, examples, cfg, device, inv, amp)
    return [make_record(r, g, t, aligner) for r, g, t in zip(rows, graphs, texts)]


def read_done(path):
    """{uid: record} of an earlier, interrupted run."""
    if not path.exists():
        return {}
    return {r["uid"]: r for r in jsonl.read(path)}


def write_summary(out, args, records, cfg):
    valid = sum(r["valid"] for r in records)
    summary = {
        "input": str(args.input),
        "sentences": len(records),
        "valid": valid,
        "valid_rate": round(valid / max(len(records), 1), 4),
        "aligned": sum(r["align"] is not None for r in records),
        "adapter": str(args.adapter),
        "decoding": f"{cfg.beams} beam(s), role-constrained, full vocabulary",
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps(summary, indent=1, ensure_ascii=False), flush=True)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--adapter", required=True, help="folder of the saved LoRA adapter")
    ap.add_argument("--input", required=True, help=".jsonl (uid, doc_id, text) or .txt")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--align", action="store_true")
    ap.add_argument("--beams", type=int, default=1)
    ap.add_argument("--gen-batch", type=int, default=4, help="sentences decoded together")
    ap.add_argument("--inventory", default=str(INVENTORY), help="concept inventory (jsonl)")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    rows = load_sentences(args.input, args.limit)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "parsed.jsonl"
    done = read_done(path)
    todo = [r for r in rows if r["uid"] not in done]
    print(f"[parse] {len(rows)} sentences, {len(done)} done, {len(todo)} to do", flush=True)
    device = devices.pick_device()
    amp = devices.amp_mode(device)
    tok, model = model_lib.load_for_inference(args.adapter, device, amp)
    cfg = dataclasses.replace(Config(), gen_batch=args.gen_batch, beams=args.beams)
    inv = Inventory(args.inventory)
    aligner = load_aligner() if args.align else None
    started = time.time()
    with path.open("a", encoding="utf-8") as f:
        for start in range(0, len(todo), CHUNK):
            part = todo[start : start + CHUNK]
            for record in parse_rows(part, tok, model, inv, cfg, device, amp, aligner):
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                done[record["uid"]] = record
            f.flush()
            devices.free_memory(device)
            minutes = (time.time() - started) / 60
            print(f"[progress] {len(done)}/{len(rows)} sentences | {minutes:.1f} min", flush=True)
    write_summary(out, args, [done[r["uid"]] for r in rows], cfg)


if __name__ == "__main__":
    main()
