"""Apply the v1.4 convention fixes (dataset/data/v3/expansion/work/conventions/v3_out_NN.jsonl) to v3.

    venv/bin/python dataset/code/v2/apply_v3_conventions.py [--dry-run]

Same checks as the expansion merges: the graph decodes, no loop in meaning direction, no unknown
placeholder, valid variable names, no new v2-gate issue. Accepted changes are written to
dataset/data/v3/reviewed/sentences.jsonl (backup sentences.before_conventions.jsonl) with a line in
`v3_changes`; alignments of removed nodes are dropped. Removed nodes still used by document links are
printed (they must be fixed by hand in documents.jsonl).
"""

import json
import logging
import re
import shutil
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import fix_loops as L  # noqa: E402

V3 = HERE.parents[1] / "data/v3/reviewed"
C = HERE.parents[1] / "data/v3/expansion/work/conventions"


def main(dry):
    S = [json.loads(line) for line in open(V3 / "sentences.jsonl")]
    by = {s["sent_id"]: s for s in S}
    D = [json.loads(line) for line in open(V3 / "documents.jsonl")]
    doc_text = {d["doc_id"]: json.dumps(d) for d in D}
    acc, rej, unsure = 0, [], []
    for f in sorted(C.glob("v3_out_*.jsonl")):
        for line in open(f):
            r = json.loads(line)
            s = by[r["uid"]]
            if r.get("unsure"):
                unsure.append((r["uid"], r["unsure"]))
            old, new = s["graph"], (r.get("graph") or "").strip()
            if not new or penman.decode(new).triples == penman.decode(old).triples:
                continue
            why = None
            inst = penman.decode(new).instances()
            if L.has_loop(new):
                why = "loop"
            elif re.search(r"/ (umr|amr)-unknown", new):
                why = "unknown"
            elif any(not re.fullmatch(r"s\d+[a-z]+\d*", v) for v, _, _ in inst):
                why = "variable name"
            elif set(G.check(new)) - set(G.check(old)):
                why = f"new gate issues {sorted(set(G.check(new)) - set(G.check(old)))}"
            if why:
                rej.append((r["uid"], why))
                continue
            gone = {v for v, _, _ in penman.decode(old).instances()} - {v for v, _, _ in inst}
            for v in gone:
                if f'"{v}"' in doc_text.get(s["doc_id"], ""):
                    print("document link to removed node:", s["doc_id"], v)
            al = s.get("alignment")
            if isinstance(al, str):
                al = eval(al)
            if isinstance(al, dict):
                al = {k: a for k, a in al.items() if k not in gone}
                for k, a in (r.get("alignment_fixes") or {}).items():
                    al[k] = a
                s["alignment"] = str(al) if isinstance(s.get("alignment"), str) else al
            s["graph"] = new
            ch = s.get("v3_changes") or []
            if isinstance(ch, str):
                ch = [ch]
            s["v3_changes"] = ch + [f"v1.4 conventions: {'; '.join(r.get('changes') or [])}"[:400]]
            acc += 1
    print(f"accepted {acc} | rejected {rej} | unsure {len(unsure)}")
    for u in unsure:
        print("  unsure", u)
    if not dry:
        Path(V3 / "history" / "sentences.before_conventions.jsonl").parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(V3 / "sentences.jsonl", V3 / "history" / "sentences.before_conventions.jsonl")
        with open(V3 / "sentences.jsonl", "w") as f:
            for s in S:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
