"""Local parser service for the platform (its GraphParser HTTP adapter: POST /parse {text,
sentences[]} -> {results: [{index, penman, nodes, edges, ...}]}).
    serving/run_parser.sh            (127.0.0.1:8101, one worker: the model is loaded once and stays
    in memory, about 3-4 GB)
Extra optional fields per result: valid, gate_issues (check.py, structure only), tokens, align
([variable, first_token, last_token]), parser (model label), seconds_per_sentence.
A sentence with no valid graph comes back with valid=false, penman "" and empty nodes/edges: the
platform must not show it as parsed. The model label and adapter come from serving/models.json.
"""

import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import ParserEngine, ROOT
from graph_shape import to_nodes_edges
from pipeline.sentences import split_sentences

E = {}


@asynccontextmanager
async def lifespan(app):
    E["engine"] = ParserEngine()  # loads Qwen + adapter once, at start
    from pipeline import Pipeline

    E["pipeline"] = Pipeline(
        sentence_parser=E["engine"]
    )  # shares the loaded parser; the document-level model loads on the first /parse_document call
    yield


app = FastAPI(title="UMR parser (local)", lifespan=lifespan)


class ParseIn(BaseModel):
    text: str = ""
    sentences: Optional[List[str]] = None


@app.get("/health")
def health():
    e = E.get("engine")
    c = e.cfg if e else {}
    return {
        "ready": bool(e and e.ready),
        "model": c.get("label"),
        "base": c.get("base"),
        "adapter": c.get("adapter"),
        "device": str(e.device) if e else None,
    }


@app.post("/parse")
def parse(body: ParseIn):
    e = E.get("engine")
    if not e or not e.ready:
        raise HTTPException(503, "model not loaded")
    sents = body.sentences
    if not sents:

        sents = split_sentences(body.text)
    sents = [s.strip() for s in sents if s and s.strip()]
    if not sents:
        raise HTTPException(422, "no sentences")
    if len(sents) > 200:
        raise HTTPException(413, "too many sentences (max 200 per call)")
    res = e.parse(sents)
    out = []
    for i, r in enumerate(res):
        nodes, edges = ([], [])
        if r["graph"]:
            try:
                nodes, edges = to_nodes_edges(r["graph"])
            except Exception:
                r["valid"] = False
                r["gate_issues"] = r["gate_issues"] + ["shape_error"]
                r["graph"] = None
        out.append(
            {
                "index": i,
                "penman": r["graph"] or "",
                "nodes": nodes,
                "edges": edges,
                "valid": r["valid"],
                "gate_issues": r["gate_issues"],
                "tokens": r["tokens"],
                "align": r["align"],
                "parser": e.cfg["label"],
                "seconds_per_sentence": r["seconds_per_sentence"],
            }
        )
    return {"results": out}


class DocIn(BaseModel):
    text: str = ""
    sentences: Optional[List[str]] = None
    doc_id: str = "doc"
    doclevel: bool = True  # false: sentence graphs and alignments only


@app.post("/parse_document")
def parse_document(body: DocIn):
    """raw text -> the three UMR layers: per sentence graph (+ nodes/edges for the platform), word
    alignments; document-level links (modal, temporal, coref, same_event, relation) and the UMR
    text.
    The document-level links come from a model trained on SILVER annotation: a prediction, not gold.
    Max 60 sentences per call.
    """
    p = E.get("pipeline")
    if not p:
        raise HTTPException(503, "pipeline not loaded")
    sents = [s.strip() for s in (body.sentences or []) if s and s.strip()]
    if not sents:
        sents = split_sentences(body.text)
    if not sents:
        raise HTTPException(422, "no text")
    if len(sents) > 60:
        raise HTTPException(413, "too many sentences (max 60 per call)")
    r = p.parse_document(sentences=sents, doc_id=body.doc_id, doclevel=body.doclevel)
    for row in r["sentences"]:
        row["penman"] = row.pop("graph") or ""
        row["nodes"], row["edges"] = [], []
        if row["penman"]:
            try:
                row["nodes"], row["edges"] = to_nodes_edges(row["penman"])
            except Exception:
                row["valid"] = False
                row["gate_issues"] = row["gate_issues"] + ["shape_error"]
    return r
