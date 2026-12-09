#!/bin/sh
# ONE script for the whole text corpus (from the repo root: sh dataset/corpus/make_corpus.sh).
# NOT run during the 2026-12 reorganisation: it needs the network, and the ids of corpus/raw.jsonl were renumbered afterwards
# (renumber_corpus.py), so build_corpus.py refuses to overwrite while corpus/id_map.json exists. What it would produce is
# already here: corpus/downloads/raw.jsonl (the 526 downloaded documents: batches first_set 355, first_set_refetched_whole 65, long_set 106) and corpus/raw.jsonl (490 documents).
set -e
F=dataset/corpus/fetch_texts.py
# 1. first set (about 420 documents, default sources, seed 0) -> corpus/downloads/raw.jsonl (batch first_set)
python3 $F
# 2. long, whole, prose-only documents (a Python with pyarrow is needed for --local; see the header of fetch_texts.py)
#    -> corpus/downloads/raw.jsonl (batch long_set)
python3 $F --batch long_set --min-sentences 80 --max-sentences 200 --prose-only \
    --sources wikimedia/wikipedia:20231101.en --per-source 40 --id-start 1000
# 3. batch first_set_refetched_whole: the first-set documents that the old fetcher cut at 4,000 characters, fetched again whole.
#    No command was recorded for it: those rows stay as they are.
# 4. merge, clean, drop maths/markup/tables -> corpus/raw.jsonl, removed.jsonl, summary.json
venv/bin/python dataset/corpus/build_corpus.py
