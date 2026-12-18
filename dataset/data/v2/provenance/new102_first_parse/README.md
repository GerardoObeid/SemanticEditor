# new102: 102 new documents parsed once, nothing repaired

First pass of the v2 dataset on 102 documents of `dataset/corpus/raw.jsonl` that v1 did not use (`doc_ids.json`: id, source, licence). The revision pass of v2 takes these graphs next; we ran no rules, judge or repair here.

| file | what |
|---|---|
| `sentences.jsonl` | 2,055 sentences with the original spelling (`uid`, `doc_id`, `text`), made by `dataset/code/v2/split_new_docs.py` |
| `dropped_pieces.jsonl` | the 269 pieces we did not keep and why: titles, headings, list items, one-word fragments |
| `parsed.jsonl` | the parser's output, one row per sentence in the order of `sentences.jsonl`: `doc_id`, `sent_id`, `set` = `new102`, `text`, `graph` (`null` when no valid graph came out) |

How we parsed. The current sentence adapter (`models/sentence_parser/adapter`, the 2026-12-05 run), greedy decoding, full output vocabulary, with `sentence_parser.predict` through `training/kaggle/notebooks/parse.ipynb` on Kaggle (60-65 minutes; it used one of the two T4s). The parser reads the sentence as written, so `text` keeps the original spelling ("don't", not "do n't"); only the word tokens used for alignments are split afterwards.

What the first pass looks like (counted from `parsed.jsonl`; the gate is `dataset/code/gate/check.py`):
- 2,040 of 2,055 sentences came out as a valid graph; 15 did not (`graph` is `null`).
- 1,543 of the 2,040 valid graphs pass the gate (75.6%). The failures are mostly `role_not_in_frame` (249), `frame_unknown` (158), `aspect_on_non_event` (63), `role_not_allowed` (57) and `aspect_missing` (45).
- 342 nodes carry a `-00` sense; 237 of them are a lemma that has a PropBank frame (`leave` 26, `shut_down` 7, `carry_out` 6, `take_over` 6, `break_down` 5).

The gate checks structure, not meaning, and these graphs were not read by a person.
