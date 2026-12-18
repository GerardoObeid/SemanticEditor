"""The whole pipeline over many documents, with vLLM for the two generation stages. Same inputs and
the same output files as pipeline/batch_run.py (sentences.jsonl, documents.jsonl, errors.jsonl,
summary.json), resumable stage by stage.

    python -m pipeline.vllm_run --input sentences.jsonl --out OUT [--shard 0/2] [--resume-from OLD]
        [--limit-docs N] [--max-hours H] [--stage all]

Stages (each one is its own process, so the GPU memory of vLLM is free for the next one; each skips
what its output file already holds):
  (--vllm-python: the vLLM stages, sentences and docs, run with the python of another venv)
  sentences  vLLM + the sentence LoRA, greedy, the training prompt, max 1100 tokens, no token filter
             (as the HF path, which has no filter either). Output -> a_sentences.jsonl
             Every output goes through the same repair/select/Inventory as the HF path. Invalid ones,
             and the ones that hit the token limit, are left for the next stage.
  fallback   the existing HF decoder (greedy with balanced brackets, then beams) for those only.
             Output -> a_fallback.jsonl (decoder = hf_fallback)
  docs       vLLM + the document-level LoRA; per prompt only keep_tokens plus the prompt's own tokens
             may be written (as DocModel). Prompts built by the same v2 code. Output -> c_docs.jsonl
  docs_hf    only if the vLLM docs stage failed (c_failed.flag): the HF DocModel for the documents left
  align      HF forward passes of the sentence model + the alignment head (no generation).
             Output -> b_align.jsonl
  assemble   Pipeline.parse_document with the stored results (no model runs): the same cleaner,
             validator and UMR renderer. Output -> sentences.jsonl, documents.jsonl (as batch_run)

MODEL OUTPUT, not reviewed. Each sentence has `decoder`: vllm | hf_fallback."""

import argparse
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

from ._paths import ROOT
from .batch_run import document_row, read_jsonl, sentence_row, shard_ids, split_documents

STAGES = ("sentences", "fallback", "docs", "docs_hf", "align", "assemble")


# ---------------------------------------------------------------- files


def append(path, rows):
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def load_cfg():
    from .document import CONFIG

    return json.load(open(CONFIG))


def my_documents(args):
    """(docs of the whole input, doc_ids of this shard in file order)."""
    docs = split_documents(read_jsonl(args.input))
    k, n = (int(x) for x in args.shard.split("/"))
    ids = shard_ids(docs, k, n)
    order = [d for d in docs if d in ids]
    if args.limit_docs:
        order = order[: args.limit_docs]
    return docs, order


def sentence_graphs(out):
    """{uid: row} of the sentence stage; the fallback rows replace the vLLM ones."""
    rows = {r["uid"]: r for r in read_jsonl(out / "a_sentences.jsonl")}
    for r in read_jsonl(out / "a_fallback.jsonl"):
        rows[r["uid"]] = r
    return rows


def complete_docs(docs, order, rows):
    """doc_ids whose sentences all have a result in `rows` (by uid)."""
    return [d for d in order if all(r["uid"] in rows for r in docs[d])]


def out_of_time(t0, args):
    return bool(args.max_hours) and (time.time() - t0) / 3600 > args.max_hours


def note_time(out, stage, seconds, count):
    path = out / "timing.json"
    t = json.loads(path.read_text()) if path.exists() else {}
    old = t.get(stage, {"seconds": 0, "items": 0})
    t[stage] = {"seconds": round(old["seconds"] + seconds, 1), "items": old["items"] + count}
    path.write_text(json.dumps(t, indent=1))


# ---------------------------------------------------------------- vLLM


def make_llm(base, adapter_dir, args, max_model_len):
    """One vLLM engine with one LoRA. T4 (compute capability 7.5): fp16, no bf16; the V1 engine needs
    8.0, so V0 is asked for (VLLM_USE_V1=0, set by the notebook; setdefault here)."""
    os.environ.setdefault("VLLM_USE_V1", "0")
    from vllm import LLM

    rank = int(json.load(open(Path(adapter_dir) / "adapter_config.json"))["r"])
    return LLM(
        model=base,
        dtype="half",
        enable_lora=True,
        max_loras=1,
        max_lora_rank=rank,
        max_model_len=max_model_len,
        gpu_memory_utilization=args.gpu_memory,
        enforce_eager=args.enforce_eager,
        enable_prefix_caching=args.prefix_caching,
        seed=0,
    )


