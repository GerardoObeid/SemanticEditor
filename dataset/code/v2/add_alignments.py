"""Add rule-based word alignments to every v2 sentence (dataset/data/v2/sentences.jsonl).

Each row gets two fields:
  tokens     the words the spans index, from pipeline/sentences.words (punctuation and clitics apart,
             the tokenisation the parser and the platform use)
  alignment  {variable: [start, end]}, 1-indexed and inclusive over `tokens`; [0, 0] = not aligned
             (the release convention). Every node variable of the graph has an entry.
The aligner (pipeline/aligner.py) is deterministic and needs no model, so the run is reproducible.
These are the raw rule-based alignments; the reviewed ones (merge_alignments.py) replaced them, and this
script refuses to overwrite reviewed alignments unless given --force.

    venv/bin/python dataset/code/v2/add_alignments.py           # write
    venv/bin/python dataset/code/v2/add_alignments.py --dry-run # only print coverage
"""

import json
import sys
from collections import Counter
from pathlib import Path

import penman

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline"))
import aligner as AL  # noqa: E402
from sentences import words  # noqa: E402

SENTS = ROOT / "dataset/data/v2/sentences.jsonl"


def node_vars(graph):
    return [v for v, _, _ in penman.decode(graph).instances()]


def main(dry=False):
    rows = [json.loads(line) for line in open(SENTS)]
    if not dry and "--force" not in sys.argv and any(r.get("alignment_source") == "rule+review" for r in rows):
        raise SystemExit("sentences.jsonl holds reviewed alignments (merge_alignments.py); writing would replace "
                         "them with the raw rule-based ones. Use --dry-run, or --force if that is really wanted.")
    stats, by_concept, failed = Counter(), Counter(), []
    for r in rows:
        toks = words(r["text"])
        try:
            spans = AL.align(r["graph"], " ".join(toks))
        except Exception as e:  # keep the row, mark nothing aligned
            failed.append((r["sent_id"], repr(e)[:80]))
            spans = {}
        inst = {v: c for v, _, c in penman.decode(r["graph"]).instances()}
        al = {}
        for v in node_vars(r["graph"]):
            a, b = spans.get(v, (0, 0))
            al[v] = [a, b]
            stats["nodes"] += 1
            if a > 0:
                stats["aligned"] += 1
            else:
                by_concept[inst.get(v)] += 1
        r["tokens"], r["alignment"] = toks, al
    print(f"sentences {len(rows)}, nodes {stats['nodes']}, aligned {stats['aligned']} "
          f"({stats['aligned'] / stats['nodes']:.1%}), aligner errors {len(failed)}")
    print("most frequent unaligned concepts:", by_concept.most_common(15))
    for f in failed[:10]:
        print("  error", *f)
    if not dry:
        with open(SENTS, "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("written", SENTS)


if __name__ == "__main__":
    main(dry="--dry-run" in sys.argv)
