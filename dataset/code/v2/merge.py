"""Merge the revised waves into the final v2 sentence file.

    venv/bin/python dataset/code/v2/merge.py

Reads applied.jsonl of every work folder (pilot, costtest, wave1, wave2, replace), leaves out the
dropped and replaced documents (DROP_DOCS), and writes dataset/data/v2/sentences.jsonl:
documents in id order, sentences in document order, numbered by position (doc-s001...), with
variables renamed to s<k><letter><n> for their final position k (guideline N4). The id a sentence
had before (v1 id, new102 id, or d0040-r1 for a restored one) is kept in "source_id". Every
graph must pass the v1.1 gate; the script stops if one does not.
"""

import collections
import json
import re
import sys
from pathlib import Path

import penman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "gate"))
from canonicalize import apply_rename, fix_refs  # noqa: E402
from check_v2 import check  # noqa: E402

WORK = ROOT / "dataset/data/v2/work"
WAVES = ["pilot", "costtest", "wave1", "wave2", "replace"]
DROP_DOCS = {"d0085": "more than 20% of its sentences lost words in the source (S2a); replaced by d0125"}
OUT = ROOT / "dataset/data/v2/sentences.jsonl"


def renumber(graph, k):
    tree = penman.parse(graph)
    mapping, used = {}, collections.Counter()
    node = fix_refs(apply_rename(tree.node, k, mapping, used), mapping)
    text = penman.format(penman.Tree(node), indent=4)
    penman.decode(text)
    return text


def main():
    docs = collections.OrderedDict()
    for w in WAVES:
        for line in open(WORK / w / "applied.jsonl"):
            r = json.loads(line)
            if r["doc_id"] in DROP_DOCS:
                continue
            docs.setdefault(r["doc_id"], {})
            docs[r["doc_id"]].setdefault(w, []).append(r)
    rows, bad = [], []
    for d in sorted(docs):
        waves = docs[d]
        assert len(waves) == 1, f"{d} appears in {list(waves)}"
        (w, sents), = waves.items()
        for k, r in enumerate(sents, 1):
            new = dict(r)
            new["source_id"] = r["sent_id"]
            new["sent_id"] = f"{d}-s{k:03d}"
            new["wave"] = w
            new["graph"] = renumber(r["graph"], k)
            if check(new["graph"]):
                bad.append((new["sent_id"], check(new["graph"])))
            rows.append(new)
    if bad:
        print("gate failures:", bad[:10])
        sys.exit(1)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    sets = collections.Counter(r.get("set") for r in rows)
    print(f"{len(docs)} documents, {len(rows)} sentences -> {OUT}; by set: {dict(sets)}; "
          f"left out: {sorted(DROP_DOCS)}")


if __name__ == "__main__":
    main()
