"""Compact view of a document for the document-level annotator (a person or a model): one block per
sentence, one line per node.
    [s3] Johnny went to the park.
      s3a  go-02      EVENT   ARG0=s3p ARG2=s3q  aspect=performance modal=full-affirmative
      s3p  person     ENTITY  "Johnny"
Variables are unique in a document (they carry the sentence number), so a link can name any node of
any sentence.
    venv/bin/python -B dataset/code/doclevel/doc_view.py d0148            # prints the view
"""

import json, re, sys
from pathlib import Path
import penman

DG = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(DG / "code/gate"))
import check

SETS = {"new20": "data/v1/new20/final_phase1.jsonl", "new40": "data/v1/new40/final_phase2.jsonl"}


V2 = DG / "data/v2/sentences.jsonl"
V3 = DG / "data/v3/reviewed/sentences.jsonl"
_V2_CACHE = {}


def load_doc(doc_id):
    """[(sent_no, text, graph)] in reading order. With SEMPROJ_DOC_SOURCE=v2 (or v3) in the
    environment, from dataset/data/v2 (or v3/reviewed)/sentences.jsonl; otherwise from the v1 copies (new20, new40) or old40."""
    import os

    source = os.environ.get("SEMPROJ_DOC_SOURCE")
    if source in ("v2", "v3"):
        if not _V2_CACHE:
            for l in open(V3 if source == "v3" else V2):
                r = json.loads(l)
                _V2_CACHE.setdefault(r["doc_id"], []).append(
                    (int(r["sent_id"].split("-s")[1]), r["text"], r["graph"]))
        return sorted(_V2_CACHE.get(doc_id, []))
    rows = []
    for f in list(SETS.values()) + [
        f"data/v1/old40/{s}.jsonl" for s in ("train", "dev", "ours_test")
    ]:
        for l in open(DG / f):
            r = json.loads(l)
            if r["doc_id"] == doc_id:
                rows.append((r.get("sent_id") or r["uid"], r["text"], r["graph"]))
    return sorted((int(sid.split("-s")[1]), t, g) for sid, t, g in rows)


def nodes_of(graph):
    g = penman.decode(graph)
    inst = {s: t for s, r, t in g.triples if r == ":instance"}
    out = []
    for v, c in inst.items():
        args, attrs, name = [], [], None
        for s, r, t in g.triples:
            if s != v or r == ":instance":
                continue
            if r == ":name":
                name = " ".join(
                    str(t2).strip('"')
                    for s2, r2, t2 in g.triples
                    if s2 == t and re.fullmatch(r":op\d+", r2) and t2 is not None
                )
                continue
            if r in (":aspect", ":modal-strength", ":polarity", ":mode"):
                attrs.append(f"{r[1:]}={t}")
            elif isinstance(t, str) and t in inst:
                args.append(f"{r[1:]}={t}")
        out.append((v, c, check.is_event(c), name, args, attrs))
    return out


def view(doc_id):
    lines = []
    for n, text, graph in load_doc(doc_id):
        lines.append(f"[s{n}] {text}")
        for v, c, ev, name, args, attrs in nodes_of(graph):
            if c == "name":
                continue
            lines.append(
                f"  {v:<8} {c:<18} {'EVENT ' if ev else 'ENTITY'} "
                + (f'"{name}" ' if name else "")
                + " ".join(args)
                + ("  " + " ".join(attrs) if attrs else "")
            )
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    print(view(sys.argv[1]))