def vllm_generate(llm, name, adapter_dir, ids_list, max_tokens, allowed=None):
    """[(text, finish_reason)] for token-id prompts. allowed: one list of token ids per prompt, or None."""
    from vllm import SamplingParams
    from vllm.lora.request import LoRARequest

    params = [
        SamplingParams(
            temperature=0.0, max_tokens=max_tokens, allowed_token_ids=None if allowed is None else allowed[i]
        )
        for i in range(len(ids_list))
    ]
    outs = llm.generate(
        [{"prompt_token_ids": ids} for ids in ids_list],
        params,
        lora_request=LoRARequest(name, 1, str(adapter_dir)),
        use_tqdm=False,
    )
    return [(o.outputs[0].text, o.outputs[0].finish_reason) for o in outs]


# ---------------------------------------------------------------- stages


def vllm_failed(out, flag, where):
    """A vLLM error must not kill the run: print it, leave a flag file, and the HF stages that follow
    (fallback, docs_hf) do the work that is missing."""
    traceback.print_exc()
    (out / flag).write_text(f"vLLM failed at {where}; the Hugging Face decoders take over\n")
    print(f"[vllm_run] vLLM failed ({where}); flag {flag} written, the HF stages will continue", flush=True)


def stage_sentences(args, out, cfg):
    from sentence_parser import data
    from transformers import AutoTokenizer
    from umr_training.graphs import Inventory
    from umr_training.metrics import select

    docs, order = my_documents(args)
    done = {r["uid"] for r in read_jsonl(out / "a_sentences.jsonl")}
    todo = [d for d in order if not all(r["uid"] in done for r in docs[d])]
    print(f"[sentences] {len(order)} documents, {len(todo)} to do", flush=True)
    if not todo:
        return
    pc = cfg["parser"]
    base, adapter = pc.get("base", "Qwen/Qwen3-1.7B"), ROOT / pc["adapter"]
    tok = AutoTokenizer.from_pretrained(base)
    inv = Inventory(ROOT / pc["inventory"])
    if args.engine == "hf":
        from .sentence_stage import SentenceParser

        hf = SentenceParser({k: v for k, v in pc.items() if k not in ("align_head", "align")})
    else:
        try:
            llm = make_llm(base, adapter, args, max_model_len=2048 + 1100)
        except Exception:
            return vllm_failed(out, "a_failed.flag", "engine start")
    t0, n_done = time.time(), 0
    chunk, size = [], 0
    for i, d in enumerate(todo):
        chunk.append(d)
        size += len(docs[d])
        if size < args.chunk_sentences and i < len(todo) - 1:
            continue
        rows = [r for d2 in chunk for r in docs[d2]]
        texts = [r["text"].strip() for r in rows]
        ts = time.time()
        result = []
        if args.engine == "hf":
            graphs = hf._decode(texts, 1, int(pc["max_new_tokens"]))
            gens = [(g, "stop") for g in graphs]
        else:
            ids = [tok(data.prompt_for(t), add_special_tokens=False)["input_ids"] for t in texts]
            try:
                gens = vllm_generate(llm, "sentence", adapter, ids, int(pc["max_new_tokens"]))
            except Exception:
                return vllm_failed(out, "a_failed.flag", "generation")
        for r, t, (text, reason) in zip(rows, texts, gens):
            if args.engine == "hf":
                graph = text
            else:
                _, graph = select([text.strip()], inv)
                if reason == "length":
                    graph = None  # hit the token limit: the HF decoder decides
            result.append(
                {"uid": r["uid"], "doc_id": r["doc_id"], "text": t, "graph": graph,
                 "decoder": args.engine, "beam_retry": False}
            )
        append(out / "a_sentences.jsonl", result)
        n_done += len(rows)
        el = time.time() - ts
        note_time(out, "sentences", el, len(rows))
        print(
            f"[sentences] {n_done} sentences, {len(rows) / el:.1f} sentences/s in this chunk, "
            f"{sum(x['graph'] is None for x in result)} invalid, {(time.time() - t0) / 60:.1f} min",
            flush=True,
        )
        chunk, size = [], 0
        if out_of_time(t0, args):
            print("[sentences] --max-hours reached, stopping cleanly", flush=True)
            break


