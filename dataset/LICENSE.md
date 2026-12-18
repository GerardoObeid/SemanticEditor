# Licence of the dataset

DRAFT, prepared 2026-12-15, to be confirmed by the institution before release. This is not legal advice.

## In short

- **Our annotations** (UMR sentence graphs, alignments, document-level graphs, review records) and **the texts**
  are released under **Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)**,
  https://creativecommons.org/licenses/by-sa/4.0/
- **Exception: documents from TinyStories** (`source = roneneldan/TinyStories` in `data/ATTRIBUTION.jsonl`) are
  released under the **Community Data License Agreement – Sharing, Version 1.0 (CDLA-Sharing-1.0)**,
  https://cdla.dev/sharing-1-0/, as that licence asks. Their annotations follow the same licence.
- `data/ATTRIBUTION.jsonl` gives, for every document, its source, the licence of the original text, a link, and
  `release_licence`, the licence it is released under here. That file is part of this licence notice.
- The code in this repository is under the MIT licence (the repository's root `LICENSE`).

## Why CC BY-SA 4.0

The texts come from public, open-licence sources (`data/ATTRIBUTION.jsonl`, `corpus/README.md`):

| source | licence of the text | can be released under CC BY-SA 4.0 |
|---|---|---|
| English Wikipedia | CC BY-SA 3.0 (and GFDL) | yes; ShareAlike requires BY-SA, and adaptations of 3.0 material may use 4.0 |
| English Wikinews (two Hugging Face datasets) | CC BY 2.5 | yes, with attribution |
| arXiv papers (abstract + introduction) | CC BY 4.0, CC BY-SA 4.0 or CC0 1.0, per paper | yes; we kept only papers with these licences |
| arXiv abstracts (metadata) | CC0 1.0 (arXiv metadata licence, https://info.arxiv.org/help/license/index.html) | yes |
| Cosmopedia (synthetic) | Apache 2.0 | yes, with attribution |
| TinyStories (synthetic) | CDLA-Sharing 1.0 | kept under CDLA-Sharing 1.0 (exception above) |

Two Hugging Face dataset cards show a different licence from that of the text; we follow the text:
`kernelmachine/open-license-corpus` (`ccby_wikinews`, card Apache 2.0, text Wikinews CC BY 2.5) and
`UniverseTBD/arxiv-abstracts-large` (card AFL 3.0, text arXiv metadata CC0 1.0).

## PropBank

The graphs use PropBank rolesets by name (e.g. `check-08`). If the PropBank frame inventory or its FAISS index
(`propbank/data/`) is redistributed, it is derived from the PropBank frame files, licensed CC BY-SA 4.0
(https://github.com/propbank/propbank-frames). We repaired two malformed upstream files (`propbank/README.md`).

## Attribution

Cite this dataset (see `DATASET_CARD.md`) and keep `data/ATTRIBUTION.jsonl` with any copy. Changes to the original
texts: cleaned (markup, maths and tables removed), split into sentences, annotated.

## Contributions

Comments, corrections and graphs contributed by others (for example through the project's platform) are accepted
under the same licence as the document they concern (CC BY-SA 4.0, or CDLA-Sharing 1.0 for TinyStories documents),
and contributors are credited. The platform states this next to the button that sends a comment or a
proposal (an informative notice; there is no separate acceptance step).
