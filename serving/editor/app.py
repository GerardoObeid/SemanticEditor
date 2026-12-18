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

import hashlib, os, sys, threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional, Union
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
sys.path.insert(0, str(ROOT))
from graph_editing.graph.doc_graph import DocGraph  # noqa: E402
from graph_editing.apply import ApplyError, apply_changes, insert_state  # noqa: E402
from graph_editing.preview import build_document, content_hash, preview  # noqa: E402
from graph_editing.routing.entities import prompt_entities  # noqa: E402
from graph_editing.routing.index import GraphIndex  # noqa: E402
from graph_editing.routing.router import route  # noqa: E402

LOCK = threading.Lock()
SHARED = {"model": None, "writer": None, "writer_tried": False}
INDEXES = OrderedDict()  # documents seen recently -> their index (the embeddings are the slow part)
INDEX_CACHE_SIZE = 8
WRITER_MODEL = os.environ.get("EDITOR_WRITER", "Qwen/Qwen3-1.7B")  # "" = no model writes text


def get_writer():
    """The small language model that writes the new words of an event (None when switched off or when
    it cannot be loaded: the preview then has no text for those edits)."""
    if not SHARED["writer_tried"]:
        SHARED["writer_tried"] = True
        if WRITER_MODEL:
            try:
                from graph_editing.writer import QwenWriter

                SHARED["writer"] = QwenWriter(WRITER_MODEL)
            except Exception:
                SHARED["writer"] = None
    return SHARED["writer"]


def index_for(document):
    """The index of this document: built once (bge embeddings of every sentence), then reused while
    the same sentences come back, which is what an editing session does."""
    key = hashlib.sha1(
        "\n".join(f"{s.text}\t{s.graph}" for s in document.sentences).encode()
    ).hexdigest()
    if key not in INDEXES:
        ix = GraphIndex([document], cache=False)
        ix.retrieval = "hybrid"
        if SHARED["model"] is not None:
            ix._model = SHARED["model"]
        ix.dense_ready()
        SHARED["model"] = ix._model
        INDEXES[key] = ix
        while len(INDEXES) > INDEX_CACHE_SIZE:
            INDEXES.popitem(last=False)
    INDEXES.move_to_end(key)
    return INDEXES[key]


def warm_up():
    """Load every model once at start, so the first request is as fast as the others."""
    with LOCK:
        index_for(
            DocGraph.from_pairs("warm", [("A test sentence.", "(a / test-01 :aspect state)")])
        )
        prompt_entities("Replace Anna with Maria")
        get_writer()


@asynccontextmanager
async def lifespan(app):
    warm_up()
    yield


app = FastAPI(title="UMR edit locator (local)", lifespan=lifespan)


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
    version: Optional[str] = (
        None  # opaque: echoed in the answer, so the caller can tell the document moved
    )
    prompt_graph: Optional[str] = (
        None  # the caller's parse of `prompt`: the prompt is then read from its graph
    )


class ApplyIn(BaseModel):
    sentences: List[PreviewSent]
    analysis: Optional[dict] = None
    accepted: List[
        dict
    ]  # [{index, op: {tool, node, args}, text_patches: [{span, old, new}]}] from a preview
    version: Optional[str] = None
    document_hash: Optional[str] = (
        None  # the `document_hash` of the preview: 409 if the document differs
    )


class InsertIn(BaseModel):
    sentences: List[PreviewSent]
    analysis: Optional[dict] = None
    after: int  # the new sentence follows this one (-1: at the start)
    text: str
    graph: str  # the parse of `text` made by the caller's parser
    id: Optional[str] = None
    version: Optional[str] = None
    document_hash: Optional[str] = None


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
        result = preview(
            document,
            body.prompt,
            index_for(document),
            body.operations,
            entities=prompt_entities,
            writer=get_writer(),
            prompt_graph=body.prompt_graph,
        )
    result["version"] = body.version
    return result


def _document(body):
    if not body.sentences:
        raise HTTPException(422, "no sentences")
    if len(body.sentences) > 400:
        raise HTTPException(413, "too many sentences (max 400)")
    document = build_document([s.model_dump() for s in body.sentences], body.analysis)
    broken = [i for i, s in enumerate(document.sentences) if s.pg is None]
    if broken:
        raise HTTPException(422, f"the graph of sentences {broken} does not parse")
    if body.document_hash and body.document_hash != content_hash(document):
        raise HTTPException(
            409, "DOCUMENT_CHANGED: the document is not the one the preview was made for"
        )
    return document


def _answer(result, body):
    """The new state, with the version echoed and the hash of the document as it is now."""
    after = build_document(result["sentences"], result["analysis"])
    result["version"] = body.version
    result["document_hash"] = content_hash(after)
    return result


@app.post("/apply")
def apply_edit(body: ApplyIn):
    """Makes the previews the user accepted and returns the NEW state of the document (all sentences with
    text, graph, words and alignment, and the analysis). It stores nothing: the caller saves the answer
    in one transaction and keeps the old version for an undo. See graph_editing/apply.py."""
    document = _document(body)
    try:
        with LOCK:
            return _answer(apply_changes(document, body.analysis, body.accepted), body)
    except ApplyError as error:
        raise HTTPException(422, str(error))


@app.post("/insert")
def insert_edit(body: InsertIn):
    """Adds a sentence the user wrote, given the graph the caller's parser made for it: new variables,
    alignment and the links that can be settled. Same answer as /apply, plus `new_index`. Stores nothing.
    """
    document = _document(body)
    try:
        with LOCK:
            return _answer(
                insert_state(document, body.analysis, body.after, body.text, body.graph, body.id),
                body,
            )
    except ApplyError as error:
        raise HTTPException(422, str(error))
