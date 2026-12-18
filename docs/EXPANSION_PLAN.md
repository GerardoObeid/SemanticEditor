# Dataset expansion plan (2026-12-12; target raised to 100 per source)

Goal: the same number of documents from every source, then new genres where the parser is weak.
Two phases. Nothing here has been run yet.


## Status 2026-12-13: model output done
The whole pipeline (vLLM, 2x T4, about 3 h) produced graphs, alignments and document links for all
719 expansion documents: `dataset/data/v3/expansion/model_output/` (not reviewed; README there). Next:
decide what to review (all, flagged only, or publish marked as model output).

## Status 2026-12-12 (evening): option B built
Sentences are balanced too: `dataset/data/v3/expansion/` has 719 new documents (16,101 sentences);
with v2 every source has about 3,400 sentences (100-199 documents). Details, licences and cleaning in
its README. Next: the Kaggle pipeline run (model output, not reviewed).

## Decision 2026-12-12: 100 per source, model output first
The target is **100 documents per source** (600 in the balanced core). All new documents go through
the models first (v2 sentence parser, v2 document-level model, rule-based aligner) and are kept as
**model output, not revised**. Whether they are then reviewed, partly reviewed (flagged sentences plus
a random sample) or published as clearly marked unrevised model output is decided afterwards.

New documents: 4 to 60 sentences (pool documents outside that range are not used; downloads are
filtered to it). Needs:

| source | now | to add | from the pool | to download | fetched (with margin) |
|---|---|---|---|---|---|
| News | 73 | 27 | 27 | 0 | 0 |
| Wikipedia | 40 | 60 | 16 | 44 | 53 |
| Cosmopedia stories | 28 | 72 | 32 | 40 | 48 |
| Cosmopedia how-tos | 28 | 72 | 22 | 50 | 60 |
| TinyStories | 23 | 77 | 36 | 41 | 49 |
| arXiv abstracts | 8 | 92 | 20 | 72 | 86 |
| **total** | 200 | **400** | 153 | 247 | 296 |

The 70-per-source tables below are kept as the first version of the plan.

## Where we are
**Status 2026-12-13 (evening):** targeted polish done (rules + 61 agents on the 3,655 flagged sentences): gate issues 2,164 -> 7, validator messages 2,318 -> 705, TGF 0.851 -> 0.872 (v3 0.898); still NOT reviewed by a person; see `dataset/data/v3/expansion/model_output/README.md` and `dataset/data/v3/expansion/work/polish/REVIEW_LISTS.json`.

**Status 2026-12-13:** the 719 expansion documents (16,010 sentences after the splitting fix) are
parsed by the model, NOT REVIEWED: `dataset/data/v3/expansion/model_output/` (22 sentences without a
valid graph, 3,676 with v2-gate issues). The 114 documents whose splitting changed were parsed again
and replaced. The 200 reviewed v2 documents are unchanged (checksums verified). No review by agents
for now. The table below is the state before the expansion.

v2 has 200 documents (4,362 sentences) from six sources. Counts and what the downloaded but unused
pool (`dataset/corpus/raw.jsonl`, already cleaned, never parsed) still holds:

| source | licence | documents | sentences | unused pool |
|---|---|---|---|---|
| News (Wikinews, two mirrors of one source) | CC BY 2.5 | 73 | 1,115 | 110 |
| Wikipedia | CC BY-SA 3.0 / GFDL | 40 | 1,158 | 58 |
| Cosmopedia stories (synthetic) | Apache 2.0 | 28 | 655 | 32 |
| Cosmopedia how-tos (synthetic) | Apache 2.0 | 28 | 1,009 | 27 |
| TinyStories (synthetic) | CDLA-Sharing 1.0 | 23 | 381 | 37 |
| arXiv abstracts | CC0 (arXiv metadata) | 8 | 44 | 26 |

## Phase 1: 70 documents per source

| source | now | to add | from the pool | to download (fetch with margin) |
|---|---|---|---|---|
| News | 73 | 0 | 0 | 0 (a random 70 form the balanced core) |
| Wikipedia | 40 | 30 | 30 | 0 |
| Cosmopedia stories | 28 | 42 | 32 | 10 (fetch 15) |
| Cosmopedia how-tos | 28 | 42 | 27 | 15 (fetch 20) |
| TinyStories | 23 | 47 | 37 | 10 (fetch 15) |
| arXiv abstracts | 8 | 62 | 26 | 36 (fetch 50) |
| **total** | 200 | **223** | 152 | 71 (fetch about 100) |

