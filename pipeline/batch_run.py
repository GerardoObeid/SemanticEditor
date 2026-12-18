"""Run the whole pipeline over many documents given as sentences (no re-splitting), resumable.

    python -m pipeline.batch_run --input sentences.jsonl --out OUT [--shard 0/2] [--limit-docs N]
        [--resume-from OLD_OUT] [--max-hours H]

Input: JSONL, one sentence per line: uid, doc_id, text (sentences of a document in order).
Output in OUT: sentences.jsonl (one line per sentence), documents.jsonl (one line per document),
errors.jsonl (documents that raised), summary.json. A document is written to documents.jsonl AFTER its
sentences, so a document in documents.jsonl is complete; run again with the same --out (or with
--resume-from the output of a stopped run) and finished documents are skipped.

--shard K/N takes the K-th of N groups of documents (balanced by sentence count, deterministic), so
two processes can share two GPUs. Everything is MODEL OUTPUT, not reviewed. The flags (beam retry,
gate issues, unaligned nodes, validator problems, left-out sentences) say where to look first."""

import argparse
import json
import shutil
import time
from collections import defaultdict
from pathlib import Path


def gate_v2():
    """The v2 gate (dataset/code/v2/check_v2.py), the one the reviewed data passes. The pipeline's own
    `gate_issues` come from the v1 checker, which does not know `:possessor`."""
    import sys

    from ._paths import ROOT

    d = str(ROOT / "dataset" / "code" / "v2")
    if d not in sys.path:
        sys.path.insert(0, d)
    import check_v2

    return check_v2


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def split_documents(rows):
    """{doc_id: [rows]} in file order (rows of one document in file order)."""
    docs = defaultdict(list)
    for r in rows:
        docs[r["doc_id"]].append(r)
    return docs


def shard_ids(docs, k, n):
    """The doc_ids of shard k of n: documents sorted by size (then id), dealt to the lightest shard."""
    load, mine = [0] * n, [[] for _ in range(n)]
    for d in sorted(docs, key=lambda d: (-len(docs[d]), d)):
        i = min(range(n), key=lambda j: (load[j], j))
        load[i] += len(docs[d])
        mine[i].append(d)
    return set(mine[k])


def sentence_row(doc_id, uid, r):
    """One output line for a sentence: the pipeline row plus the flags."""
    align = r.get("alignment") or {}
    n_nodes = len(align)
    unaligned = sum(1 for a in align.values() if a == [0, 0])
    flags = []
    if not r["valid"]:
        flags.append("no_valid_graph")
    if r.get("beam_retry"):
        flags.append("beam_retry")
    v2 = gate_v2()
    gate = sorted(v2.check(r["graph"])) if r["valid"] else ["no_valid_graph"]
    soft = sorted(v2.flags(r["graph"], r["text"])) if r["valid"] else []
    if gate and r["valid"]:
        flags.append("gate_issues")
    return {
        "uid": uid,
        "doc_id": doc_id,
        "n": r["n"],
        "text": r["text"],
        "words": r["words"],
        "graph": r["graph"],
        "valid": r["valid"],
        "gate_issues": r["gate_issues"],
        "gate_v2": gate,
        "flags_v2": soft,
        "beam_retry": bool(r.get("beam_retry")),
        "alignment": align,
        "alignment_source": r.get("alignment_source"),
        "n_nodes": n_nodes,
        "n_unaligned_nodes": unaligned,
        "flags": flags,
    }


