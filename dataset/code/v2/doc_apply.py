"""Document level of v2, last stage: write the accepted annotations and keep both levels in step.

    venv/bin/python dataset/code/v2/doc_apply.py WORKDIR

For every document with an annotation in WORKDIR/annotate/ (the judge's version when there is one,
it replaces the annotator's file in the workflow): assemble and validate it again (doc_prepare), and
only if it has zero problems
- write the document's "doclevel" field in dataset/data/v2/documents.jsonl (one row per document);
- write each "missing_strength" value into the sentence graph (DL6), right after the event's
  :aspect, and check the graph with the v1.1 gate; the sentence file is copied to
  sentences.before_doclevel.jsonl first;
- add each "sentence_flags" item to dataset/data/v2/provenance/reviews/doc_sentence_flags.jsonl, the queue of
  the sentence judge. A flag that changes a strength or a node means the document's modal links
  are assembled again after the sentence judge (doc_prepare --assemble), so the two levels agree.
Documents with problems are listed and left out. Prints a summary and writes WORKDIR/ledger.tsv.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doc_prepare as DP  # noqa: E402
from check_v2 import check  # noqa: E402

ROOT = HERE.parents[2]
V2 = ROOT / "dataset/data/v2"
SENTS = V2 / "sentences.jsonl"


def add_strength(graph, var, value):
    """Insert :modal-strength right after the :aspect of node var (layout as merge.py writes it)."""
    tree = penman.parse(graph)

    def walk(node):
        v, branches = node
        if v == var:
            if any(r == ":modal-strength" for r, _ in branches):
                return True
            k = next(i for i, (r, _) in enumerate(branches) if r == ":aspect")
            branches.insert(k + 1, (":modal-strength", value))
            return True
        return any(walk(t) for r, t in branches if isinstance(t, tuple))

    if not walk(tree.node):
        raise ValueError(f"{var} not in graph")
    return penman.format(tree, indent=4)


def main(W):
    W = Path(W)
    rows = [json.loads(l) for l in SENTS.open()]
    by_doc = {}
    for r in rows:
        by_doc.setdefault(r["doc_id"], []).append(r)
    DOCS = V2 / "documents.jsonl"
    documents = {json.loads(l)["doc_id"]: json.loads(l) for l in DOCS.open()}
    ledger, failed, flags, strengths = [], [], [], 0
    for f in sorted((W / "annotate").glob("d????.json")):
        doc = f.stem
        problems = DP.assemble(W, doc)
        if problems:
            failed.append((doc, len(problems)))
            continue
        ann = json.loads((W / "assembled" / f"{doc}.json").read_text())["annotation"]
        for m in ann.get("missing_strength", []):
            n = int(re.match(r"s(\d+)", m["event"]).group(1))
            r = by_doc[doc][n - 1]
            g = add_strength(r["graph"], m["event"], m["strength"])
            if check(g):
                failed.append((doc, f"gate after strength {m['event']}"))
                continue
            if g != r["graph"]:
                r["graph"] = g
                r.setdefault("v2_changes", []).append("doclevel strength")
                strengths += 1
        for fl in ann.get("sentence_flags", []):
            flags.append({"doc_id": doc, **fl})
        documents[doc]["rules"] = "v1.2"
        documents[doc]["doclevel"] = {k: v for k, v in ann.items() if k not in ("missing_strength", "sentence_flags")}
        ledger.append(f"{doc}\t{len(ann['temporal'])}\t{len(ann['modal'])}\t{len(ann['coref'])}"
                      f"\t{len(ann['same_event'])}\t{len(ann['relations'])}\t{len(ann.get('sentence_flags', []))}")
    with DOCS.open("w") as fh:
        for d in sorted(documents):
            fh.write(json.dumps(documents[d], ensure_ascii=False) + "\n")
    if strengths:
        shutil.copy(SENTS, V2 / "sentences.before_doclevel.jsonl")
        with SENTS.open("w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (V2 / "provenance/reviews").mkdir(parents=True, exist_ok=True)
    with (V2 / "provenance/reviews/doc_sentence_flags.jsonl").open("a") as fh:
        for fl in flags:
            fh.write(json.dumps(fl, ensure_ascii=False) + "\n")
    (W / "ledger.tsv").write_text("doc\ttemporal\tmodal\tcoref\tsame_event\trelations\tsentence_flags\n"
                                  + "\n".join(ledger) + "\n")
    print(f"written {len(ledger)} documents; strengths added to graphs {strengths}; "
          f"sentence flags queued {len(flags)}; not written {len(failed)}: {failed[:20]}")


if __name__ == "__main__":
    main(sys.argv[1])
