"""Local service: WHERE an edit request acts in a document (the router of graph_editing/, no LLM,
nothing is edited).
    serving/run_editor.sh           (127.0.0.1:8102, one worker; bge-base embeddings on CPU are
    loaded once)
POST /locate {prompt, sentences: [{text, penman}] | [text, ...]}  ->  {edits: [{tool, request,
confidence, alternatives, needs_clarification, notes,
   grounded: [{span, kind, item, score, nodes}], novel: [span], targets: [{index, role, score,
   reasons, nodes: [variable]}], sites: [{index, var, concept}], preserve: [index]}], notes, source}
`targets` are the relevant sentences (role direct = named by the prompt, linked = reached through
document links, which do not exist yet, anchor = where to insert) and `nodes` the matched node
variables of each:
this is the relevant subgraph. `index` is the position in the `sentences` you sent. Variables are
the PENMAN variables of that sentence. No document-level links exist yet, so no sentence is reached
by coreference/temporal/modal.
Sentences with a graph that does not parse are kept in the index (their text only) and reported in
`skipped`.
"""

import os, sys, threading
from pathlib import Path
from typing import List, Optional, Union
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
sys.path.insert(0, str(ROOT))
from graph_editing.graph.doc_graph import DocGraph  # noqa: E402
from graph_editing.routing.index import GraphIndex  # noqa: E402
from graph_editing.routing.router import route  # noqa: E402

app = FastAPI(title="UMR edit locator (local)")
LOCK = threading.Lock()
SHARED = {"model": None}


class Sent(BaseModel):
    text: str
    penman: str = ""


class LocateIn(BaseModel):
    prompt: str
    sentences: List[Union[Sent, str]]


@app.get("/health")
def health():
    return {
        "ready": True,
        "router": "graph_editing/routing/router.py",
        "retrieval": "hybrid",
        "llm": None,
        "embedding_loaded": SHARED["model"] is not None,
    }


@app.post("/locate")
def locate(body: LocateIn):
    if not body.prompt.strip():
        raise HTTPException(422, "empty prompt")
    if not body.sentences:
        raise HTTPException(422, "no sentences")
    if len(body.sentences) > 400:
        raise HTTPException(413, "too many sentences (max 400)")
    pairs, skipped = [], []
    for i, s in enumerate(body.sentences):
        text, graph = (s, "") if isinstance(s, str) else (s.text, s.penman)
        pairs.append(
            (text, graph or "(a / thing)")
        )  # a placeholder graph keeps the position; its text is still searched
        if not graph:
            skipped.append(i)
    with LOCK:
        doc = DocGraph.from_pairs("doc", pairs)
        for i in range(len(doc.sentences)):
            if doc.sentences[i].pg is None and i not in skipped:
                skipped.append(i)
        ix = GraphIndex([doc], cache=False)
        ix.retrieval = "hybrid"
        if SHARED["model"] is not None:
            ix._model = SHARED["model"]
        ix.dense_ready()
        SHARED["model"] = ix._model
        plan = route(doc, body.prompt, index=ix)
    out = []
    for e in plan.edits:
        out.append(
            {
                "tool": e.tool,
                "request": e.request,
                "confidence": e.confidence,
                "alternatives": [{"tool": a, "score": s} for a, s in e.alternatives],
                "needs_clarification": e.needs_clarification,
                "notes": e.notes,
                "grounded": e.grounded,
                "novel": e.novel,
                "targets": [
                    {
                        "index": t.sent_idx,
                        "role": t.role,
                        "score": round(t.score, 3),
                        "reasons": t.reasons,
                        "nodes": t.nodes,
                    }
                    for t in e.targets
                ],
                "sites": [
                    {"index": x.sent_idx, "var": x.var, "concept": x.concept} for x in e.sites
                ],
                "preserve": list(e.preserve),
            }
        )
    return {
        "edits": out,
        "notes": plan.notes,
        "source": plan.source,
        "skipped": sorted(set(skipped)),
    }