def document_row(doc_id, result, sentence_rows):
    problems = result["problems"]
    flags = []
    if result["left_out"]:
        flags.append("sentences_left_out")
    if problems:
        flags.append("validator_problems")
    if any(s["beam_retry"] for s in sentence_rows):
        flags.append("beam_retry")
    ann = result["annotation"]
    return {
        "doc_id": doc_id,
        "n_sentences": len(sentence_rows),
        "left_out": result["left_out"],
        "annotation": ann,
        "problems": problems,
        "n_problems": len(problems),
        "n_links": {k: len(v) for k, v in ann.items()},
        "umr_txt": result["umr_txt"],
        "seconds": result["seconds"],
        "flags": flags,
        "status": "model output, not reviewed",
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1", help="K/N: this process takes group K of N")
    ap.add_argument("--limit-docs", type=int, default=0, help="only the first N documents (a test)")
    ap.add_argument("--resume-from", default="", help="output folder of an earlier run to continue")
    ap.add_argument("--max-hours", type=float, default=0, help="stop starting documents after this")
    ap.add_argument("--no-doclevel", action="store_true")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.resume_from and Path(args.resume_from).resolve() != out.resolve():
        for name in ("sentences.jsonl", "documents.jsonl", "errors.jsonl"):
            old = Path(args.resume_from) / name
            if old.exists() and not (out / name).exists():
                shutil.copy(old, out / name)

    docs = split_documents(read_jsonl(args.input))
    k, n = (int(x) for x in args.shard.split("/"))
    ids = shard_ids(docs, k, n)
    order = [d for d in docs if d in ids]  # file order
    if args.limit_docs:
        order = order[: args.limit_docs]

    done = {r["doc_id"] for r in read_jsonl(out / "documents.jsonl")}
    # sentences of a document that stopped half way are dropped; the document is parsed again
    kept = [s for s in read_jsonl(out / "sentences.jsonl") if s["doc_id"] in done]
    (out / "sentences.jsonl").write_text(
        "".join(json.dumps(s, ensure_ascii=False) + "\n" for s in kept), encoding="utf-8"
    )
    todo = [d for d in order if d not in done]
    print(
        f"[batch] shard {k}/{n}: {len(order)} documents, {len(done & set(order))} done, {len(todo)} to do, "
        f"{sum(len(docs[d]) for d in todo)} sentences",
        flush=True,
    )

    from pipeline import Pipeline

    started = time.time()
    P = Pipeline(doclevel=not args.no_doclevel)
    P.sentence_parser  # load the models now, so a loading problem shows at once
    if not args.no_doclevel:
        P.doc_model
    print(f"[batch] models loaded in {time.time() - started:.0f} s", flush=True)

    t0, n_done, n_sent = time.time(), 0, 0
    with open(out / "sentences.jsonl", "a", encoding="utf-8") as fs, open(
        out / "documents.jsonl", "a", encoding="utf-8"
    ) as fd, open(out / "errors.jsonl", "a", encoding="utf-8") as fe:
        for doc_id in todo:
            if args.max_hours and (time.time() - t0) / 3600 > args.max_hours:
                print(f"[batch] --max-hours {args.max_hours} reached, stopping cleanly", flush=True)
                break
            rows = docs[doc_id]
            try:
                result = P.parse_document(sentences=[r["text"] for r in rows], doc_id=doc_id)
                # parse_document drops empty sentences; the rows must stay aligned with them
                assert len(result["sentences"]) == len(rows), "a sentence was dropped"
                srows = [sentence_row(doc_id, r["uid"], s) for r, s in zip(rows, result["sentences"])]
                for s in srows:
                    fs.write(json.dumps(s, ensure_ascii=False) + "\n")
                fs.flush()
                fd.write(json.dumps(document_row(doc_id, result, srows), ensure_ascii=False) + "\n")
                fd.flush()
            except Exception as e:  # one bad document must not stop 400
                fe.write(json.dumps({"doc_id": doc_id, "error": f"{type(e).__name__}: {e}"[:500]}) + "\n")
                fe.flush()
                print(f"[batch] {doc_id} FAILED: {type(e).__name__}: {str(e)[:100]}", flush=True)
                continue
            n_done += 1
            n_sent += len(rows)
            el = time.time() - t0
            print(
                f"[batch] {doc_id}: {len(rows)} sentences, {result['seconds']} s | "
                f"{n_done}/{len(todo)} docs, {n_sent} sentences, {el / 60:.1f} min, "
                f"{el / max(n_sent, 1):.2f} s/sentence",
                flush=True,
            )

    sents, dones = read_jsonl(out / "sentences.jsonl"), read_jsonl(out / "documents.jsonl")
    summary = {
        "shard": args.shard,
        "documents_done": len(dones),
        "documents_in_shard": len(order),
        "sentences": len(sents),
        "no_valid_graph": sum(1 for s in sents if not s["valid"]),
        "beam_retry": sum(1 for s in sents if s["beam_retry"]),
        "gate_issues_v2": sum(1 for s in sents if "gate_issues" in s["flags"]),
        "documents_with_validator_problems": sum(1 for d in dones if d["n_problems"]),
        "errors": len(read_jsonl(out / "errors.jsonl")),
        "minutes_this_run": round((time.time() - t0) / 60, 1),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("[batch]", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
