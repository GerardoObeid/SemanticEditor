"""Option B of docs/EXPANSION_PLAN.md (2026-12-12): balance SENTENCES per source by adding documents.

Starts from the 400 documents of dataset/data/v3/expansion/b100 (every source at 100 documents) and adds,
per source, randomly drawn documents (seed 103) until the source's sentences (v2 + expansion) reach
the level of the largest source (Cosmopedia how-tos). Sentences are counted exactly, with the
splitter that makes the parser input (split_new_docs.split_doc).
  - News and Wikipedia: the long articles already downloaded, cut at a paragraph boundary to at most
    CAP sentences (`max_sentences` in doc_ids.json).
  - Cosmopedia stories, TinyStories: unused corpus documents, mostly the `bal_*` downloads.
  - arXiv: open-licence papers (abstract + introduction, `bal_arxiv_papers`), capped like the rest.
The 200 v2 documents are never touched: they are only counted.

Writes dataset/data/v3/expansion/doc_ids.json (every document of the expansion, with `phase`: b100 or
balance), then run:
    venv/bin/python dataset/code/v2/split_new_docs.py dataset/data/v3/expansion --clean
"""

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.argv = sys.argv[:1]  # split_new_docs reads a folder from argv
import split_new_docs as S  # noqa: E402
S.CLEAN = True  # count sentences after the same cleaning the parser input gets
from select_b100 import group  # noqa: E402

OUT = ROOT / "dataset/data/v3/expansion"
B100 = ROOT / "dataset/data/v3/expansion/b100"
SEED, CAP, MIN_KEPT = 103, 40, 4


def main():
    raw = {json.loads(l)["doc_id"]: json.loads(l) for l in open(ROOT / "dataset/corpus/raw.jsonl")}
    v2_sent = Counter(json.loads(l)["doc_id"] for l in open(ROOT / "dataset/data/v2/sentences.jsonl"))
    b100 = json.loads((B100 / "doc_ids.json").read_text())
    b100_sent = Counter(json.loads(l)["doc_id"] for l in open(B100 / "sentences.jsonl"))
    excluded = set(json.loads((B100 / "excluded.json").read_text()))
    have = defaultdict(int)
    for d, n in v2_sent.items():
        have[group(raw[d])] += n
    for d in b100:
        have[d["group"]] += b100_sent[d["doc_id"]]
    taken = set(v2_sent) | {d["doc_id"] for d in b100} | excluded
    rng = random.Random(SEED)
    chosen = []
    for d in b100:  # a short abstract can fall under MIN_KEPT once cleaned: it is left out
        n = len(S.split_doc(raw[d["doc_id"]], 0)[0])
        have[d["group"]] += n - b100_sent[d["doc_id"]]
        if n < MIN_KEPT:
            have[d["group"]] -= n
            print("left out (under", MIN_KEPT, "sentences after cleaning):", d["doc_id"], d["group"])
            continue
        chosen.append(dict(d, phase="b100"))
    target = max(have.values())
    for g in sorted(have):
        cands = [r for k, r in raw.items() if k not in taken and group(r) == g and r["n_sentences"] >= MIN_KEPT]
        if g == "arxiv-abstracts-large":  # this source is grown with papers, not more abstracts
            cands = [r for k, r in raw.items() if k not in taken and r.get("source") == "arxiv.org"]
        rng.shuffle(cands)
        added = 0
        for r in cands:
            if have[g] >= target:
                break
            kept, _ = S.split_doc(r, CAP)
            if len(kept) < MIN_KEPT:
                continue
            have[g] += len(kept)
            added += 1
            chosen.append({"doc_id": r["doc_id"], "group": g, "source": r["source"], "config": r["config"],
                           "licence": r["licence_card"], "origin": r["origin"], "n_sentences": r["n_sentences"],
                           "max_sentences": CAP, "phase": "balance",
                           **({"url": r["url"], "title": r["title"]} if r.get("url") else {})})
        print(f"{g:22s} +{added:3d} documents -> {have[g]:5d} sentences (target {target})"
              + ("  SHORT" if have[g] < target else ""))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "doc_ids.json").write_text(json.dumps(chosen, indent=1))
    print(f"{len(chosen)} documents in the expansion -> {OUT / 'doc_ids.json'}")


if __name__ == "__main__":
    main()
