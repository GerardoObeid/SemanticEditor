"""Choose the documents that bring every source to 100 (docs/EXPANSION_PLAN.md, decision 2026-12-12).

Per source: the number missing to reach 100, drawn with a fixed seed first from corpus documents
never used (4 to 60 sentences), then from the batches appended by corpus/append_batch.py. News
already has 73 and gets 27. Writes dataset/data/v3/expansion/b100/doc_ids.json (doc_id, group, source,
config, licence, origin, n_sentences), the input of split_new_docs.py.

    venv/bin/python dataset/code/v2/select_b100.py
    venv/bin/python dataset/code/v2/split_new_docs.py dataset/data/v3/expansion/b100
A document that keeps fewer than 4 sentences after splitting goes into excluded.json and the two
commands are run again, so another document of the same source takes its place.
"""

import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "dataset/data/v3/expansion/b100"
TARGET, SEED, MIN_S, MAX_S = 100, 100, 4, 60


def group(r):
    name = r["source"].split("/")[-1]
    if name in ("Wikinews-multilingual", "open-license-corpus"):
        return "news"
    return f"cosmopedia:{r['config']}" if name == "cosmopedia" else name


def main():
    used = {json.loads(l)["doc_id"] for l in open(ROOT / "dataset/data/v2/documents.jsonl")}
    ex = OUT / "excluded.json"  # documents left with under 4 sentences after splitting (titles, lists)
    excluded = set(json.loads(ex.read_text())) if ex.exists() else set()
    raw = [json.loads(l) for l in open(ROOT / "dataset/corpus/raw.jsonl")]
    now = Counter(group(r) for r in raw if r["doc_id"] in used)
    rng = random.Random(SEED)
    chosen = []
    for g in sorted(now):
        need = max(0, TARGET - now[g])
        cand = [r for r in raw if r["doc_id"] not in used and r["doc_id"] not in excluded and group(r) == g and MIN_S <= r["n_sentences"] <= MAX_S]
        old = [r for r in cand if not r["origin"].startswith("b100_")]
        new = [r for r in cand if r["origin"].startswith("b100_")]
        rng.shuffle(old)
        rng.shuffle(new)
        pick = (old + new)[:need]
        print(f"{g:22s} now {now[g]:3d} need {need:3d} pool {len(old):3d} new {len(new):3d} -> {len(pick)}"
              + ("  SHORT" if len(pick) < need else ""))
        chosen += [{"doc_id": r["doc_id"], "group": g, "source": r["source"], "config": r["config"],
                    "licence": r["licence_card"], "origin": r["origin"], "n_sentences": r["n_sentences"]}
                   for r in pick]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "doc_ids.json").write_text(json.dumps(chosen, indent=1))
    print(f"{len(chosen)} documents, {sum(c['n_sentences'] for c in chosen)} sentences -> {OUT / 'doc_ids.json'}")


if __name__ == "__main__":
    main()
