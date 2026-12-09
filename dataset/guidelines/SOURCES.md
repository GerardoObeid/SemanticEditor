# Sources and evidence behind the guidelines

Nothing here is copied text; each line says what was read and what it was used for. Numbers come from `evidence.py` (raw English release, sentence-level graphs only, 585 files, 31,529 graphs; run 2026-11-14) and from `umr_curated/` (our curated data).

## What was read
| source | used for |
|---|---|
| [UMR 0.9 specification](https://github.com/umr4nlp/umr-guidelines/blob/master/guidelines.md) (read here: Parts 2-2, 3-1-3-6, 3-1-3-7, 3-2-1, 3-2-2, 3-3-1..3-3-6, 4-3 headings) | the base of every rule; section ids in `GUIDELINES.md` are its Parts |
| [UMR data, English](https://github.com/umr4nlp/umr-data) (commit ae46502, CC BY-SA 4.0) | what annotators actually did; spellings; role usage; coverage |
| [Building a Broad Infrastructure for Uniform Meaning Representations (LREC-COLING 2024)](https://aclanthology.org/2024.lrec-main.229.pdf) (search result only, not read in full) | six-language release, guidelines and UMR-Writer as the shared resources |
| [SETUP: Sentence-level English-To-UMR Parser](https://arxiv.org/html/2512.07068v1) (read) | UMR 2.0 English has 29,912 graphs, mostly Minecraft dialogue; fine-tuned AMR parsers reach Smatch 88.8, but on the release's own style, so those scores are not comparable with a new, stricter standard; their paper does not describe normalisation of the gold |
| [Generating Text from UMR](https://arxiv.org/pdf/2502.11973) (PDF not readable here; abstract-level facts only via search) | a rule-based UMR-to-AMR converter drops aspect, mode and collapses person concepts; shows what is lost without the UMR-only attributes |

Not read and therefore not used for any rule: the AMR guidelines (cited as `[A]` only for conventions the UMR text says it inherits), the Chinese/Czech/other-language guidelines, UMR-Writer's validation code. If one of those matters for a decision it should be read before we rely on it.

## Findings that drove decisions
1. **The release is not uniform.** `:aspect` on 1,516 of 57,552 event nodes (2.6%), in 183 of 585 files; `:modal-strength` on 1.8%; 122 distinct relations, 29 in at most three files. The curated gold is better (aspect on 64% of events) because we chose documents that had it. Silver aspect coverage is 1%: a model trained on it learns to omit aspect. -> D2, A1, section 0.
2. **Spelling.** The guidelines write `:modstr FullAff`, `:ref-person`, `:ref-number`, `:quot`, `:modpred` with capitalised values. The release writes `:modal-strength full-affirmative`, `:refer-person`, `:refer-number`, `:quote`, `:modal-predicate` with lowercase words. We follow the release spellings (values: `[R]`). SETUP's example figure shows the old capitalised form, so even published work mixes the two.
3. **Roles in the release that the guidelines do not contain:** `:possessor` (670), `:domain` (239), `:reason` (64), `:prep-*`, `:consist`, `:list-item` (43), `:refer-definiteness` (65), `:vocative` (15), `:destination` (8), `:configuration`, `:FR`, `:x :y :z :color :size` (Minecraft: 16,000+ each). -> section 8.
4. **Errors in the human release:** `:refer-person singular`/`plural` and `:refer-number 3rd` (swapped values), `:modstr` 5 times, `:mode "expressive"` quoted, 2 graphs with a duplicate triple, 5 graphs that do not decode. -> V rules; gold is the floor, not perfect.
5. **The guidelines disagree with themselves:** modal strength is a document-level relation (Part 4-3) but the examples put `:modstr` in the sentence graph; `:degree` is `Intensifier` or a lexical node `(v / very)` in two examples of the same section. The release resolves `:polarity` consistently as a node `umr-unknown` (412 uses, polar questions) and `truth-value` (45, not yet understood). -> D2, D7, D8.
   **Correction (same day):** an earlier draft called variable values of `:degree` and `:polarity` (e.g. `s5v`, `s2a`) errors and said `umr-unknown` is absent from the release. Both were wrong: those values are references to real nodes (`very`, `umr-unknown`). `:degree` in the release is 206 attribute values vs 424 lexical nodes; `:polarity` is `-` or a node.
6. **Multi-word concepts are hyphenated** (Part 3-1-3-7), so Phase 0's join of `porch light` is guideline-conformant for concepts. Names are not (`:name` nodes, Part 3-2-2-4). -> C2, C7.
7. **Passives are not marked** (Part 3-2-1: pragmatic alternations are not annotated), so active and passive must have the same graph. -> R7, a consistency check.
8. **English uses Stage 1 roles** (PropBank frames; Part 3-2-1-2); Stage-0 `:actor :undergoer` are for languages without frame files. -> R1.

## Still to verify (not claimed as facts)
- Whether our 11,198-frame index is a reduced PropBank (to measure against the full frame files and the release's own frame list).
- Which of the rarely used relations the guidelines define in a part I did not read (3-2-2-6 "Other relations" was not read in full). Rows may move from forbidden to allowed.
- The aspect decision procedure of Part 3-3-1 (read only the value list and definitions) before the judges are prompted with it.
- Whether `:li`, `:polite`, `:vocative` are used consistently enough in the release to keep.

## Reproduce
`venv/bin/python dataset/guidelines/evidence.py` writes `evidence.json` (counts, roles with file spread, attribute values).