def stage_fallback(args, out, cfg):
    docs, order = my_documents(args)
    a = {r["uid"]: r for r in read_jsonl(out / "a_sentences.jsonl")}
    have = {r["uid"] for r in read_jsonl(out / "a_fallback.jsonl")}
    failed = (out / "a_failed.flag").exists()  # vLLM stopped: the sentences it did not reach come here too
    todo = [r for d in order for r in docs[d]
            if r["uid"] not in have and ((r["uid"] in a and a[r["uid"]]["graph"] is None)
                                         or (failed and r["uid"] not in a))]
    print(f"[fallback] {len(todo)} sentences for the HF decoder", flush=True)
    if not todo:
        return
    from .sentence_stage import SentenceParser

    pc = {k: v for k, v in cfg["parser"].items() if k not in ("align_head", "align")}
    parser = SentenceParser(pc)
    t0 = time.time()
    for s in range(0, len(todo), 64):
        part = todo[s : s + 64]
        res = parser.parse([r["text"].strip() for r in part])
        append(
            out / "a_fallback.jsonl",
            [{"uid": r["uid"], "doc_id": r["doc_id"], "text": r["text"].strip(), "graph": x["graph"],
              "decoder": "hf_fallback", "beam_retry": bool(x.get("beam_retry"))}
             for r, x in zip(part, res)],
        )
        print(f"[fallback] {s + len(part)}/{len(todo)}", flush=True)
    note_time(out, "fallback", time.time() - t0, len(todo))


def good_of(rows, umr_variables):
    """[(n, text, graph with document-unique variables)] of the sentences that have a readable graph,
    as Pipeline._parse_document builds them."""
    good = []
    for n, r in enumerate(rows, 1):
        if r["graph"]:
            try:
                good.append((n, r["text"], umr_variables(r["graph"], n)))
            except Exception:
                pass
    return good


def stage_docs(args, out, cfg):
    from transformers import AutoTokenizer

    from .document import Pipeline, umr_variables

    docs, order = my_documents(args)
    graphs = sentence_graphs(out)
    ready = complete_docs(docs, order, graphs)
    done = {r["doc_id"] for r in read_jsonl(out / "c_docs.jsonl")}
    todo = [d for d in ready if d not in done]
    print(f"[docs] {len(ready)} documents with all sentences parsed, {len(todo)} to do", flush=True)
    if not todo:
        return
    P = Pipeline()
    dc = cfg["doclevel"]
    base, adapter = dc["base"], ROOT / dc["adapter"]
    tok = AutoTokenizer.from_pretrained(base)
    keep = set(json.load(open(ROOT / dc["keep_tokens"])))
    max_len, max_new = int(dc["max_len"]), int(dc["max_new_tokens"])
    if args.engine == "hf":
        from .doc_model import DocModel

        hf = DocModel(dc)
    else:
        try:
            llm = make_llm(base, adapter, args, max_model_len=max_len + max_new + 16)
        except Exception:
            return vllm_failed(out, "c_failed.flag", "engine start")
    t0, n_done, n_prompts = time.time(), 0, 0
    chunk = []
    for i, d in enumerate(todo):
        chunk.append(d)
        if len(chunk) < args.chunk_docs and i < len(todo) - 1:
            continue
        items = []  # (doc_id, n, ids or the prompt text for the hf engine)
        empty = []
        for d2 in chunk:
            rows = [graphs[r["uid"]] for r in docs[d2]]
            good = good_of(rows, umr_variables)
            if not good:
                empty.append(d2)
                continue
            for n, prompt in P.doc_prompts(d2, good):
                items.append((d2, n, prompt))
        ts = time.time()
        if args.engine == "hf":
            gens = [(t, "stop") for _, t in hf.generate([(n, p) for _, n, p in items])]
        else:
            ids = [tok(p, add_special_tokens=False)["input_ids"][-max_len:] for _, _, p in items]
            allowed = [sorted(keep | set(x)) for x in ids]
            try:
                gens = vllm_generate(llm, "doclevel", adapter, ids, max_new, allowed)
            except Exception:
                return vllm_failed(out, "c_failed.flag", "generation")
        by_doc = {d2: [] for d2 in chunk}
        for (d2, n, _), (text, _) in zip(items, gens):
            by_doc[d2].append([n, text])
        append(out / "c_docs.jsonl", [{"doc_id": d2, "lines": by_doc[d2]} for d2 in chunk])
        n_done += len(chunk)
        n_prompts += len(items)
        note_time(out, "docs", time.time() - ts, len(items))
        print(
            f"[docs] {n_done}/{len(todo)} documents, {n_prompts} prompts, "
            f"{len(items) / max(time.time() - ts, 1e-6):.1f} prompts/s in this chunk, "
            f"{(time.time() - t0) / 60:.1f} min",
            flush=True,
        )
        chunk = []
        if out_of_time(t0, args):
            print("[docs] --max-hours reached, stopping cleanly", flush=True)
            break


