"""Write one v2 document in the layout of the public UMR files (guidelines v1.2, section 7).

    venv/bin/python dataset/code/v2/export_doc_umr.py d0046 > d0046.umr

The links come from the document's row in dataset/data/v2/documents.jsonl ("doclevel"). Per sentence: words, sentence
graph, alignments (stored in sentences.jsonl by add_alignments.py; computed with pipeline/aligner.py
if absent) and the document-level block. Each link
sits in the sentence of its NEWER end (DL9), written as the release writes it, (parent :rel child):
- temporal: our {event, rel, other} ("event happens <rel> other") becomes (other :rel event), so
  (s1x :before s2y) reads "s2y happens before s1x", as in the release ((document-creation-time
  :before s3d) for a past event). v1's export_umr.py wrote (event :rel other), the reverse.
- modal: (source :strength event) and (parent :full-affirmative conceiver).
- coref: (earlier :same-entity later) and (earlier :same-event later), one link per consecutive pair.
The cross-sentence cause/condition/contrast links (DL7) have no place in the UMR block; they stay in
our JSON only.
"""

import json
import os
import sys
from pathlib import Path

os.environ["SEMPROJ_DOC_SOURCE"] = "v2"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "doclevel"))
sys.path.insert(0, str(ROOT / "pipeline"))
import doc_view as V  # noqa: E402
import aligner as AL  # noqa: E402


def sent(v, nodes):
    return nodes.get(v, 0)


def blocks(doc, ann):
    nodes = {}
    for n, _, g in V.load_doc(doc):
        for v, *_ in V.nodes_of(g):
            nodes[v] = n
    out = {}

    def put(kind, a, b, line):
        out.setdefault(max(sent(a, nodes), sent(b, nodes)) or 1, {}).setdefault(kind, []).append(line)

    for t in ann["temporal"]:
        put("temporal", t["other"], t["event"], f"({t['other']} :{t['rel']} {t['event']})")
    for m in ann["modal"]:
        put("modal", m["source"], m["event"], f"({m['source']} :{m['strength']} {m['event']})")
    for key, rel in (("coref", "same-entity"), ("same_event", "same-event")):
        for ch in ann.get(key, []):
            ch = sorted(ch, key=lambda v: sent(v, nodes))
            for a, b in zip(ch, ch[1:]):
                put("coref", a, b, f"({a} :{rel} {b})")
    return out


def render(doc, ann, aligned=None):
    """aligned: {sentence number: (words, {variable: (first, last)})} to print instead of the
    alignments stored in dataset/data/v2 (the pipeline passes the ones it computed)."""
    links = blocks(doc, ann)
    print(f"# {doc}: v2 sentence graphs and document-level links (guidelines v1.2)\n")
    stored_file = ROOT / "dataset/data/v2/sentences.jsonl"
    stored = {}
    if aligned is None and stored_file.exists():
        stored = {r["sent_id"]: r for r in map(json.loads, open(stored_file)) if r["doc_id"] == doc}
    for n, text, graph in V.load_doc(doc):
        row = stored.get(f"{doc}-s{n:03d}", {})
        if aligned is not None and n in aligned:
            words, al = aligned[n]
        elif "alignment" in row:  # stored by add_alignments.py, over its own tokens
            words, al = row["tokens"], {v: tuple(sp) for v, sp in row["alignment"].items()}
        else:
            words = text.split()
            al = AL.align(graph, text)
        print("#" * 80)
        print(f"# meta-info :: sent_id = {doc}-s{n:03d} :: doc_id = {doc}")
        print(f"# :: snt{n}")
        print("Index: " + " ".join(str(i) for i in range(1, len(words) + 1)))
        print("Words: " + " ".join(words))
        print("\n# sentence level graph:")
        print(graph)
        print("\n# alignment:")
        for v in [x[0] for x in V.nodes_of(graph)]:
            a = al.get(v, (0, 0))
            print(f"{v}: {a[0]}-{a[1]}")
        print("\n# document level annotation:")
        body = [f"(s{n}s0 / sentence"]
        for k in ("temporal", "modal", "coref"):
            items = links.get(n, {}).get(k)
            if items:
                body.append(f"    :{k} (" + "\n            ".join(items) + ")")
        print("\n".join(body) + ")\n\n")


if __name__ == "__main__":
    for line in (ROOT / "dataset/data/v2/documents.jsonl").open():
        d = json.loads(line)
        if d["doc_id"] == sys.argv[1]:
            render(d["doc_id"], d["doclevel"])
