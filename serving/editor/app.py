"""Local service: WHERE an edit request acts in a document (the router of graph_editing/, no LLM,
nothing is edited).
    serving/run_editor.sh           (127.0.0.1:8102, one worker; bge-base embeddings on CPU are
    loaded once)
POST /locate {prompt, sentences: [{text, penman}] | [text, ...]}  ->  {edits: [{tool, request,
confidence, alternatives, needs_clarification, notes,
   grounded: [{span, kind, item, score, nodes}], novel: [span], targets: [{index, role, score,
   reasons, nodes: [variable]}], sites: [{index, var, concept}], preserve: [index]}], notes, source}
`targets` are the relevant sentences (role direct = named by the prompt, linked = reached through
document links, which /locate does not receive (use /preview), anchor = where to insert) and `nodes`
the matched node variables of each: this is the relevant subgraph. `index` is the position in the
`sentences` you sent. Variables are the PENMAN variables of that sentence.
Sentences with a graph that does not parse are kept in the index (their text only) and reported in
`skipped`.

POST /preview {prompt, sentences: [{text, penman, id?, alignment?: {var: [first, last]}}],
analysis?: {temporal, modal, coref, same_event | sameEvent}, operations?: [{tool, index, node,
args}]}  ->  the /locate answer for each edit (with the links of `analysis`, so sentences reached by
coreference / temporal / modal links appear as role "linked") plus, per edit, "preview_status"
(ready | no_match | needs_arguments) and "previews": [{index, sid, var, concept, before: {graph,
text}, after: {graph, text | null}, text_patch: {span, old} | null, report: {ok, notes}}] for the
tools whose arguments are read from the prompt (change_name, set_quantity), and
"operation_previews" for the explicit `operations` (graph only). Read-only: "applied" is always
false. Variables must be unique across the document.
"""

import os, sys, threading
from pathlib import Path
from typing import Dict, List, Optional, Union
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
sys.path.insert(0, str(ROOT))
from graph_editing.graph.doc_graph import DocGraph  # noqa: E402
from graph_editing.preview import build_document, preview  # noqa: E402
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


class PreviewSent(BaseModel):
    text: str
    penman: str
    id: Optional[str] = None
    alignment: Optional[Dict[str, List[int]]] = (
        None  # {var: [first, last]}, 1-based, [0, 0] = no word
    )


class PreviewIn(BaseModel):
    prompt: str
    sentences: List[PreviewSent]  # variables must be unique across the document (s2c, s3p ...)
    analysis: Optional[dict] = None  # {temporal, modal, coref, same_event | sameEvent}: the links
    operations: Optional[List[dict]] = None  # [{tool, index, node, args}]: explicit graph changes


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


@app.post("/preview")
def preview_edit(body: PreviewIn):
    """Read-only: the router's answer for the prompt on this document plus, for a name or number
    change, the edited graph and text of each affected sentence next to the original. Nothing is
    saved or applied ("applied": false). See graph_editing/preview.py for the response."""
    if not body.prompt.strip():
        raise HTTPException(422, "empty prompt")
    if not body.sentences:
        raise HTTPException(422, "no sentences")
    if len(body.sentences) > 400:
        raise HTTPException(413, "too many sentences (max 400)")
    document = build_document([s.model_dump() for s in body.sentences], body.analysis)
    broken = [i for i, s in enumerate(document.sentences) if s.pg is None]
    if broken:
        raise HTTPException(422, f"the graph of sentences {broken} does not parse")
    with LOCK:
        ix = GraphIndex([document], cache=False)
        ix.retrieval = "hybrid"
        if SHARED["model"] is not None:
            ix._model = SHARED["model"]
        ix.dense_ready()
        SHARED["model"] = ix._model
        return preview(document, body.prompt, ix, body.operations)
