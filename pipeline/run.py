"""Command line: raw text file -> the three UMR layers.
    venv/bin/python -m pipeline.run --text article.txt --out OUT [--max-sents N] [--no-doclevel]
Writes OUT/document.umr.txt (sentence graphs, alignments, document-level links, in the layout of the
public UMR files), OUT/result.json (all of it, structured) and prints a summary.
"""

import argparse, json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--text", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--doc-id", default="doc")
ap.add_argument("--max-sents", type=int, default=0)
ap.add_argument("--no-doclevel", action="store_true", help="sentence graphs and alignments only")
A = ap.parse_args()
from . import Pipeline

r = Pipeline(doclevel=not A.no_doclevel).parse_document(
    text=Path(A.text).read_text(encoding="utf-8"), doc_id=A.doc_id, max_sents=A.max_sents
)
out = Path(A.out)
out.mkdir(parents=True, exist_ok=True)
(out / "document.umr.txt").write_text(r["umr_txt"])
(out / "result.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
a = r["annotation"]
print(
    f"[done] {len(r['sentences'])} sentences, left out {r['left_out']} | links: temporal {len(a['temporal'])} modal {len(a['modal'])} coref chains {len(a['coref'])} same_event {len(a['same_event'])} relations {len(a['relations'])} | validator problems {len(r['problems'])} | {r['seconds']} s -> {out}"
)
