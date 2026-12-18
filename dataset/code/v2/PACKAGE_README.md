# UMR dataset and model configurations

English texts annotated with Uniform Meaning Representation (UMR): sentence graphs, word alignments and document-level links, plus the
configurations and scores of the models trained on them. **Work in progress, not a public release. Model weights are not included.**

## Data (`data/`)
| part | documents | sentences | quality |
|---|---|---|---|
| `v3_reviewed` | 200 | 4,362 | revised by language-model agents, checked by sample by a person. Blind samples: 7% of 100, 12% of 50 and 8% of 50 sentences with a major error |
| `v3_expansion` | 719 | 15,872 | **silver**: written by our parser, then cleaned by rules and agents; no person reviewed it. Blind samples: 17% of 200 sentences with a major error (95% interval 12-23) |

A model judged the blind samples. Some graphs were corrected after them. Use the expansion for training only, never as a test set.

- `*/sentences.jsonl`: `sent_id`, `doc_id`, `split`, `text`, `tokens`, `graph` (PENMAN), `alignment` (variable -> [first, last] token, counted from 1;
  [0, 0] = no word).
- `*/documents.jsonl`: `doc_id`, `split`, `domain`, `source`, `licence`, and the links: `temporal` (event, rel, other), `modal` (source, strength, event),
  `coref` and `same_event` (chains of variables), `relations` (rel, from, to). A variable such as `s12t` belongs to sentence 12.
- `*/umr/*.umr`: the same content in UMR text format, one file per document.
- Some sentence numbers are missing in the expansion: their source text was damaged, so they were left out. Their links were removed too, so about 100
  events of other sentences have no temporal link.
- `ATTRIBUTION.jsonl`: source, link and licence of every document. `LICENSE.md`: CC BY-SA 4.0, except TinyStories documents (CDLA-Sharing 1.0). Draft.

The annotation follows UMR with documented changes: read `guidelines/OUR_GUIDELINES.md` (the amendments at the end override older text) before
comparing with the official release. For example, possession is `have-91`, and `:modal-strength` is in the sentence graph.

## Splits (`data/splits.json`): read this before testing
There are two, and they do not match:
- `v3`: the standard split (train 173, dev 9, test 8 + 10 documents), also in the `split` field and in `trainsets/`. Every expansion document is train.
- `sentence_parser_919`: the split of the newest model (20 dev and 40 test documents, all from `v3_reviewed`).

**12 of the 18 test documents of `v3` were in the training data of `sentence_parser_919`.** Test that model only on its own 40 test documents.

## Models (`models/`)
All are LoRA adapters (r 32, alpha 64) on `Qwen/Qwen3-1.7B`, except the alignment head. One seed each.

| folder | trained on | test score |
|---|---|---|
| `sentence_parser_919` | 19,046 sentences, v3 + expansion, 8 epochs | Smatch 0.839 on its own 868 test sentences |
| `sentence_parser_v2` | 3,876 sentences, reviewed part (v2), 5 epochs | Smatch 0.802 on the 311 test sentences of the `v3` split |
| `doclevel_v2` | 3,876 samples, 4 epochs | link F1 0.833 (gold graphs as input) |
| `alignment_head_v2` | reads the hidden states of `sentence_parser_v2` | exact span 0.950 (gold graphs as input) |

The two sentence scores come from different test sets: do not compare them. All the models were trained BEFORE the last corrections of the data,
so a new training on these files will not reproduce them exactly. The references were revised by models, so a score is agreement with them.

Files: `train_config.json` (hyperparameters), `adapter_config.json` (LoRA), `keep_tokens.json` (reduced output vocabulary), `metrics.json`;
`inference_config.json` has the decoding settings. `serving` and platform code are not included.

## Train a sentence parser
```
pip install -r code/requirements.txt
cd code/training
python -m sentence_parser.train --data ../../trainsets/sentence_v3 --out runs/v3
python -m sentence_parser.train --data ../../trainsets/sentence_v3_plus_expansion --out runs/v3_plus_expansion
```
`trainsets/` has both versions with the same dev (175) and test (311) sentences, so the two runs can be compared. `--smoke` makes a quick trial.
The two `prepare_data.py` files need the full repository and do not run from this package; the document-level training data is not included.
