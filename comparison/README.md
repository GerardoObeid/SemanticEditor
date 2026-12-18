# comparison/: our dataset (v2) and parser against the UMR release and a large LLM

Status 2026-12-13. Details per experiment are in each folder's README; the day-by-day log is [`STATUS.md`](STATUS.md); decisions are in [`DECISIONS.md`](DECISIONS.md). Every experiment writes only to `comparison/results/<date>/<experiment>/`. Nothing outside this folder is changed by it. Nothing here is committed or pushed. Single seed (0).

**Status of our dataset (2026-12-13, as declared by its owner):** v3 (`dataset/data/v3`) is treated as gold: the revision was done with a calibrated automated fixer and some defects may remain; open items are listed per sentence in `results/2026-12-10/03_validator/FINDINGS_v2.md`. All TGF and validator numbers in this folder were computed on v2, except the validator re-run on v3 (59 messages fewer, none added; see `03_validator/README.md`, 03d).

**Formulas and how the metric works: [`evaluation/tgf/README.md`](../evaluation/tgf/README.md).** This folder holds the experiments, each with its rule written before the run.

## The question
Is our dataset (v2: 200 documents, 4,362 sentences, guidelines v1.2) a better contribution than the UMR release, and how does a parser trained on it compare with a large LLM? We measure three separate things and never mix them:

1. **Content fidelity** (does the graph keep what the text says): our metric TGF-core, no gold graph needed.
2. **Standardization** (does the graph follow the UMR format): the official UFAL validator.
3. **Parser quality** (does a model produce such graphs): Smatch against gold, TGF-core against the text, a large LLM as comparison.

## The metric in one paragraph
TGF-core (Text-Graph Fidelity) extracts anchors from the text (names, numbers, negations, events) with spaCy and GLiNER, and the same anchors from the graph with rules. Per category it computes recall (the graph kept it) and support (the text backs it), combines them as F, and takes the weighted geometric mean with equal weights over the categories present. Counts are summed over sentences first; intervals come from a bootstrap over documents (2,000 draws). It is **necessary, not sufficient**: a word list built from the text scores above every dataset, and it does not check relations.

## What we have compared, and what it shows

### Dataset against dataset (TGF-core, rules 1.1, document bootstrap)
| set | sentences | TGF-core | per category F (NAME / NUM / NEG / EVT) |
|---|---|---|---|
| release gold | 414 (all native gold) | 0.844 {0.799, 0.869} | .88 / .853 / .813 / .834 |
| our v1 | 2,271 | 0.828 {0.805, 0.847} | .885 / .710 / .840 / .889 |
| our v2 | 4,362 | 0.898 {0.887, 0.908} | .929 / .827 / .934 / .908 |

- v2 minus release: [0.026, 0.103]. v1 minus release: [-0.051, 0.034], not separable. v2 minus v1 on 98 shared documents: [0.064, 0.097].
- The release's statistics file lists 1,476 "non-partial" sentences, but 849 of them are empty placeholders (`not_in_release`); real native gold is 627 blocks, 414 distinct texts, 88 documents after removing duplicate documents. This is all there is; more release data would be auto-converted (silver).
- Limits: different texts and domains, TGF and our guidelines share an author, release has few sentences, no per-category intervals yet. v2 is below the release on numbers (0.827 vs 0.853); misses on both sides are mostly extractor limits (numbers inside names, "one", ranges).

### Same comparison with the release duplicates kept (experiments 02b and 03b; 627 gold blocks, 94 documents)
| | ours v2 | release gold, duplicates kept | release gold, deduplicated |
|---|---|---|---|
| TGF-core | 0.898 {0.887, 0.908} | 0.860 {0.824, 0.880} | 0.844 {0.799, 0.869} |
| F names / numbers / negations / events | .929 / .827 / .934 / .908 | .901 / .880 / .821 / .841 | .880 / .853 / .813 / .834 |
| v2 minus release (document bootstrap) | | [0.015, 0.071] | [0.026, 0.103] |
| validator sentence errors per 1,000 | 87 | 1,475 | 1,935 |
| missing `:aspect` / missing alignment per 1,000 | 8 / 0 | 904 / 1,923 | 1,188 / 2,870 |
| cycles per 1,000 | 55 | 75 | 106 |
Keeping duplicates moves the release closer to us (the repeated texts are richer in names and numbers and poorer in attributes), but v2 stays above on TGF-core and far below on validator errors. The release is better than ours on numbers in both versions.

### Is the comparison fair when sentences differ in difficulty? (experiment 02c)
Measured by words, graph nodes, graph depth and events per sentence: our sentences are not harder. Mean words 17.9 vs 17.6 (release), nodes 12.6 vs 11.0, depth 5.4 vs 5.1, events 3.6 vs 4.3. The release has more very short sentences (29% with 8 words or fewer, against 11% of ours). TGF-core of v2 is flat across length bins (.885 to .911); the release is lower in the middle bins (.796 at 9-15 words). With v2 re-weighted to the release's length mix, v2 minus release stays [0.024, 0.102] (duplicates kept: [0.014, 0.072]). Length does not explain the gap. Not measured: domain difficulty (names, numbers, vocabulary), which these measures do not capture.

