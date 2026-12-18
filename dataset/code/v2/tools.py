"""Small command-line helpers for the v2 reviewers (people or model agents).

    venv/bin/python dataset/code/v2/tools.py frames LEMMA [LEMMA ...]   # rolesets of each lemma
    venv/bin/python dataset/code/v2/tools.py check < graph.txt         # v1.1 gate on one graph
    venv/bin/python dataset/code/v2/tools.py check --text "..." < graph.txt   # plus the flags
    venv/bin/python dataset/code/v2/tools.py checkfile FILE.jsonl   # many graphs at once: one
        JSON object per line with "id", "text", "graph"; prints one result line per object
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))


def frames(lemmas):
    want = {w.lower().replace(" ", "_") for w in lemmas}
    want |= {w.replace("-", "_") for w in want}
    for line in open(ROOT / "propbank/data/frames.jsonl"):
        r = json.loads(line)
        if r["lemma"] in want:
            roles = "; ".join(f"{k}: {v}" for k, v in r["roles_detail"].items())
            print(f"{r['frame_id']}  ({r['name']})  {roles}")


def check_one(argv):
    from check_v2 import check, flags

    graph = sys.stdin.read()
    text = argv[argv.index("--text") + 1] if "--text" in argv else None
    issues = check(graph)
    print("PASS" if not issues else "FAIL: " + ", ".join(issues))
    if text is not None:
        f = flags(graph, text)
        if f:
            print("flags: " + ", ".join(f))


def check_file(path):
    from check_v2 import check, flags

    for line in open(path):
        if not line.strip():
            continue
        r = json.loads(line)
        issues = check(r["graph"])
        f = flags(r["graph"], r.get("text", ""))
        print(f"{r.get('id')}: " + ("PASS" if not issues else "FAIL: " + ", ".join(issues))
              + (("  flags: " + ", ".join(f)) if f else ""))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "checkfile":
        check_file(sys.argv[2])
        sys.exit()
    if len(sys.argv) < 2 or sys.argv[1] not in {"frames", "check"}:
        print(__doc__)
    elif sys.argv[1] == "frames":
        frames(sys.argv[2:])
    else:
        check_one(sys.argv[2:])
