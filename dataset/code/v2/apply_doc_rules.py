"""Apply the document-level rule fixes (doc_fix_rules.py: DL2 anchors, DL3 non-events and conceivers,
DL6 strengths) to every document of the expansion's model output, and write umr_txt again.

    venv/bin/python dataset/code/v2/apply_doc_rules.py

Updates documents.jsonl: annotation, problems (validate_doc_v2), n_problems, n_links, umr_txt and a
`doc_rule_fixes` count per rule; the relation of a re-anchored temporal link is kept and listed in
annotation["rel_unchecked"]. Backup documents.before_docrules.jsonl.
"""

import contextlib
import io
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doc_fix_rules as F  # noqa: E402  (loads doc_view with the expansion's sentences)
import export_doc_umr as X  # noqa: E402

MO = F.MO


def main():
    F.load_expansion()
    S = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    aligned = {}
    for s in S:
        if s["graph"] and s["valid"]:
            n = int(s["uid"].split("-s")[1])
            aligned.setdefault(s["doc_id"], {})[n] = (s["words"], {v: tuple(a) for v, a in s.get("alignment", {}).items()})
    D = [json.loads(line) for line in open(MO / "documents.jsonl")]
    before = after = 0
    for d in D:
        doc = d["doc_id"]
        p0 = F.VAL.validate(doc, d["annotation"])
        ann, log = F.fix(doc, d["annotation"])
        p1 = F.VAL.validate(doc, ann)
        before, after = before + len(p0), after + len(p1)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            X.render(doc, ann, aligned=aligned.get(doc, {}))
        d["annotation"] = ann
        d["problems"], d["n_problems"] = p1, len(p1)
        d["n_links"] = {k: len(v) for k, v in ann.items() if isinstance(v, list) and k != "rel_unchecked"}
        d["doc_rule_fixes"] = log
        d["umr_txt"] = (f"# PREDICTION + rule fixes, NOT REVIEWED. sentences left out (no valid graph): {d['left_out']}\n"
                        f"# validator problems of the document-level links: {len(p1)}\n"
                        + "".join(f"#   {p}\n" for p in p1[:20]) + buf.getvalue())
    Path(MO / "history" / "documents.before_docrules.jsonl").parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MO / "documents.jsonl", MO / "history" / "documents.before_docrules.jsonl")
    with open(MO / "documents.jsonl", "w") as f:
        for d in D:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"documents {len(D)} | validator problems {before} -> {after}")


if __name__ == "__main__":
    main()
