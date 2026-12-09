# dataset: our own UMR sentence-graph dataset

English text, sentence-level UMR graphs (PENMAN), and document-level links made by a model. It is the training and evaluation data of the parser and of the document layer in this repository.

## What it is (counted from the files)
- **99 documents, 2,271 sentences** with one graph each: `data/v1/clean_docs.jsonl` (the final sentence graphs). They come from three sets: `old40` (40 documents, 864 sentences; train 628 / dev 66 / test 170), `new20` (20 documents, 524 sentences), `new40` (39 documents, 883 sentences). The texts come from open-licence sources (Wikipedia, Wikinews, arXiv abstracts, synthetic stories and how-tos); the pool they were drawn from is `corpus/` (490 documents, 20,843 sentences).
- **Every graph passes the gate** (`code/gate/check.py`: valid PENMAN, PropBank senses and roles that exist, our structure rules). Run on `clean_docs.jsonl`: 2,271 of 2,271 pass. Passing the gate is a structure check; it does not mean the meaning is right.
- **99 document-level annotations** (`data/doclevel/d*.json`): temporal, modal, coreference and same-event links, made by a model (66 by `gemini-3.5-flash-lite`, 33 by `glm-5.3-flash`, which repaired the files Gemini got wrong) and checked by a validator, not by a person. 40 of the 99 files still list validator problems; the training-set builder leaves out the documents that still fail after cleaning (95 of 99 are used).
- **What a person checked**: the 20 `new20` documents and part of `old40` were reviewed by the user, who accepted graphs proposed with Gemini's help. No claim is made for the other sentences; the iterations that made the set consistent are listed step by step in `data/README.md`.

## Folders now
| folder | what |
|---|---|
| `corpus/` | the source texts and the scripts that fetched and cleaned them (`raw.jsonl` = 490 documents; `removed.jsonl` = 36 left out with the reason). `downloads/` holds what the fetch wrote (see `corpus/README.md`) |
| `guidelines/` | `OUR_GUIDELINES.md` (our annotation rules, the contract the gate enforces), `lexicons.json`, `spec.json`, `examples.jsonl`, `REVIEW_RUBRICS.md`, notes on sources |
| `code/` | all scripts, by job: `gate/` (the structure checker), `doclevel/` (document layer), `improve/`, `parse/`, `history/`. Which of them still run: `code/README.md` |
| `data/` | the data (see `data/README.md`) |

## Where the data went
Trainer-ready copies are outside this folder: sentence parser data in `../trainsets/sentence/`, document-level training set in `../trainsets/doclevel/`, the adapters in `../models/`. This folder keeps the source graphs and annotations.

## Not here any more (archived outside the repository)
The intermediate stages: the first parse of the corpus (`data/parse_v2`), the judging and repair work files (`data/work`, `data/revision`), the audit, fix and review files of `data/v1`, and the old trainer datasets. Scripts that need them are listed as historical in `code/README.md`. They are kept as the record of how the dataset was built, and cannot be re-run from this repository.

## Limits
- Single seed, small data: differences of 1-2 Smatch points are noise.
- The document-level layer is a documented subset (no document creation time); its links were made by a model and checked by a validator, not by a person.
- The `old40` split is by article cluster; `new20` / `new40` have no split of their own.
- Rules for the whole project are in `../CLAUDE.md`; they override this file.
