#!/usr/bin/env python3
"""Build the read-only dataset bundle that the platform's Dataset tab serves.

Reads our dataset files (datasetGeneration/data/...) and writes one JSON file:
    platform/apps/api/data/dataset-bundle.json

Per document: its sentences, each with the PENMAN graph, the graph projected to
nodes and edges (the same shape the editor shows), the word alignment when the
parser produced one, and the document-level annotation when one exists.

Nothing here changes the source files. Re-run after the dataset changes:
    venv/bin/python platform/tools/build_dataset_bundle.py
"""
import glob
import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import penman

logging.getLogger("penman").setLevel(logging.ERROR)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "datasetGeneration" / "data"
OUT = ROOT / "platform" / "apps" / "api" / "data" / "dataset-bundle.json"

ENTITY_CONCEPTS = {
    "person", "organization", "city", "country", "state", "nation", "continent",
    "river", "mountain", "company", "university", "date-entity", "monetary-quantity",
    "thing", "animal", "planet", "language", "religious-group", "ethnic-group",
}
EVENT = re.compile(r"-\d\d$")


def project(graph: str):
    """PENMAN -> (nodes, edges) in the platform's graph shape."""
    g = penman.decode(graph)
    nodes, edges, seen = [], [], set()
    concept = {}
    for src, role, tgt in g.triples:
        if role == ":instance":
            concept[src] = tgt
    has_name = {src for src, role, _ in g.triples if role == ":name"}
    for src, role, tgt in g.triples:
        if role == ":instance" and tgt is None:
            concept[src] = None
    for var, label in concept.items():
        label = label or "?"
        if var == g.top:
            kind = "root"
        elif EVENT.search(label):
            kind = "event"
        elif label in ENTITY_CONCEPTS or var in has_name:
            kind = "entity"
        else:
            kind = "concept"
        nodes.append({"id": var, "label": label, "kind": kind})
        seen.add(var)
    for src, role, tgt in g.triples:
        if role == ":instance" or src not in seen:
            continue
        if tgt in seen:
            edges.append({"from": src, "to": tgt, "role": role})
        else:
            # a constant value (a string, a number, an attribute value): an attribute node
            aid = f"{src}{role}{len(nodes)}"
            nodes.append({"id": aid, "label": str(tgt).strip('"'), "kind": "attribute"})
            seen.add(aid)
            edges.append({"from": src, "to": aid, "role": role})
    return nodes, edges


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def alignments_for(align, tokens):
    """[[node, start, end], ...] with 1-based word positions over `tokens`; 0 = no word."""
    words = tokens.split()
    out = []
    for node, start, end in align or []:
        if start and end:
            out.append({"node": node, "start": start, "end": end, "words": " ".join(words[start - 1:end])})
        else:
            out.append({"node": node, "start": 0, "end": 0, "words": ""})
    return out


def doc_level_for():
    found = {}
    for path in glob.glob(str(DATA / "doclevel" / "*.json")):
        d = json.load(open(path, encoding="utf-8"))
        found[d["doc_id"]] = {
            "silver": bool(d.get("silver", True)),
            "model": d.get("model"),
            "annotation": d.get("annotation", {}),
        }
    return found


def main():
    documents = []

    # Stage 1: the training set (train / dev / test splits), 40 documents.
    for split in ("train", "dev", "test"):
        by_doc = {}
        for rec in read_jsonl(DATA / "current" / "data" / f"{split}.jsonl"):
            by_doc.setdefault(rec["doc_id"], []).append(rec)
        for doc_id, recs in by_doc.items():
            sentences = []
            for i, rec in enumerate(recs):
                nodes, edges = project(rec["graph"])
                sentences.append({
                    "index": i,
                    "uid": rec["uid"],
                    "text": rec.get("text_raw") or rec["text"],
                    "tier": rec.get("tier", "gold"),
                    "penman": rec["graph"],
                    "nodes": nodes,
                    "edges": edges,
                    "alignments": None,
                })
            documents.append({
                "id": doc_id,
                "stage": "training",
                "split": split,
                "domain": None,
                "source": None,
                "sentences": sentences,
            })

    # Stage 2: the 60 new documents, parsed with the chosen parser.
    meta = {d["doc_id"]: d for d in json.load(open(DATA / "new_docs" / "docs.json", encoding="utf-8"))}
    by_doc = {}
    for rec in read_jsonl(DATA / "new_docs" / "parsed" / "parsed.jsonl"):
        by_doc.setdefault(rec["doc_id"], []).append(rec)
    for doc_id, recs in by_doc.items():
        sentences = []
        for i, rec in enumerate(recs):
            valid = bool(rec.get("valid")) and bool(rec.get("graph"))
            nodes, edges = project(rec["graph"]) if valid else ([], [])
            sentences.append({
                "index": i,
                "uid": rec["uid"],
                "text": rec["text"],  # raw_text holds the PENMAN in some records; text is the sentence
                "tier": None,
                "valid": valid,
                "penman": rec.get("graph") if valid else None,
                "nodes": nodes,
                "edges": edges,
                "alignments": alignments_for(rec.get("align"), rec.get("tokens", "")) if valid else None,
            })
        documents.append({
            "id": doc_id,
            "stage": "new",
            "split": None,
            "domain": (meta.get(doc_id) or {}).get("domain"),
            "source": (meta.get(doc_id) or {}).get("source"),
            "sentences": sentences,
        })

    levels = doc_level_for()
    for doc in documents:
        doc["docLevel"] = levels.get(doc["id"])

    bundle = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stages": [
            {
                "id": "training",
                "label": "Training set",
                "documents": sum(1 for d in documents if d["stage"] == "training"),
                "note": "The 40 documents the parser is trained on. Not all of them are fully reviewed: "
                        "20 come from the first growth batch and are judged, not gold.",
            },
            {
                "id": "new",
                "label": "New documents",
                "documents": sum(1 for d in documents if d["stage"] == "new"),
                "note": "Parsed with the chosen parser, with alignments. Not reviewed; not for evaluation.",
            },
        ],
        "documents": documents,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(bundle, fh, ensure_ascii=False, separators=(",", ":"))
    sentences = sum(len(d["sentences"]) for d in documents)
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB): {len(documents)} documents, {sentences} sentences")


if __name__ == "__main__":
    sys.exit(main())
