"""Experiment 01k-b: the relation-marker recall on v3, on the UMR release gold (native) and on the release's auto-converted blocks (from AMR, a sample).
Wilson 95 % intervals over cue occurrences (an approximation: occurrences of one document are not independent).

    venv/bin/python comparison/01_perturbation/rel_markers_compare.py
"""
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
import sets  # noqa: E402


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


M = load(HERE / "rel_markers.py", "rm")
P = load(ROOT / "umr_data/prepare_data.py", "prep")


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round((c - h) / d, 3), round((c + h) / d, 3)]


def partial_sample(n, seed):
    rows, seen = [], set()
    for f in sorted((ROOT / "umr_data/data/english").glob("*.umr")):
        for lines in P.read_blocks(f):
            b = P.parse_block(lines)
            if b["tier"] == "partial" and b["text"] and b["sent_graph"] and "umr-empty" not in b["sent_graph"] and b["text"] not in seen:
                seen.add(b["text"])
                rows.append({"text": b["text"], "graph": b["sent_graph"]})
    random.Random(seed).shuffle(rows)
    return rows[:n]


def main():
    v3 = [json.loads(l) for l in open(ROOT / "dataset/data/v3/sentences.jsonl")]
    rel = [{"text": r["text"], "graph": r["graph"]} for r in sets.release_gold_all()]
    part = partial_sample(5000, config.SEED)
    out = {}
    cache = {}
    for name, rows in (("v3", v3), ("release gold (native)", rel), ("release auto-converted from AMR (5,000 sampled)", part)):
        for r in rows:
            cache.setdefault(r["text"], M.cues_in(r["text"]))
        a = M.agreement(rows, cache)
        out[name] = {rel_: {**v, "recall_95": wilson(v["matched"], v["cues_in_text"])} for rel_, v in a.items()}
        print(name, flush=True)
        for rel_, v in out[name].items():
            print("  ", rel_, v["cues_in_text"], v["recall"], v["recall_95"], flush=True)
    (config.results_dir("01_perturbation") / "rel_markers_compare.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
