"""Write one document in the layout of the public UMR files: per sentence the words, the sentence
graph, the alignments and the document-level block.
The document-level links are those of data/v1/doclevel/<doc>.json (Gemini silver, cleaned), each placed
in the sentence of its NEWER end (DL9); the alignments come from the rule-based aligner
(pipeline/aligner.py) run on the FINAL graph. Words are text.split(): punctuation stays
attached to its word (the public files separate it).
    venv/bin/python -B dataset/code/doclevel/export_umr.py d0185 > docs/EXAMPLE_DOC_d0185.txt"""

import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
ROOT = DG.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "pipeline"))
import doc_view as V, build_doc_training as T, aligner as AL


def render(doc, ann, probs, source="Gemini silver"):
    """prints one document; ann is a cleaned annotation, probs its validator problems. Sentences
    come from doc_view.load_doc(doc)."""
    samples = {s["sent"]: s["completion"] for s in T.samples_of(doc, ann)}
    print(
        f"# {doc}: sentence graphs (final, gate-clean), alignments (rule-based aligner) and document-level links ({source}; validator problems: {len(probs)})"
    )
    print(
        "# Document-level links sit in the sentence of their newer end. Alignment 0-0 = node with no word. Words are text.split().\n"
    )
    for n, text, graph in V.load_doc(doc):
        words = text.split()
        al = AL.align(graph, text)
        print("#" * 80)
        print(f"# meta-info :: sent_id = {doc}-s{n:03d} :: doc_id = {doc}")
        print(f"# :: snt{n}")
        print("Index: " + " ".join(str(i) for i in range(1, len(words) + 1)))
        print("Words: " + " ".join(words))
        print()
        print("# sentence level graph:")
        print(graph)
        print()
        print("# alignment:")
        for v in [x[0] for x in V.nodes_of(graph)]:
            a = al.get(v, (0, 0))
            print(f"{v}: {a[0]}-{a[1]}")
        print()
        print("# document level annotation:")
        tmp, mod, cor = [], [], []
        for line in samples.get(n, "none").split("\n"):
            p = line.split()
            if not p or p[0] == "none":
                continue
            if p[0] == "temporal":
                tmp.append(f"({p[1]} :{p[2]} {p[3]})")
            elif p[0] == "modal":
                mod.append(f"({p[1]} :{p[2]} {p[3]})")
            elif p[0] == "coref":
                cor.append(f"({p[1]} :same-entity {p[2]})")
            elif p[0] == "same_event":
                cor.append(f"({p[1]} :same-event {p[2]})")
            elif p[0] == "relation":
                cor.append(f"({p[2]} :{p[1]} {p[3]})")
        if n == min(s[0] for s in V.load_doc(doc)):
            mod.insert(0, "(root :modal author)")
        body = [f"(s{n}s0 / sentence"]
        for k, items in (("temporal", tmp), ("modal", mod), ("coref", cor)):
            if items:
                body.append(f"    :{k} (" + "\n            ".join(items) + ")")
        print("\n".join(body) + ")\n")


if __name__ == "__main__":
    doc = sys.argv[1]
    d = json.load(open(DG / f"data/v1/doclevel/{doc}.json"))
    ann, probs = T.clean(doc, d["annotation"])
    render(doc, ann, probs)
