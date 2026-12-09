# umr_curated: clean English UMR sentence-graph dataset

**Only `data/inventory.jsonl` (the PropBank concept and role inventory the parsers use) is in the repository.** The release-derived files `train/dev/test/documents_gold.jsonl` are git-ignored; see `umr_data/README.md` for how the release was used and how to get it again. The statements below describe the full folder.

We built it from the English UMR release (`umr4nlp/umr-data`, licence **CC BY-SA 4.0**: derived data keeps this licence and the attribution). We left the raw release untouched in `umr_data/`. Our build code (`umr_curation/`) was in `legacy/umr_curation/`; that folder no longer exists (checked 2026-11-29), so we cannot rebuild this dataset from the repo. The files here are the shipped result.
You can check the data at any time with `python umr_curated/validate.py` (needs only `penman`; exit code 1 on any failure).

## Guarantees (all checked by `validate.py`)
* **No `:wiki`** anywhere (we removed it, no side field).
* **One input, one output**: every text (lower-cased, alphanumerics only) appears once in the whole dataset, with exactly one graph. We resolved duplicates this way: gold -> the richest annotation (most aspect / modality / number / person / polarity attributes); silver with several graphs -> the strict-majority graph, and where there is no majority the **largest** graph (most triples) is kept (`resolution` field; in the final train set 1,500 silver are `single` and 2 `majority`, none `largest`: the no-majority cases were nearly all Minecraft).
* **Duplicate gold documents removed**: when two documents annotate the same article, we keep one primary document (the one with the most document-level annotation). we removed 6 duplicate documents; their sentences count as alternate references only in dev/test.
* **Every graph strictly valid** PENMAN (one complete graph, nothing after the root).
* **Silver only trusted**: auto-converted (AMR -> UMR) we drop sentences with a concept that is not trusted or a numbered role that PropBank forbids for that frame. We never drop gold (issues are listed in `flags`).
* **Split by article cluster** (documents sharing >= 50% of their sentences stay together): no leakage between train / dev / test; no cluster above 20% of dev or test. dev and test contain **gold only**.

## Files (`data/`)
These are RELEASE documents (`english_umr-*` ids), not ours. Counted by distinct `doc_id` (2026-11-29): train 169 documents, dev 35, test 30; 234 in all, with no document in two files. `documents_gold.jsonl` lists 88 release documents, all of them in those files (782 sentences there). None of them is one of our `d0*` documents. The 287 gold training sentences come from 24 documents.

| file | records | content |
|---|---|---|
| `train.jsonl` | 1,789 = 287 gold + 1,502 silver | training set |
| `dev.jsonl` | 62 gold (35 article clusters) | model selection |
| `test.jsonl` | 61 gold (30 clusters) | final report, once |
| `documents_gold.jsonl` | 88 primary gold documents (7 carry a document-level annotation) | for the document-level phase |
| `inventory.jsonl` | 11,267 concepts | concept source/trust and the PropBank roles allowed (used for evaluation and silver filtering) |
`report.json` holds the build statistics and the Minecraft gate evidence, `MANIFEST.json` the checksums.

## Minecraft silver: excluded (it failed its own quality gate)
88% of the converted (silver) data is Minecraft block-world dialogue. We keep it only if it is well annotated AND large enough: annotated in >= 2 documents with agreeing graphs (Smatch of the two most common variants >= 0.9), >= 6 words, >= 8 triples, at most 3 sentences per normalised template, and at least 300 sentences in the end. Measured on all 8,490 candidate sentences:
* annotated in >= 2 documents and agreeing: 1,474; after the size filter 1,428, but these are only **38 distinct templates** ("[Builder puts down a colour block at X: Y: Z:]"); after the template cap **42 sentences** < 300 -> the whole Minecraft silver set is dropped. The other 6,700 candidates have a single annotation (no agreement evidence).
* it is also thin: 1.6 attributes per graph against 6.0 in gold (aspect in 1% of the graphs against 94%).
Gold Minecraft sentences (15: 1 train, 6 dev, 8 test) are gold and stay. Our gate was code (`umr_curation/export_dataset.py`, now only in the removed `legacy/` folder); the shipped data records its outcome in `report.json`.

## Record format (`train/dev/test`)
`uid`, `doc_id`, `cluster` (article cluster), `tier` (`gold` | `silver`), `text` (space-tokenised, as in the release), `graph` (PENMAN, original variable names), `n_copies` (how many times the text occurred in the release), optional `flags` (gold only: concept/role issues, kept), `alternates` (dev/test only: other gold annotations of the same text), `resolution` (silver: `single` | `majority` | `largest`).

## Known limits (honest)
* Only 287 gold training sentences (24 documents; one conversation, `0004`, makes up about half). Silver (1,502) is non-Minecraft, auto-converted AMR: consistently styled, thin on UMR attributes, not manually checked.
* Dev (62) and test (61) are small: do not interpret differences below about 0.05 Smatch.
* 28 of 62 dev and 21 of 61 test gold graphs use a concept the silver inventory does not trust (`flags`): we keep them because they are gold.
* The document-level annotation exists for 7 documents only (`documents_gold.jsonl`).