### Dataset against the official validator (experiment 03; per 1,000 sentences)
| | ours (4,362 sent., 200 docs) | release gold (416 sent., 88 docs; the same native gold) |
|---|---|---|
| all sentence-level errors | 87 | 1,935 |
| missing required attribute (`:aspect`) | 8 | 1,188 |
| unexpected value | 6 | 522 |
| missing alignment | 0 | 2,870 |
| cycle errors | 55 | 106 |
| warning "modal strength" | 3,547 | 755 |

What a **cycle** is: the validator follows relations in the direction they are written and reports a loop when you can leave a node and return to it. It is a structural error: a graph is expected to be a tree plus re-entrant references that do not loop, and a loop makes the meaning ill-defined (A is the purpose of B and B is a part of A). Of our 161 flagged sentences, 62 are real loops (a clause that modifies a coordination and also takes it as an argument: `:purpose` + `:ARG0` 13, `:condition` + `:ARG1` 9, `:manner` + `:ARG1` 7, `:temporal` + `:ARG1` 7 ...) and 99 are false alarms from how the validator reads inverted `-of` relations (relative clauses). The release has 27 flagged, 2 real, 25 false alarms. So it is a real defect worth fixing, small in number, and not a sign that the graphs are unusable. Our fix list: `results/2026-12-10/03_validator/ours_sentence_level_messages.txt`. Other real issues of ours: 49 undefined variables, 33 events without `:aspect`, 28 repeated relations, 26 unexpected-value cases (6 `:timezone` strings, 1 `:weekday` atom, 4 `:li` atoms, 15 numbered roles with a bare value). Caveat: release side is only 416 gold sentences; document counts are not comparable (22 vs 4.7 sentences per document).

### Our parser against its gold (experiment 02, T-ours: 311 sentences, 18 documents)
| | TGF-core | NAME | NUM | NEG | EVT |
|---|---|---|---|---|---|
| v2 adapter parse | 0.842 [0.791, 0.878] | .844 | .846 | .787 | .893 |
| gold of the same sentences | 0.888 [0.842, 0.917] | | | | |

Valid senses 0.968, valid roles 0.985, 3 unreadable graphs. Plain Smatch 0.8016 (reproduced).

### Our parser against a large LLM (experiment 05): **pilot only, not a result**
17 dev sentences, `gemini-3.6-flash`, our guidelines and 5 examples: Smatch Gemini 0.691 (3 unreadable) against our model 0.751 (1 unreadable); on the 14 sentences both read, 0.778 vs 0.782. No test-set run exists. The free quota is 20 requests a day; the batched runner (10 sentences per request) waits for the reset. The API key was pasted in chat and must be rotated.

## Progress of the experiments
| # | experiment | status | outcome |
|---|---|---|---|
| 00 | common ground: sets, leakage check, scorer, bootstrap, reproduction | done | 0 leaked sentences; 0.8016 reproduced |
| 01a | does TGF react to 19 kinds of damage | done | 10 of 11 visible damages seen; blind and invariance controls 0; Smatch is blind to lost negations |
| 01b | weight stability | done | not stable pooled, so equal weights |
| 01c | alternative versions | done | V2 rejected by rule; word list beats all datasets |
| 01d, 01e | TGF-core and number rules 1.1 | done, adopted | v2 above release, v1 not separable |
| 01f | self-adapting weights, works at sentence level | done, adopted | absent categories drop out; sentence/document values unstable |
| 01g | relation component | done, not adopted | edge support mostly measures aligner and parser error; role agreement kept as preliminary |
| 01h | negation rules 1.2 | done, not adopted | text-side recall 0.93 to 0.78 |
| 01i, 01j | number rules 1.3, TIME category (rules 2.0) | done, not adopted | dates are accurate in v2 (F .94); quantities alone .778 vs release .830; headline stays rules 1.1 |
| 02 | TGF on our parser's output | done | 0.842 vs gold 0.888 |
| 03 | official validator | done, descriptive | 87 vs 1,935 errors per 1,000 sentences |
| 05 | Gemini | pilot only | waits for quota |
| 04 | base Qwen with guideline text | not built | |
| 06 | equal-amount training | not built | needs the parser session |
| 07 | blind human comparison | not built | needs two readers |
| 08 | synthesis tables | not built | |

## Claims allowed today
- v2 keeps more of its text's names, numbers, negations and events than the release gold (TGF-core, with the limits above).
- v2 has far fewer validator errors per sentence, mainly because release gold lacks `:aspect` and alignments in this layout; we have more real cycles per sentence than expected and will fix them.
- Not allowed yet: "our data is better", or any claim against Gemini. Those need equal-amount training, a blind human comparison and the Gemini test-set run.

## Next
Frozen-rules hash; per-category intervals v2 vs release; word-list baseline under rules 1.1; fix list to the dataset session (62 cycles); Gemini batched runs after the quota resets; human sample and extractor accuracy check; experiments 04, 06, 07, 08.

Run the tests with `venv/bin/python -m pytest -q comparison`.
