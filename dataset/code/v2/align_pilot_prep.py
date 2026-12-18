"""Alignment review, step 1: base alignments + review inputs for a set of documents.

Base = the stored rule-based alignment (add_alignments.py) with the one deterministic rule of
ALIGNMENT_GUIDELINES.md applied: AL6, a `name` node takes the span of its entity. Writes
  provenance/alignment_pilot/base.json         {sent_id: {var: [a, b]}}
  provenance/alignment_pilot/inputs/<doc>.md   what a reviewer reads, one block per sentence
sentences.jsonl is not modified.

    venv/bin/python dataset/code/v2/align_pilot_prep.py d0320 d0059 ...
"""

import json
import sys
from pathlib import Path

import penman

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "dataset/data/v2"
OUT = V2 / "provenance/alignment_pilot"


def base_alignment(row):
    g = penman.decode(row["graph"])
    al = {v: list(sp) for v, sp in row["alignment"].items()}
    for s, r, t in g.edges():
        if r == ":name" and al.get(s, [0, 0]) != [0, 0]:
            al[t] = list(al[s])
    return al


def block(row, al):
    inst = {v: c for v, _, c in penman.decode(row["graph"]).instances()}
    toks = row["tokens"]
    lines = [f"## {row['sent_id']}", "", row["text"], "",
             "Tokens: " + " ".join(f"{i}:{t}" for i, t in enumerate(toks, 1)), "", "```", row["graph"], "```", "",
             "| var | concept | span | words |", "|---|---|---|---|"]
    for v, (a, b) in al.items():
        w = " ".join(toks[a - 1:b]) if a else ""
        lines.append(f"| {v} | {inst.get(v, '?')} | {a}-{b} | {w} |")
    return "\n".join(lines) + "\n"


def main(docs):
    rows = [json.loads(l) for l in open(V2 / "sentences.jsonl")]
    (OUT / "inputs").mkdir(parents=True, exist_ok=True)
    base = {}
    for d in docs:
        mine = [r for r in rows if r["doc_id"] == d]
        parts = [f"# {d}\n"]
        for r in mine:
            al = base_alignment(r)
            base[r["sent_id"]] = al
            parts.append(block(r, al))
        (OUT / "inputs" / f"{d}.md").write_text("\n".join(parts))
    (OUT / "base.json").write_text(json.dumps(base, indent=0))
    print(len(docs), "documents,", len(base), "sentences,", sum(len(a) for a in base.values()), "nodes")


if __name__ == "__main__":
    main(sys.argv[1:])
