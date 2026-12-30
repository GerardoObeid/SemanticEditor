"""PropBank frame lookup for the platform (read-only, port 8103).

Wraps propbank/retriever.py: candidate rolesets by lemma, semantic top-k over the frame
index, and the role schema of each. The model is loaded once at start-up.

Run from the repo root:
  venv/bin/python -m uvicorn app:app --app-dir serving/frames --port 8103
"""
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
# the dataset's structure gate (imported, never modified): dataset/code/v2
sys.path.insert(0, str(ROOT / "dataset" / "code" / "v2"))

state = {}


@asynccontextmanager
async def lifespan(_app):
    import faiss  # noqa: F401  (faiss must be imported before torch)
    from propbank.retriever import PropBankRetriever

    state["retriever"] = PropBankRetriever()
    yield
    state.clear()


app = FastAPI(title="PropBank frames (local, read-only)", lifespan=lifespan)


def shape(frame):
    return {
        "id": frame["frame_id"],
        "lemma": frame.get("lemma"),
        "name": frame.get("name"),
        "roles": frame.get("roles_detail") or {},
        "aliases": [a[1] if isinstance(a, list) and len(a) > 1 else str(a) for a in frame.get("aliases") or []],
    }


@app.get("/health")
def health():
    r = state.get("retriever")
    return {"ok": r is not None, "frames": len(r.frames_list) if r else 0}


@app.get("/lookup")
def lookup(
    lemma: Optional[str] = Query(None, max_length=80),
    text: Optional[str] = Query(None, max_length=600),
    k: int = Query(8, ge=1, le=25),
):
    """`lemma`: rolesets listed for that lemma. `text`: semantic top-k (span + sentence)."""
    r = state.get("retriever")
    if r is None:
        raise HTTPException(503, "retriever not loaded")
    if not lemma and not text:
        raise HTTPException(422, "give lemma or text")
    candidates = [shape(f) for f in r.get_candidate_frames_for_word(lemma)] if lemma else []
    semantic = [{"score": round(s, 4), **shape(f)} for s, f in r.query(text, k)] if text else []
    return {"candidates": candidates, "semantic": semantic}


@app.get("/frame/{frame_id}")
def frame(frame_id: str):
    r = state.get("retriever")
    f = r.get_frame_schema(frame_id) if r else None
    if f is None:
        raise HTTPException(404, "unknown frame")
    return shape(f)


class GateIn(BaseModel):
    old_graph: str
    new_graph: str
    text: Optional[str] = None


@app.post("/gate")
def gate(body: GateIn):
    """Would the project gate accept `new_graph` as a replacement of `old_graph`? `ok` is the answer of
    the merge test (dataset/code/v2 apply_lemma00_sent.why_bad); `issues` are the gate codes of the new
    graph and `already` those the old graph had, so a problem that was there before is shown without
    blocking. `warnings` are soft flags, never blocking. Nothing is stored."""
    import check_v2 as G
    from apply_lemma00_sent import why_bad

    if len(body.new_graph) > 60000 or len(body.old_graph) > 60000:
        raise HTTPException(413, "graph too long")
    reason = why_bad(body.old_graph, body.new_graph)
    issues = G.check(body.new_graph)
    already = G.check(body.old_graph)
    warnings = []
    if body.text and "decode_error" not in issues:
        try:
            warnings = list(G.flags(body.new_graph, body.text))
        except Exception:  # soft warnings must never break the answer
            warnings = []
    return {
        "ok": reason is None,
        "reason": (reason.strip() if reason else None),
        "issues": issues,
        "already": already,
        "warnings": warnings,
    }
