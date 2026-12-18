"""Given a prompt, suggest the TYPE of edit and the AFFECTED sentences of a document. Nothing is
edited and no LLM is called.

    venv/bin/python -m graph_editing.cli.suggest --list                                             # the 200 documents of our dataset
    venv/bin/python -m graph_editing.cli.suggest "Replace Mousepox with smallpox" --doc d0025       # --doc chooses which text runs
    venv/bin/python -m graph_editing.cli.suggest --doc d0025                                        # interactive: one prompt per line, index built once
    options: --retrieval lexical|grounded|hybrid (default hybrid)  --all (every text, document
    inferred)  --llm MODEL  --json  --top N

Pipeline: prompt -> requests -> tools ranked by meaning (embeddings) -> entities/frames of the
prompt GROUNDED in the graph (spaCy + similarity) ->
sentences scored from the groundings (+ sentence similarity) -> nodes where each tool can act
-> document links (if any) -> linked sentences; everything else = preserve. No keyword rules.
"""

import argparse
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
from graph_editing.graph import dataset
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.router import route
from graph_editing.routing.tools import TOOLS


def show(plan, doc, top=8, ix=None):
    print(
        f"\ndoc {doc.doc_id}  ({len(doc.sentences)} sentences)  prompt: {plan.prompt!r}  [{plan.source}]"
    )
    for n in plan.notes:
        print("  note:", n)
    for e in plan.edits:
        t = TOOLS[e.tool]
        print(f"\n  TOOL {e.tool}  ({t.level}, effect: {t.effect})  confidence {e.confidence}")
        print(f"       {t.summary}")
        if e.alternatives:
            print("       alternatives:", ", ".join(f"{a} {s}" for a, s in e.alternatives))
        for n in e.notes:
            print("       note:", n)
        if e.grounded or e.novel:
            print(
                "       grounded: "
                + ", ".join(
                    f"{g['span']!r}->{g['kind']}:{g['item']} ({g['score']}{', ' + g['role'] if g.get('role') else ''})"
                    for g in e.grounded[:8]
                )
                + ("" if not e.novel else f"   NEW (not in the text): {', '.join(e.novel)}")
            )
        if e.needs_clarification:
            print("  ASK:", e.needs_clarification)
        for tg in e.targets[:top]:
            s = doc.sentences[tg.sent_idx]
            print(f"    {s.sid or tg.sent_idx:>10} {tg.role:6} {s.text[:78]!r}")
            print(f"{'':15}{', '.join(tg.reasons[:4])}")
        if len(e.targets) > top:
            print(f"    ... {len(e.targets) - top} more targets")
        if e.sites:
            print(
                "    sites:",
                ", ".join(
                    f"{doc.sentences[x.sent_idx].sid or x.sent_idx}:{x.var}({x.concept})"
                    for x in e.sites[:10]
                )
                + (" ..." if len(e.sites) > 10 else ""),
            )
        print(f"    preserve verbatim: {len(e.preserve)} sentences")


def load_texts(doc, all_docs):
    """The document to run on, with its alignments and document-level links, or with --all every
    document of the dataset in one index (the document is then inferred from the prompt)."""
    if all_docs:
        return dataset.load_documents()
    try:
        document = dataset.load_document(doc)
    except KeyError as error:
        sys.exit(error.args[0])
    return {document.doc_id: document}


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("prompt", nargs="?")
    ap.add_argument("--doc", help="which text runs, e.g. d0025 (see --list)")
    ap.add_argument(
        "--all",
        action="store_true",
        help="load every text into one index and infer the document from the prompt",
    )
    ap.add_argument("--list", action="store_true", help="list the available texts")
    ap.add_argument(
        "--retrieval",
        choices=["lexical", "grounded", "hybrid", "dense"],
        default="hybrid",
        help="how sentences are found: lexical = word matching (baseline); grounded = entities/frames grounded in the graph; hybrid = grounded + sentence similarity",
    )
    ap.add_argument(
        "--no-dense",
        action="store_true",
        help="no embedding model at all (tool ranking then unavailable: use only with --llm)",
    )
    ap.add_argument("--json", action="store_true")
    ap.add_argument(
        "--llm",
        metavar="MODEL",
        help="a very light local model (Ollama, e.g. qwen2.5:1.5b) that filters the retrieved sentences and, when unsure, picks the tool",
    )
    ap.add_argument(
        "--llm-stages",
        default="",
        help="which stages use the model: filter (keep/drop retrieved sentences), tool (tool choice when the classifier is unsure). OFF unless named: both measured WORSE than no model (see README)",
    )
    ap.add_argument("--top", type=int, default=8)
    a = ap.parse_args()
    if a.list:
        for doc_id in dataset.document_ids():
            d = dataset.load_document(doc_id, align=False)
            print(
                f"{d.doc_id}  {len(d.sentences):3} sentences  {len(d.links):4} links  "
                f"{d.sentences[0].text[:60]!r}"
            )
        return
    if not a.doc and not a.all:
        sys.exit("choose the text with --doc <id> (see --list), or --all")
    t0 = time.time()
    docs = load_texts(a.doc, a.all)
    ix = GraphIndex(list(docs.values()), dense=False if a.no_dense else None)
    ix.retrieval = a.retrieval
    ix.dense_ready()
    if not a.json:
        mode = (
            "embeddings on"
            if ix.emb is not None
            else "NO embeddings"
            + (f" ({ix.dense_error})" if getattr(ix, "dense_error", "") else "")
        )
        print(
            f"texts: {', '.join(docs)}  ({len(ix.sents)} sentences)  retrieval: {a.retrieval}  {mode}  ready in {time.time() - t0:.1f}s"
        )
    llm = None
    if a.llm and not a.llm_stages:
        sys.exit(
            "--llm needs --llm-stages filter and/or tool (both are opt-in: they measured worse than no model, see README)"
        )
    if a.llm:
        from graph_editing.routing.tool_select import ollama_llm

        llm = ollama_llm(a.llm, max_tokens=60)

    def run(prompt):
        doc = docs[a.doc] if a.doc else docs[ix.best_doc(prompt)]
        plan = route(doc, prompt, llm=llm, index=ix, stages=tuple(a.llm_stages.split(",")))
        print(plan.to_json(indent=1)) if a.json else show(plan, doc, a.top)

    if a.prompt:
        run(a.prompt)
    else:
        print("one prompt per line, empty line to quit")
        while line := input("> ").strip():
            run(line)


if __name__ == "__main__":
    main()
