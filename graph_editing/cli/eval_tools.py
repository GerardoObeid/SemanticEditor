"""Held-out evaluation (data/eval_prompts.jsonl: 2 prompts written by the user, the rest and ALL
labels by the assistant; indicative only, NOT a benchmark).
    venv/bin/python -m graph_editing.cli.eval_tools [--retrieval lexical|grounded|hybrid] [--verbose] [--llm qwen2.5:3b]
Each prompt runs on its own document (dataset: graphs, links, alignments) through the full router. Reports
  tool    top-1 (the chosen tool is in the prompt's list of acceptable tools) and top-3 (an
  acceptable tool among the best 3)
  sentences  on the labeled prompts: recall and precision of the target sentences against the
  expected ones ('all' = whole document), and whether
             the best-ranked target is an expected sentence"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.graph import dataset
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.router import LLM_BELOW, route


def evaluate(retrieval="hybrid", llm=None, verbose=False, out=print, stages=("filter", "tool")):
    rows = [
        json.loads(l)
        for l in open(Path(__file__).resolve().parents[1] / "data" / "eval_prompts.jsonl")
    ]
    idx = {}
    top1 = top3 = low = low_ok = 0
    rec, prec, first, nl = [], [], 0, 0
    spec = (
        []
        # (recall, precision, first-is-expected) on prompts whose expected set is specific (not 'all')
    )
    for r in rows:
        if r["doc"] not in idx:
            doc = dataset.load_document(r["doc"])
            ix = GraphIndex([doc])
            ix.retrieval = retrieval
            idx[r["doc"]] = (doc, ix)
        doc, ix = idx[r["doc"]]
        e = route(doc, r["prompt"], llm=llm, index=ix, stages=stages).edits[0]
        ok = e.tool in r["tools"]
        in3 = ok or any(t in r["tools"] for t, _ in e.alternatives[:2])
        top1 += ok
        top3 += in3
        if e.confidence < LLM_BELOW:
            low += 1
            low_ok += ok
        line = f"{'ok ' if ok else ('top3' if in3 else 'BAD')} {e.tool:18} conf {e.confidence:.2f} want {r['tools']}  {r['prompt'][:60]!r}"
        if "sentences" in r:
            exp = (
                set(range(len(doc.sentences)))
                if r["sentences"] == "all"
                else {k - 1 for k in r["sentences"]}
            )
            # the labels use the ids the sentences had before the dataset was renumbered (source_id)
            by_id = {}
            for s in doc.sentences:
                number = re.search(r"-s(\d+)$", s.source_id or s.sid)
                if number:
                    by_id[int(number.group(1))] = s.idx
            exp = (
                set(range(len(doc.sentences)))
                if r["sentences"] == "all"
                else {by_id[k] for k in r["sentences"] if k in by_id}
            )
            got = {t.sent_idx for t in e.targets}
            if exp and got:
                tp = len(got & exp)
                rec.append(tp / len(exp))
                prec.append(tp / len(got))
                nl += 1
                best = max(e.targets, key=lambda t: t.score).sent_idx
                first += best in exp
                if r["sentences"] != "all":
                    spec.append((rec[-1], prec[-1], best in exp))
                line += f"   sent R{rec[-1]:.2f} P{prec[-1]:.2f}"
                if rec[-1] < 1 or prec[-1] < 0.6:

                    def sid(ids):
                        return sorted(int(doc.sentences[k].sid.split("-s")[1]) for k in ids)

                    line += f"\n        expected {sid(exp) if len(exp) < 12 else 'all'}  got {sid(got) if len(got) < 12 else str(len(got)) + ' sentences'}"
            elif exp:
                rec.append(0.0)
                prec.append(0.0)
                nl += 1
                line += "   sent: no targets"
        if (
            verbose
            or not ok
            or ("sentences" in r and "R" in line and (rec[-1] < 1 or prec[-1] < 0.6))
        ):
            out(line)
    n = len(rows)
    out(
        f"[{retrieval}] tool top-1 {top1}/{n} = {top1 / n:.2f}, top-3 {top3}/{n} = {top3 / n:.2f}  |  sentences ({nl} labeled prompts): "
        f"recall {sum(rec) / nl:.2f}, precision {sum(prec) / nl:.2f}, best-ranked target is expected {first}/{nl}  (n is tiny: +-0.08 is noise)"
    )
    if spec:
        out(
            f"    only the {len(spec)} prompts with a specific expected set: recall {sum(x[0] for x in spec) / len(spec):.2f}, precision {sum(x[1] for x in spec) / len(spec):.2f}, best-ranked is expected {sum(x[2] for x in spec)}/{len(spec)}"
        )
    out(
        f"    confidence < {LLM_BELOW}: {low} prompts, {low_ok} right;  >= {LLM_BELOW}: {n - low} prompts, {top1 - low_ok} right"
    )
    return {
        "spec": spec,
        "top1": top1 / n,
        "top3": top3 / n,
        "recall": sum(rec) / nl,
        "precision": sum(prec) / nl,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--retrieval", choices=["lexical", "grounded", "hybrid", "dense", "all"], default="hybrid"
    )
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--llm", metavar="MODEL", help="an Ollama model")
    ap.add_argument(
        "--writer",
        metavar="MODEL",
        help="a local Qwen from the Hugging Face cache, e.g. Qwen/Qwen3-1.7B",
    )
    ap.add_argument("--llm-stages", default="", help="filter and/or tool (required with --llm)")
    a = ap.parse_args()
    llm = None
    if (a.llm or a.writer) and not a.llm_stages:
        sys.exit("--llm and --writer need --llm-stages filter and/or tool")
    if a.writer:
        from graph_editing.writer import QwenWriter, as_llm

        llm = as_llm(QwenWriter(a.writer))
    elif a.llm:
        from graph_editing.routing.tool_select import ollama_llm

        llm = ollama_llm(a.llm, max_tokens=60)
    for mode in (
        ["lexical", "grounded", "hybrid", "dense"] if a.retrieval == "all" else [a.retrieval]
    ):
        evaluate(mode, llm, a.verbose, stages=tuple(a.llm_stages.split(",")))


if __name__ == "__main__":
    main()
