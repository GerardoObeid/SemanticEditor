#!/usr/bin/env python3
"""Build the read-only dataset bundle that the platform's Dataset tab serves.

Reads the v2 dataset (dataset/data/v2: sentences.jsonl, documents.jsonl, splits.json)
and writes one JSON file:
    platform/apps/api/data/dataset-bundle.json   (or --out PATH for a trial file)

Per document: its sentences, each with the PENMAN graph, the graph projected to nodes and edges
(the same shape the editor shows), the word alignments (stored in sentences.jsonl: rule-based, then
reviewed; over the sentence's own `tokens`), and the document-level links of v2
(documents.jsonl, model-written and checked by rules and a model, not by people).

It also reads the model output for the expansion documents (dataset/data/v3/expansion/model_output,
NOT reviewed) and writes, next to the bundle:
    data/expansion/index.json          one summary per expansion document
    data/expansion/docs/<doc id>.json  the document, with its sentences, in the same shape
    data/dataset-stats.json            figures of both sets, counted from the files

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
V2 = DATA / "v3" / "reviewed"  # name kept; the reviewed set now reads v3/reviewed (v2 is frozen)
RAW = ROOT / "dataset" / "corpus" / "raw.jsonl"
OUT = ROOT / "platform" / "apps" / "api" / "data" / "dataset-bundle.json"
EXPANSION = DATA / "v3" / "expansion"
LINK_KEYS = ["temporal", "modal", "coref", "same_event", "relations"]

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


def sentence_number(sent_id):
    return int(sent_id.rsplit("-s", 1)[1])


def alignments_for(rec, node_ids):
    """[{node, start, end, words}] for every graph variable, from the stored (reviewed) alignment
    of the sentence. Positions are 1-based over rec["tokens"]; (0, 0) means the node has no word.
    Attribute nodes (constants such as :polarity -) are not graph variables and are not listed."""
    tokens = rec["tokens"]
    stored = rec["alignment"]
    out = []
    for node in node_ids:
        start, end = stored.get(node, [0, 0])
        words = " ".join(tokens[start - 1 : end]) if start else ""
        out.append({"node": node, "start": start, "end": end, "words": words})
    return out


def load_attribution():
    """doc id -> where the text comes from and under which licence (dataset/data/ATTRIBUTION.jsonl)."""
    path = DATA / "ATTRIBUTION.jsonl"
    if not path.exists():
        return {}
    out = {}
    for r in read_jsonl(path):
        out[r["doc_id"]] = {
            "originalWork": r.get("original_work"),
            "credit": r.get("credit"),
            "contentLicence": r.get("content_licence"),
            "licenceUrl": r.get("licence_url"),
            "url": r.get("url"),
            "title": r.get("title"),
            "releaseLicence": r.get("release_licence"),
            "changes": r.get("changes"),
        }
    return out


def split_of_v2():
    """document id -> train / dev / test (test_frozen and test_extra both count as test)."""
    with open(V2 / "splits.json", encoding="utf-8") as fh:
        splits = json.load(fh)
    label = {"train": "train", "dev": "dev", "test_frozen": "test", "test_extra": "test"}
    return {doc: label[name] for name, docs in splits.items() if name in label for doc in docs}


def group_of_reviewed(meta):
    """Source group of a reviewed document, named like the groups of doc_ids.json."""
    source, domain = meta.get("source") or "", meta.get("domain") or ""
    if "cosmopedia" in source:
        return "cosmopedia:stories" if domain.startswith("stories") else "cosmopedia:wikihow"
    for key, name in [
        ("TinyStories", "TinyStories"),
        ("arxiv", "arxiv-abstracts-large"),
        ("wikipedia", "wikipedia"),
    ]:
        if key in source:
            return name
    return "news" if domain == "news" else (domain or "other")


def count_links(annotation):
    return {k: len(annotation.get(k) or []) for k in LINK_KEYS}


def build_expansion(out_dir):
    """Write the per-document files and the index of the model output; return the figures."""
    ids = {r["doc_id"]: r for r in json.load(open(EXPANSION / "doc_ids.json", encoding="utf-8"))}
    doc_rows = {d["doc_id"]: d for d in read_jsonl(EXPANSION / "model_output" / "documents.jsonl")}
    by_doc = {}
    for rec in read_jsonl(EXPANSION / "model_output" / "sentences.jsonl"):
        by_doc.setdefault(rec["doc_id"], []).append(rec)
    docs_dir = out_dir / "expansion" / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    for old in docs_dir.glob("*.json"):
        old.unlink()
    index = []
    fig = {
        "documents": 0, "sentences": 0, "validGraphs": 0, "nodes": 0, "alignedNodes": 0,
        "links": dict.fromkeys(LINK_KEYS, 0), "groups": {}, "groupSentences": {},
        "sentencesWithIssues": 0,
        "issueTypes": {}, "flagTypes": {}, "fallbackDecoder": 0, "documentsWithProblems": 0,
        "documentsWithLeftOut": 0,
    }  # fmt: skip
    for doc_id in sorted(by_doc):
        recs = sorted(by_doc[doc_id], key=lambda r: r["n"])
        row = doc_rows[doc_id]
        meta = ids.get(doc_id, {})
        sentences = []
        for i, rec in enumerate(recs):
            graph = rec["graph"] or ""
            valid = bool(rec["valid"]) and bool(graph.strip())
            nodes, edges, alignments = [], [], None
            if valid:
                nodes, edges = project(graph)
                variables = [n["id"] for n in nodes if n["kind"] != "attribute"]
                alignments = alignments_for({"tokens": rec["words"], "alignment": rec["alignment"]}, variables)
                fig["nodes"] += len(variables)
                fig["alignedNodes"] += sum(1 for a in alignments if a["start"] > 0)
                fig["validGraphs"] += 1
            issues, flags = rec.get("gate_v2") or [], rec.get("flags_v2") or []
            fig["sentences"] += 1
            fig["sentencesWithIssues"] += bool(issues)
            fig["fallbackDecoder"] += rec.get("decoder") == "hf_fallback"
            for item in issues:
                kind = item.split(":", 1)[0]
                fig["issueTypes"][kind] = fig["issueTypes"].get(kind, 0) + 1
            for item in flags:
                kind = item.split(":", 1)[0]
                fig["flagTypes"][kind] = fig["flagTypes"].get(kind, 0) + 1
            sentences.append(
                {
                    "index": i, "uid": rec["uid"], "text": rec["text"], "tokens": rec.get("words"), "tier": None,
                    "valid": valid, "penman": graph if valid else None, "nodes": nodes,
                    "edges": edges, "alignments": alignments, "issues": issues, "flags": flags,
                    "decoder": rec.get("decoder"), "unaligned": rec.get("n_unaligned_nodes", 0),
                    "graphSource": rec.get("graph_source"),
                }
            )  # fmt: skip
        annotation = row["annotation"]
        links = count_links(annotation)
        for k in LINK_KEYS:
            fig["links"][k] += links[k]
        group = meta.get("group", "unknown")
        fig["groups"][group] = fig["groups"].get(group, 0) + 1
        fig["groupSentences"][group] = fig["groupSentences"].get(group, 0) + len(sentences)
        fig["documents"] += 1
        fig["documentsWithProblems"] += bool(row["problems"])
        fig["documentsWithLeftOut"] += bool(row["left_out"])
        summary = {
            "id": doc_id, "stage": "new", "split": None, "domain": group,
            "source": meta.get("source"), "sentenceCount": len(sentences), "hasDocLevel": True,
            "origin": "model", "group": group, "licence": meta.get("licence"),
            "phase": meta.get("phase"), "problems": row["problems"], "leftOut": row["left_out"],
            "issueSentences": sum(1 for x in sentences if x["issues"]),
            "invalidSentences": sum(1 for x in sentences if not x["valid"]),
        }  # fmt: skip
        index.append(summary)
        doc = dict(summary)
        doc["attribution"] = ATTRIBUTION.get(doc_id)
        doc["sentences"] = sentences
        doc["docLevel"] = {
            "silver": True,
            "model": "document-level adapter, model output, not reviewed",
            "annotation": annotation,
        }
        with open(docs_dir / f"{doc_id}.json", "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False, separators=(",", ":"))
    with open(out_dir / "expansion" / "index.json", "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False, separators=(",", ":"))
    return fig


def reviewed_figures(documents, doc_rows, raw):
    fig = {
        "documents": len(documents), "sentences": 0, "validGraphs": 0, "nodes": 0,
        "alignedNodes": 0, "links": dict.fromkeys(LINK_KEYS, 0), "groups": {},
        "groupSentences": {}, "sentencesWithIssues": None,
    }  # fmt: skip
    for d in documents:
        for s in d["sentences"]:
            fig["sentences"] += 1
            fig["validGraphs"] += bool(s["valid"])
            for a in s["alignments"] or []:
                fig["nodes"] += 1
                fig["alignedNodes"] += a["start"] > 0
        links = count_links(doc_rows.get(d["id"], {}).get("doclevel") or {})
        for k in LINK_KEYS:
            fig["links"][k] += links[k]
        group = group_of_reviewed(raw.get(d["id"], {}))
        fig["groups"][group] = fig["groups"].get(group, 0) + 1
        fig["groupSentences"][group] = fig["groupSentences"].get(group, 0) + len(d["sentences"])
    return fig


ATTRIBUTION = {}


def main(argv=None):
    global ATTRIBUTION
    ATTRIBUTION = load_attribution()
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=OUT, help="where to write the bundle")
    args = parser.parse_args(argv)

    raw = {r["doc_id"]: r for r in read_jsonl(RAW)}
    split_of = split_of_v2()
    doc_rows = {d["doc_id"]: d for d in read_jsonl(V2 / "documents.jsonl")}
    by_doc = {}
    for rec in read_jsonl(V2 / "sentences.jsonl"):
        by_doc.setdefault(rec["doc_id"], []).append(rec)

    documents = []
    for doc_id in sorted(by_doc):
        recs = sorted(by_doc[doc_id], key=lambda r: sentence_number(r["sent_id"]))
        row = doc_rows.get(doc_id, {})
        # The 40 documents of the first dataset (set old40_*) keep their gold status.
        gold = str(row.get("set", "")).startswith("old40")
        stage = "training" if gold else "new"
        meta = raw.get(doc_id, {})
        tier = "gold" if gold else None
        sentences = []
        for i, rec in enumerate(recs):
            graph = rec["graph"] or ""
            valid = bool(graph.strip())
            nodes, edges, alignments = [], [], None
            if valid:
                nodes, edges = project(graph)
                variables = [n["id"] for n in nodes if n["kind"] != "attribute"]
                alignments = alignments_for(rec, variables)
            sentences.append(
                {
                    "index": i,
                    "uid": rec["sent_id"],
                    "text": rec["text"],
                    "tokens": rec.get("tokens"),
                    "tier": tier,
                    "valid": valid,
                    "penman": graph if valid else None,
                    "nodes": nodes,
                    "edges": edges,
                    "alignments": alignments,
                }
            )
        doclevel = row.get("doclevel")
        documents.append(
            {
                "id": doc_id,
                "stage": stage,
                "split": split_of.get(doc_id),
                "domain": meta.get("domain"),
                "source": meta.get("source") or row.get("source"),
                "attribution": ATTRIBUTION.get(doc_id),
                "sentences": sentences,
                "docLevel": (
                    {
                        "silver": not gold,
                        "model": "v2 labels: model-written, checked by rules and a model",
                        "annotation": doclevel,
                    }
                    if doclevel
                    else None
                ),
            }
        )

    bundle = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stages": [
            {
                "id": "training",
                "label": "Training set",
                "documents": sum(1 for d in documents if d["stage"] == "training"),
                "note": "The 40 documents of the first dataset (gold). In dataset v2 they keep their "
                "train, dev and test split.",
            },
            {
                "id": "new",
                "label": "New documents",
                "documents": sum(1 for d in documents if d["stage"] == "new"),
                "note": "The other v2 documents: graphs written by a model and checked by rules and a "
                "model, not by a person. Alignments come from the rule-based aligner and were then reviewed.",
            },
        ],
        "documents": documents,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(bundle, fh, ensure_ascii=False, separators=(",", ":"))
    expansion = build_expansion(args.out.parent)
    reviewed = reviewed_figures(documents, doc_rows, raw)
    stats = {
        "generatedAt": bundle["generatedAt"],
        "reviewed": reviewed,
        "model": expansion,
        "sets": {
            "reviewed": "Reviewed",
            "model": "Model output, not reviewed",
        },
    }
    with open(args.out.parent / "dataset-stats.json", "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=1)
    sentences = sum(len(d["sentences"]) for d in documents)
    print(f"expansion: {expansion['documents']} documents, {expansion['sentences']} sentences")
    print(
        f"wrote {args.out} ({args.out.stat().st_size / 1e6:.1f} MB): "
        f"{len(documents)} documents, {sentences} sentences"
    )


if __name__ == "__main__":
    sys.exit(main())
