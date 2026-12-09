"""Worksheet of every `umr-unknown` node (decision 2026-11-29: they are assigned by hand, none
stays). One row per node:
dataset, sent_id, text, parent concept, role, the node's subtree, the whole graph, `proposal` (a
hint only, empty when unclear) and an empty `assignment` column to fill.
Assignment forms: DROP (remove the edge or attribute) | a concept, e.g. person, thing, place, date-entity, or a PropBank concept like eat-01 (the node becomes that concept) | KEEPMODE (yes/no question: drop :polarity, keep :mode interrogative = same as DROP).
    venv/bin/python dataset/code/improve/unknown_worksheet.py     -> data/umr_unknown_worksheet.tsv
"""

import csv, json, re, sys
from pathlib import Path
import penman

ROOT = Path(__file__).resolve().parents[3]
DG = ROOT / "dataset"
SRC = [
    ("gold40", ROOT / f"results/ours_40docs_modal_data/{f}.jsonl", "uid")
    for f in ("train", "dev", "ours_test")
] + [
    ("new20", DG / "data/new_docs/judge/final_phase1.jsonl", "sent_id"),
    ("new40", DG / "data/new_docs/judge/final_phase2.jsonl", "sent_id"),
]


def sub(g, v, i, seen=None):
    seen = seen or set()
    if v in seen:
        return v
    seen.add(v)
    kids = [
        f"{r} {sub(g, t, i, seen) if t in i else t}"
        for s, r, t in g.triples
        if s == v and r != ":instance"
    ]
    return f"({v} / {i[v]}" + "".join(" " + k for k in kids) + ")"


rows = []
for ds, f, key in SRC:
    for l in open(f):
        r = json.loads(l)
        sid = r[key]
        text = r.get("text_raw") or r["text"]
        try:
            g = penman.decode(r["graph"])
        except Exception:
            continue
        i = {s: t for s, rr, t in g.triples if rr == ":instance"}
        for s, rr, t in g.triples:
            if rr == ":instance" or i.get(t) != "umr-unknown":
                continue
            prop = "DROP" if rr == ":polarity" else ""
            rows.append(
                {
                    "dataset": ds,
                    "sent_id": sid,
                    "text": text,
                    "parent": f"{s}={i[s]}",
                    "role": rr,
                    "node": t,
                    "context": sub(g, s, i)[:300],
                    "proposal": prop,
                    "assignment": "",
                }
            )
out = DG / "data/umr_unknown_worksheet.tsv"
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
    w.writeheader()
    w.writerows(rows)
import collections

print(
    len(rows),
    "nodes in",
    len({(r["dataset"], r["sent_id"]) for r in rows}),
    "sentences;",
    dict(collections.Counter(r["dataset"] for r in rows)),
    "| polarity (proposal DROP):",
    sum(r["role"] == ":polarity" for r in rows),
)
