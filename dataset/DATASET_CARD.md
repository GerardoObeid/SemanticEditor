# Dataset card (draft, 2026-12-15)

DRAFT for the public release. Name, authors, citation and contact are still to be filled in.

## What it is

English texts annotated with Uniform Meaning Representation (UMR): one graph per sentence (PENMAN), word
alignments, and document-level graphs (temporal, modal and coreference links). The annotation follows the UMR
guidelines with the project's documented changes (`docs/brief.tex`, appendices A and B).

## Versions and quality

| part | path | size | how it was made | quality |
|---|---|---|---|---|
| v3 reviewed | `data/v3/reviewed/` | 200 documents, 4,362 sentences | built and fully revised (reviews, repair, verification, judge, document level), validated by sample by a person | blind samples: 7% of 100, 12% of 50 and 8% of 50 sentences with a major error; after the full review of 2026-12-25, 13% of 150 (95% CI 9-20, other judges); document level reviewed by models on 2026-12-30 (`data/v3/reviewed/README.md`) |
| v3 expansion | `data/v3/expansion/model_output/` | 719 documents, 15,872 sentences | parsed by the project's trained models, cleaned by rules and targeted agents; **not reviewed by a person** | silver; 17% of 200 sentences with a major error in the two blind samples of 2026-12-17 (16% and 18%; 95% CI 12-23; 25% before the long-sentence review); 200 of its documents (4,346 sentences) were reviewed by models at both levels on 2026-12-30/31 (`status` in `documents.jsonl`): 8% of 150 sentences with a major error (95% CI 5-13; 40% before) |
| v2 | `data/v2/` | 200 documents | frozen earlier version of the reviewed part | superseded by v3 reviewed |
| v1 | `data/v1/` | 99 documents | first version | historical |

The blind sample and how quality was measured: `data/v3/blind_sample/README.md`.
Use the expansion as silver training data, not as a test set.

## Sources

Six public, open-licence sources: Wikipedia, Wikinews, arXiv (abstracts, and abstract + introduction of
papers with an open licence), Cosmopedia (synthetic stories and how-tos) and TinyStories (synthetic stories).
Domains: encyclopedia, news, science, stories, how-tos. How the texts were fetched and cleaned:
`corpus/README.md`. Per-document source, link and licence: `data/ATTRIBUTION.jsonl`.

## Licence

CC BY-SA 4.0; TinyStories documents CDLA-Sharing 1.0. Details: `LICENSE.md`.

## How the annotations were made

Graphs were produced with the help of models: a trained parser and large-language-model agents drafted,
reviewed and repaired graphs, and automatic checks (a validation gate, the PropBank inventory, document rules)
were applied. People defined the rules, adjudicated disagreements and validated samples. Every sentence of the
expansion is model output and is marked as not reviewed by a person; 200 of its documents were reviewed by models.

## Known limitations

- The expansion has errors (about 17% of sentences with a major error in the two blind samples of 2026-12-17, judged by a model; 8% in the 200 documents reviewed on 2026-12-30/31).
- 665 nodes use a lemma-00 concept because the word has no PropBank roleset (guideline C11).
- Synthetic sources (Cosmopedia, TinyStories) were written by language models.
- English only.

## Contributing

Researchers can comment on graphs and propose corrections through the project's platform; proposals are
reviewed by an administrator before they enter a new version. Contributions are released under the same licence
(`LICENSE.md`, "Contributions").

## Citation

To be added.
