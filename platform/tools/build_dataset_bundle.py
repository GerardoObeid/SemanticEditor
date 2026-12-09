#!/usr/bin/env python3
"""Build the read-only dataset bundle that the platform's Dataset tab serves.

Reads the final dataset (dataset/data/v1, dataset/data/doclevel, dataset/corpus/raw.jsonl)
and writes one JSON file:
    platform/apps/api/data/dataset-bundle.json   (or --out PATH for a trial file)

Per document: its sentences, each with the PENMAN graph, the graph projected to nodes and edges
(the same shape the editor shows), the word alignment computed by the rule-based aligner
(pipeline/aligner.py), and the document-level silver annotation (dataset/data/doclevel).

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
DATA = ROOT / "dataset" / "data"
FINAL = DATA / "v1"
RAW = ROOT / "dataset" / "corpus" / "raw.jsonl"
ALIGNER_DIR = ROOT / "pipeline"
OUT = ROOT / "platform" / "apps" / "api" / "data" / "dataset-bundle.json"

ENTITY_CONCEPTS = {
    "person",
    "organization",
    "city",
    "country",
    "state",
    "nation",
    "continent",
    "river",
    "mountain",
    "company",
    "university",
    "date-entity",
    "monetary-quantity",
    "thing",
    "animal",
    "planet",
    "language",
    "religious-group",
    "ethnic-group",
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


def load_aligner():
    """The rule-based aligner (pipeline/aligner.py), imported from its folder."""
    sys.path.insert(0, str(ALIGNER_DIR))
    import aligner  # noqa: E402  (needs spaCy and penman from the venv)

    return aligner


def sentence_number(sent_id):
    return int(sent_id.rsplit("-s", 1)[1])


def alignments_for(aligner, graph, text, node_ids):
    """[{node, start, end, words}] for every node. The aligner answers 1-based word positions
    (its (0, 0) means no word), which is the form the bundle uses."""
    words = text.split()
    spans = aligner.align(graph, text)
    out = []
    for node in node_ids:
        start, end = spans.get(node, (0, 0))
        if start:
            out.append(
                {
                    "node": node,
                    "start": start,
                    "end": end,
                    "words": " ".join(words[start - 1 : end]),
                }
            )
        else:
            out.append({"node": node, "start": 0, "end": 0, "words": ""})
    return out


def raw_text_of_old40():
    """sent_id -> original text, for the 40 training documents (old40 rows carry text_raw)."""
    out = {}
    for name in ("train.jsonl", "dev.jsonl", "ours_test.jsonl"):
        for rec in read_jsonl(FINAL / "old40" / name):
            if rec.get("text_raw"):
                out[rec["uid"]] = rec["text_raw"]
    return out


def split_of_old40():
    """Training split of each document of the 40-document set (train / dev / test)."""
    split = {}
    for name, label in (
        ("train.jsonl", "train"),
        ("dev.jsonl", "dev"),
        ("ours_test.jsonl", "test"),
    ):
        for rec in read_jsonl(FINAL / "old40" / name):
            split.setdefault(rec["doc_id"], label)
    return split


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=OUT, help="where to write the bundle")
    args = parser.parse_args(argv)

    aligner = load_aligner()
    raw = {r["doc_id"]: r for r in read_jsonl(RAW)}
    split_of = split_of_old40()
    by_doc = {}
    for rec in read_jsonl(FINAL / "clean_docs.jsonl"):
        by_doc.setdefault(rec["doc_id"], []).append(rec)
    levels = doc_level_for()
    raw_text = raw_text_of_old40()

    documents = []
    for doc_id in sorted(by_doc):
        recs = sorted(by_doc[doc_id], key=lambda r: sentence_number(r["sent_id"]))
        stage = "training" if doc_id in split_of else "new"
        meta = raw.get(doc_id, {})
        sentences = []
        tier = "gold" if stage == "training" else None  # the 40 training documents are gold
        for i, rec in enumerate(recs):
            graph = rec["graph"] or ""
            valid = bool(graph.strip())
            nodes, edges, alignments = [], [], None
            if valid:
                nodes, edges = project(graph)
                alignments = alignments_for(aligner, graph, rec["text"], [n["id"] for n in nodes])
            sentences.append(
                {
                    "index": i,
                    "uid": rec["sent_id"],
                    "text": rec["text"],
                    "tier": tier,
                    "valid": valid,
                    "penman": graph if valid else None,
                    "nodes": nodes,
                    "edges": edges,
                    "alignments": alignments,
                }
            )
            # The original text of the 40 training sentences (before tokenization); the word
            # alignments index the tokenized `text`, so `text` stays the one used everywhere else.
            original = raw_text.get(rec["sent_id"])
            if original and original != rec["text"]:
                sentences[-1]["rawText"] = original
        documents.append(
            {
                "id": doc_id,
                "stage": stage,
                "split": split_of.get(doc_id) if stage == "training" else None,
                "domain": meta.get("domain"),
                "source": meta.get("source"),
                "sentences": sentences,
                "docLevel": levels.get(doc_id),
            }
        )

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
                "note": "Parsed with the chosen parser and cleaned. Alignments are computed by the "
                "rule-based aligner. Not reviewed by a person; not for evaluation.",
            },
        ],
        "documents": documents,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(bundle, fh, ensure_ascii=False, separators=(",", ":"))
    sentences = sum(len(d["sentences"]) for d in documents)
    print(
        f"wrote {args.out} ({args.out.stat().st_size / 1e6:.1f} MB): "
        f"{len(documents)} documents, {sentences} sentences"
    )


if __name__ == "__main__":
    sys.exit(main())
