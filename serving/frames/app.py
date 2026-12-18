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

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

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
