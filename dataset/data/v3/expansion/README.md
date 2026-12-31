# expansion: 719 documents that balance the six sources (model output to come, NOT revised)

> **2026-12-14:** the backups (`history/`, `*.before_*.jsonl`) and the work folders named below were moved out of the repository to `~/Desktop/SEMPROJ_archive/2026-12-14_v3/` (see its `MANIFEST.md`); this README keeps their names as the record of each step.

Built on 2026-12-12 following `docs/EXPANSION_PLAN.md` (option B): every source reaches about 3,400
sentences counting the 200 reviewed v2 documents, which are not touched (only counted). This folder
is the input of the Kaggle pipeline notebook (`training/kaggle/notebooks/pipeline_batch.ipynb`); attach
this folder only, not `expansion_b100` (an earlier, smaller selection kept for the record).

| source | v2 docs | v2 sentences | new docs | new sentences | total docs | total sentences | licence |
|---|---|---|---|---|---|---|---|
| News (Wikinews) | 73 | 1,115 | 85 | 2,302 | 158 | 3,417 | CC BY 2.5 |
| Wikipedia | 40 | 1,158 | 99 | 2,257 | 139 | 3,415 | CC BY-SA 3.0 / GFDL |
| Cosmopedia stories | 28 | 655 | 111 | 2,743 | 139 | 3,398 | Apache 2.0 |
| Cosmopedia how-tos | 28 | 1,009 | 72 | 2,383 | 100 | 3,392 | Apache 2.0 |
| TinyStories | 23 | 381 | 176 | 3,033 | 199 | 3,414 | CDLA-Sharing 1.0 |
| arXiv (88 abstracts + 88 papers) | 8 | 44 | 176 | 3,383 | 184 | 3,427 | abstracts CC0 (arXiv metadata); papers CC BY 4.0, CC BY-SA 4.0 or CC0 |
| **total** | **200** | **4,362** | **719** | **16,101** | **919** | **20,463** | |

How the documents were chosen
- `phase: b100` (396): the first selection, 100 documents per source (`select_b100.py`); 4 short arXiv
  abstracts were left out because fewer than 4 sentences survived cleaning.
- `phase: balance` (323): `select_balanced.py`, seed 103. News and Wikipedia: long articles already
  downloaded; stories and TinyStories: new downloads (`bal_*` batches); arXiv: open-licence papers,
  abstract + introduction (`dataset/corpus/fetch_arxiv_papers.py`: licence read per paper from arXiv,
  citations, footnotes, lists, figures and maths removed, sentences with formulas dropped). These 323
  are capped at 40 sentences, cut at a paragraph boundary (`max_sentences`).
- Each arXiv paper keeps its URL (with version), title and licence URL for attribution.

Cleaning (`dataset/code/v2/clean_text.py`, through `split_new_docs.py --clean`; counts in
`cleaning.json`): mojibake decoded, Markdown removed, "Title:" lines dropped, LaTeX accents and quotes
converted, empty parentheses (removed native-script names) and numeric references removed, enumerators
at sentence start removed; sentences with URLs, markup, LaTeX or unbalanced brackets dropped. An audit
after cleaning finds none of these left in `sentences.jsonl`.

| file | what |
|---|---|
| `doc_ids.json` | the 719 documents: id, source group, phase, origin batch, licence (and URL/title for papers) |
| `sentences.jsonl` | the parser input: `uid`, `doc_id`, `text` |
| `dropped_pieces.jsonl` | what was left out of each document, with the reason |
| `cleaning.json` | how many times each cleaning step applied |

The graphs, alignments and document links that the pipeline produces for these documents are MODEL
OUTPUT, not reviewed by a person, and must be marked as such wherever they are used or published.
200 of the documents were reviewed by models on 2026-12-30/31. The 150 of them in train moved to `../reviewed/` on 2026-12-31;
the other 50 are in `model_output/`, where `status` says which. `doc_ids.json` still lists all 719.