def stage_docs_hf(args, out, cfg):
    """The documents the vLLM docs stage did not finish because vLLM failed, with the HF DocModel."""
    if not (out / "c_failed.flag").exists():
        print("[docs_hf] vLLM did not fail: nothing to do", flush=True)
        return
    args.engine = "hf"
    stage_docs(args, out, cfg)


def stage_align(args, out, cfg):
    docs, order = my_documents(args)
    graphs = sentence_graphs(out)
    ready = complete_docs(docs, order, graphs)
    have = {r["uid"] for r in read_jsonl(out / "b_align.jsonl")}
    todo = [r for d in ready for r in docs[d] if r["uid"] not in have]
    print(f"[align] {len(todo)} sentences", flush=True)
    if not todo:
        return
    from .sentence_stage import SentenceParser

    parser = SentenceParser(cfg["parser"])
    t0 = time.time()
    for s in range(0, len(todo), 64):
        part = todo[s : s + 64]
        texts = [graphs[r["uid"]]["text"] for r in part]
        gs = [graphs[r["uid"]]["graph"] for r in part]
        spans = parser._head_spans(texts, gs)
        res = [parser._result(t, g, spans[i] if spans else None) for i, (t, g) in enumerate(zip(texts, gs))]
        append(
            out / "b_align.jsonl",
            [{"uid": r["uid"], "tokens": x["tokens"], "align": x["align"],
              "align_source": x["align_source"], "gate_issues": x["gate_issues"]}
             for r, x in zip(part, res)],
        )
        print(f"[align] {s + len(part)}/{len(todo)}", flush=True)
        parser._free_memory(parser.device)
    note_time(out, "align", time.time() - t0, len(todo))


