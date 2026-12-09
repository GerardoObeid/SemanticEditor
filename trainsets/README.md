# trainsets: the data the trainers read

| folder | what | made by |
|---|---|---|
| `sentence/` | training data of the sentence parser: `train.jsonl` 2,035 sentences (89 documents), `dev.jsonl` 66, `ours_test.jsonl` 170, `inventory.jsonl` (PropBank concept and role inventory), `align_val.jsonl` (empty placeholder for an alignment experiment that was not run) | `cd training && ../venv/bin/python -B -m sentence_parser.prepare_data` from `dataset/data/v1/` |
| `doclevel/` | training data of the document-level model: `train.jsonl` 1,966 samples (86 documents), `dev.jsonl` 94 (3), `test.jsonl` 122 (6), `stats.json`; one sample per sentence, window 6 and 8 entity-only sentences | `venv/bin/python -B dataset/code/doclevel/build_doc_training.py` (defaults reproduce these files byte for byte) |

We can regenerate both from `dataset/data/`; do not edit them by hand.
