"""Alignment review, last step: write the reviewed alignments into dataset/data/v2/sentences.jsonl.

Takes provenance/alignment_pilot/reviewed.json (10 test documents, every change accepted by the
user) and provenance/alignment_full/reviewed.json (the other 190), checks that together they cover
every sentence and every node, and replaces the `alignment` field. Adds
`alignment_source`: "rule+review" (rule-based aligner, AL6 by program, corrections by a model
reviewer under ALIGNMENT_GUIDELINES.md; the pilot's changes were also accepted by a person).
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "dataset/data/v2"
PROV = V2 / "provenance"


def main():
    rev = {}
    for d in ("alignment_pilot", "alignment_full"):
        rev.update(json.loads((PROV / d / "reviewed.json").read_text()))
    rows = [json.loads(l) for l in open(V2 / "sentences.jsonl")]
    missing = [r["sent_id"] for r in rows if r["sent_id"] not in rev]
    bad = [r["sent_id"] for r in rows if r["sent_id"] in rev and set(rev[r["sent_id"]]) != set(r["alignment"])]
    if missing or bad:
        raise SystemExit(f"not merged: {len(missing)} sentences missing, {len(bad)} with other variables")
    changed = 0
    for r in rows:
        new = {v: list(rev[r["sent_id"]][v]) for v in r["alignment"]}
        changed += sum(new[v] != r["alignment"][v] for v in new)
        r["alignment"], r["alignment_source"] = new, "rule+review"
    with open(V2 / "sentences.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    n = sum(len(r["alignment"]) for r in rows)
    al = sum(1 for r in rows for a in r["alignment"].values() if a[0])
    print(f"{len(rows)} sentences, {n} nodes, {changed} spans changed against the rule-based alignment, "
          f"aligned {al} ({al / n:.1%})")


if __name__ == "__main__":
    main()