def stage_assemble(args, out, cfg):
    from .document import Pipeline

    docs, order = my_documents(args)
    graphs = sentence_graphs(out)
    aligned = {r["uid"]: r for r in read_jsonl(out / "b_align.jsonl")}
    lines = {r["doc_id"]: r["lines"] for r in read_jsonl(out / "c_docs.jsonl")}
    done = {r["doc_id"] for r in read_jsonl(out / "documents.jsonl")}
    kept = [x for x in read_jsonl(out / "sentences.jsonl") if x["doc_id"] in done]
    (out / "sentences.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in kept), encoding="utf-8"
    )
    P = Pipeline()
    t0, count = time.time(), 0
    with open(out / "sentences.jsonl", "a", encoding="utf-8") as fs, open(
        out / "documents.jsonl", "a", encoding="utf-8"
    ) as fd, open(out / "errors.jsonl", "a", encoding="utf-8") as fe:
        for d in order:
            rows = docs[d]
            if d in done or not all(r["uid"] in graphs and r["uid"] in aligned for r in rows):
                continue
            if d not in lines:
                continue  # the document-level stage has not reached it
            try:
                parsed = []
                for r in rows:
                    g, a = graphs[r["uid"]], aligned[r["uid"]]
                    parsed.append(
                        {"graph": g["graph"], "valid": g["graph"] is not None,
                         "gate_issues": a["gate_issues"], "tokens": a["tokens"], "align": a["align"],
                         "align_source": a["align_source"], "beam_retry": g["beam_retry"]}
                    )
                result = P.parse_document(
                    sentences=[r["text"] for r in rows], doc_id=d, parsed=parsed,
                    generated=[(n, t) for n, t in lines[d]],
                )
                assert len(result["sentences"]) == len(rows), "a sentence was dropped"
                srows = [sentence_row(d, r["uid"], s) for r, s in zip(rows, result["sentences"])]
                for r, s in zip(rows, srows):
                    s["decoder"] = graphs[r["uid"]]["decoder"]
                    if s["decoder"] == "hf_fallback":
                        s["flags"].append("hf_fallback")
                    fs.write(json.dumps(s, ensure_ascii=False) + "\n")
                fd.write(json.dumps(document_row(d, result, srows), ensure_ascii=False) + "\n")
                count += 1
            except Exception as e:
                fe.write(json.dumps({"doc_id": d, "error": f"{type(e).__name__}: {e}"[:500]}) + "\n")
                print(f"[assemble] {d} FAILED: {type(e).__name__}: {str(e)[:100]}", flush=True)
    note_time(out, "assemble", time.time() - t0, count)
    sents, dones = read_jsonl(out / "sentences.jsonl"), read_jsonl(out / "documents.jsonl")
    timing = json.loads((out / "timing.json").read_text()) if (out / "timing.json").exists() else {}
    summary = {
        "shard": args.shard,
        "documents_done": len(dones),
        "documents_in_shard": len(order),
        "sentences": len(sents),
        "no_valid_graph": sum(1 for s in sents if not s["valid"]),
        "beam_retry": sum(1 for s in sents if s["beam_retry"]),
        "hf_fallback": sum(1 for s in sents if s.get("decoder") == "hf_fallback"),
        "gate_issues_v2": sum(1 for s in sents if "gate_issues" in s["flags"]),
        "documents_with_validator_problems": sum(1 for d in dones if d["n_problems"]),
        "errors": len(read_jsonl(out / "errors.jsonl")),
        "stage_seconds": timing,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("[assemble]", json.dumps(summary), flush=True)


RUN = {
    "sentences": stage_sentences,
    "fallback": stage_fallback,
    "docs": stage_docs,
    "docs_hf": stage_docs_hf,
    "align": stage_align,
    "assemble": stage_assemble,
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--stage", default="all", choices=("all",) + STAGES)
    ap.add_argument("--limit-docs", type=int, default=0)
    ap.add_argument("--resume-from", default="")
    ap.add_argument("--max-hours", type=float, default=0)
    ap.add_argument("--gpu-memory", type=float, default=0.85, help="share of GPU memory for vLLM")
    ap.add_argument("--enforce-eager", action="store_true", help="no CUDA graphs (slower, safer)")
    ap.add_argument("--engine", default="vllm", choices=("vllm", "hf"),
                    help="hf = the existing HF decoders in the same stages (a test, or a fallback if vLLM fails)")
    ap.add_argument("--vllm-python", default="",
                    help="python of a separate venv with vllm (and transformers 4.x) for the vLLM stages; "
                    "the other stages use the python that runs this command")
    ap.add_argument("--prefix-caching", action="store_true",
                    help="vLLM prefix caching (off: its Triton prefix kernel fails on the T4, sm75)")
    ap.add_argument("--chunk-sentences", type=int, default=600)
    ap.add_argument("--chunk-docs", type=int, default=24)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.resume_from and Path(args.resume_from).resolve() != out.resolve():
        import shutil

        for name in ("a_sentences.jsonl", "a_fallback.jsonl", "c_docs.jsonl", "b_align.jsonl",
                     "sentences.jsonl", "documents.jsonl", "errors.jsonl", "timing.json"):
            old = Path(args.resume_from) / name
            if old.exists() and not (out / name).exists():
                shutil.copy(old, out / name)
    if args.stage != "all":
        RUN[args.stage](args, out, load_cfg())
        return
    # one process per stage; a stage that fails stops the run (the files keep what was done)
    passed, skip = [], False
    for a in sys.argv[1:]:
        if skip:
            skip = False
        elif a == "--stage":
            skip = True
        elif not a.startswith("--stage="):
            passed.append(a)
    (out / "logs").mkdir(exist_ok=True)
    for stage in STAGES:
        t = time.time()
        print(f"[vllm_run] stage {stage}", flush=True)
        python = sys.executable
        if args.vllm_python and args.engine == "vllm" and stage in ("sentences", "docs"):
            python = args.vllm_python
        cmd = [python, "-m", "pipeline.vllm_run", *passed, "--stage", stage]
        code, tail = run_logged(cmd, out / "logs" / f"{stage}.log")
        print(f"[vllm_run] stage {stage} finished (exit {code}) in {(time.time() - t) / 60:.1f} min", flush=True)
        if code:
            print(f"[vllm_run] last lines of {out / 'logs' / (stage + '.log')}:\n" + "\n".join(tail), flush=True)
            if stage in ("sentences", "docs") and args.engine == "vllm":
                # the process died (not a Python error we could catch): the HF stages take over
                flag = {"sentences": "a_failed.flag", "docs": "c_failed.flag"}[stage]
                (out / flag).write_text(f"the vLLM {stage} process exited with {code}\n")
                continue
            sys.exit(code)


def run_logged(cmd, log_path, keep=60):
    """Run a command, show its output as it comes, and write it to a log file (appended, so a resumed
    run keeps the earlier text). -> (exit code, last `keep` lines)."""
    tail = []
    with open(log_path, "a", encoding="utf-8") as log:
        log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} $ {' '.join(cmd)}\n")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in p.stdout:
            print(line, end="", flush=True)
            log.write(line)
            log.flush()
            tail = (tail + [line.rstrip()])[-keep:]
        code = p.wait()
        log.write(f"=== exit {code}\n")
    return code, tail


if __name__ == "__main__":
    main()
