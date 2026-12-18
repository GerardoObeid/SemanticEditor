"""Rename the variables of parser output to the N4 pattern s<k><first letter><n> (k = the
sentence number from sent_id), so that graphs of one document never share a variable.

    venv/bin/python dataset/code/v2/rename_vars.py IN.jsonl OUT.jsonl

Only variables change (graph structure, concepts and values do not); uses the renaming functions
of dataset/code/gate/canonicalize.py. A graph that does not parse is copied unchanged.
"""

import collections
import json
import re
import sys
from pathlib import Path

import penman

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gate"))
from canonicalize import apply_rename, fix_refs  # noqa: E402


def main(inp, out):
    n = bad = 0
    with open(out, "w") as f:
        for line in open(inp):
            r = json.loads(line)
            k = int(re.search(r"-s(\d+)$", r["sent_id"]).group(1))
            if r.get("graph"):
                try:
                    tree = penman.parse(r["graph"])
                    mapping, used = {}, collections.Counter()
                    node = fix_refs(apply_rename(tree.node, k, mapping, used), mapping)
                    text = penman.format(penman.Tree(node), indent=4)
                    penman.decode(text)
                    r["graph"] = text
                    n += 1
                except Exception:
                    bad += 1
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"renamed {n} graphs, {bad} left as they were (do not parse) -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