Result: 423 documents, about 9,000 sentences (about 4,700 new). The balanced core is 6 x 70 = 420
documents; the 3 extra news documents stay in the data, outside the core.

**Documents are equal, sentences are not.** With a cap of 40 sentences, a how-to has about 38
sentences and an arXiv abstract about 5, so 70 how-tos are about 2,600 sentences and 70 abstracts
about 380. The report gives both counts; training can weight sources if needed. Phase 2 can lengthen
the science part with open full papers (abstract + introduction).

### Steps
0. **Settle the open rules first**, so the new data follows them: (a) "as + noun" (`represent texts
   as graph structure`): one relation, documented; (b) an aspect step for ability and general
   properties (`a dataset that is able to represent`), before the final default `performance`;
   (c) the length cap below. Then decide whether (b) is also applied to v2 (about 600 events to
   re-judge).
1. **Download the top-ups** with `dataset/corpus/fetch_texts.py`, new batch `balance70`, new seed,
   ids from `d1200`, same filters as before (prose only, no maths, markup or tables). The licence of
   each source is read from its dataset card and stored in `downloads/sources.json`.
2. **Clean** the new batch with the functions of `build_corpus.py`. `build_corpus.py` refuses to
   rebuild `raw.jsonl` (its ids were renumbered), so a small script appends the new batch with new
   ids and leaves the 490 existing rows untouched.
3. **Select** with a fixed seed per source; exclude duplicates of the 200 documents. Length: at least
   4 sentences; documents longer than 40 sentences are cut at a paragraph boundary to their first
   40 or fewer, and the cut is recorded (`cut_at`).
4. **First pass, no agent tokens:** v2 sentence parser and v2 document-level model on Kaggle, the
   rule-based aligner; gate on every graph.
5. **Pilot:** 12 documents (2 per source) through the full review: sentence level, document level,
   alignments. Measure tokens and how much the reviewers change. Stop here and decide.
6. **Full review** in waves by source, with the same workflows as v2.
7. **Splits:** the 200 documents keep their split. New documents are split by document within each
   source, 80 / 10 / 10, so the test set gains about 22 documents from every source.
8. **Measure:** retrain the sentence parser and the document-level model, TGF on the new data, the
   counts of the report.

### Cost (projection from the v2 runs; the pilot replaces it with measurements)
v2 cost per sentence: about 13k tokens at the sentence level (first parser, weaker), 7k at the
document level, 2k for alignments. Starting from the v2 models, the sentence and document reviews
should change less but still read everything, so about 8-10k and 4-5k. For about 4,700 sentences:
**65-80M tokens**, plus about 2-3 GPU hours on Kaggle for parsing.

## Phase 2: new genres
After phase 1, add the genres the parser has barely seen (the example of 2026-12-11 failed on
`represent X as Y` and invented a possessor in academic prose):

| genre | source | licence |
|---|---|---|
| academic / technical | ACL Anthology papers from 2016 on; arXiv papers licensed CC BY or CC0 | CC BY 4.0 / CC0 |
| official / regulatory | GOV.UK guidance | Open Government Licence v3.0 |
| educational | Wikibooks | CC BY-SA 4.0 |
| travel / descriptive | Wikivoyage | CC BY-SA 4.0 |
| narrative with dialogue | Project Gutenberg short stories | US public domain |

Start with 10 documents per new source as a pilot, then decide the size (70 each would be 350 more
documents). Papers need maths preprocessing, to be written as rules before the pilot: drop display
equations and sentences that are mostly formula; replace an inline formula by a placeholder
(`[MATH]`) when the sentence's prose matters, with one fixed way to graph it.

## Licences
- Every source allows modification and redistribution; no NC or ND licence is used.
- Per document we keep the source, the row or URL, the licence and the attribution.
- Two share-alike licences are mixed: CC BY-SA (Wikipedia, Wikibooks, Wikivoyage) and CDLA-Sharing
  (TinyStories). Their terms are not obviously compatible, so the release should give each subset
  its own licence instead of one licence for the whole dataset. To check before publishing.
- arXiv: only metadata (CC0) or papers whose own licence is CC BY / CC0; most arXiv papers use
  arXiv's default licence, which does not allow redistribution.
