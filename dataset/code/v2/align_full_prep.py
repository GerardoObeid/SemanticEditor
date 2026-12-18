"""Alignment review of the remaining documents, step 1: base alignments and compact review inputs.

Base = stored rule-based alignment + AL6 (a `name` node takes its entity's span), as in the pilot.
The input is compact to save tokens: per sentence the text, the numbered tokens and the graph with
`# a-b words` written after each node, so there is no separate table. Documents are packed into
groups of about MAX_CHARS characters, never split.
Writes provenance/alignment_full/{base.json, groups/gNN.md, groups.json}.

    venv/bin/python dataset/code/v2/align_full_prep.py
"""

import json
import re
import sys
from pathlib import Path

import penman

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "dataset/data/v2"
OUT = V2 / "provenance/alignment_full"
PILOT = V2 / "provenance/alignment_pilot"
MAX_CHARS = 70000

sys.path.insert(0, str(Path(__file__).parent))
from align_pilot_prep import base_alignment  # noqa: E402


def compact(row, al):
    toks = row["tokens"]
    lines = []
    for line in row["graph"].split("\n"):
        notes = []
        for m in re.finditer(r"\((\S+) / [^\s()]+", line):
            a, b = al.get(m.group(1), [0, 0])
            notes.append(f"{m.group(1)} {a}-{b} {' '.join(toks[a - 1:b])}".rstrip() if a else f"{m.group(1)} 0-0")
        lines.append(line + ("   # " + " | ".join(notes) if notes else ""))
    return (f"## {row['sent_id']}\n{row['text']}\n"
            + " ".join(f"{i}:{t}" for i, t in enumerate(toks, 1)) + "\n" + "\n".join(lines) + "\n")


def main():
    rows = [json.loads(l) for l in open(V2 / "sentences.jsonl")]
    done = {k.split("-s")[0] for k in json.loads((PILOT / "reviewed.json").read_text())}
    docs = [d for d in dict.fromkeys(r["doc_id"] for r in rows) if d not in done]
    (OUT / "groups").mkdir(parents=True, exist_ok=True)
    base, texts = {}, {}
    for d in docs:
        parts = []
        for r in (x for x in rows if x["doc_id"] == d):
            al = base_alignment(r)
            base[r["sent_id"]] = al
            parts.append(compact(r, al))
        texts[d] = f"# {d}\n" + "\n".join(parts)
    groups, cur, size = [], [], 0
    for d in docs:
        if cur and size + len(texts[d]) > MAX_CHARS:
            groups.append(cur); cur, size = [], 0
        cur.append(d); size += len(texts[d])
    if cur:
        groups.append(cur)
    for i, g in enumerate(groups):
        (OUT / "groups" / f"g{i:02d}.md").write_text("\n".join(texts[d] for d in g))
    (OUT / "groups.json").write_text(json.dumps(groups))
    (OUT / "base.json").write_text(json.dumps(base, indent=0))
    total = sum(len(t) for t in texts.values())
    print(f"{len(docs)} documents, {len(base)} sentences, {len(groups)} groups, {total} chars "
          f"(~{total // 3.6:.0f} tokens)")


if __name__ == "__main__":
    main()
