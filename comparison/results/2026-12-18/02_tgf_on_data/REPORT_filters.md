# Three ways to filter false positives of TGF-C's text side (01ag, 2026-12-18)

Script `filters_compare.py`; numbers `filters_compare.json`; removed anchors (first 4,000) `filters_removed.jsonl`. Rules 4.1 are the base next to every row. Graphs untouched, read only, no LLM, single seed.
Variants only remove or trim TEXT anchors after the normal extraction. "Removed" = text anchors taken away; "covered" = of those, anchors the graph DID name (true anchors lost). dTGF-C = change of TGF-C with a paired document bootstrap [95%] (500 draws).
Sets: expansion arXiv 3,312 sentences (where the cases were read), expansion other sources (2,000 sample, seed 0), v3 reviewed 4,362; NOT used to write anything: release gold 414 (PTB-tokenised text, as the release gives it) and the AMR-converted part of the release 3,704. Not tested: NUM (the number module is already regex based and guidelines 1.5 just changed what the graph writes for percentages/references).
Variants: O1 = spaCy Matcher patterns; O2 = parse/POS rules; O3 = tighter GLiNER filter. O1b: "The/a/this + lowercase words" spans and plural acronyms (LLMs); O2a: drop a name whose syntactic root is tagged NOUN; O2c: keep only roots tagged PROPN; O3: threshold or labels (label removal is applied after GLiNER, not by re-running it with fewer labels).

## NAME (F of names; removed / covered)
| variant | arXiv | other sources | v3 | release gold | AMR release |
|---|---|---|---|---|---|
| 4.1 base F | 0.875 | 0.929 | 0.924 | 0.874 | 0.765 |
| O1a "et al." trimmed | 0.897; 0/0 | 0.929; 0/0 | 0.924; 0/0 | 0.874; 0/0 | 0.765; 0/0 |
| O1 (a + generic det+common noun + plural acronym) | 0.922; 30/0 | 0.938; 27/0 | 0.930; 44/0 | 0.886; 5/0 | 0.787; 67/0 |
| O2a root is common noun | 0.909; 64/20 | 0.948; 103/43 | 0.942; 296/134 | 0.938; 33/6 | 0.864; 323/32 |
| O3a threshold 0.80 | 0.887; 165/120 | 0.944; 176/118 | 0.934; 502/365 | 0.877; 23/17 | 0.805; 234/75 |
| O3b threshold 0.90 | 0.919; 356/258 | 0.951; 510/401 | 0.944; 1,495/1,181 | 0.885; 67/49 | 0.835; 579/257 |
| O3c no "organization" label | 0.880; 277/213 | 0.940; 304/239 | 0.928; 1,044/873 | 0.867; 56/45 | 0.759; 313/199 |

dTGF-C (O1 / O2a / O3b): arXiv +0.011 [+0.006, +0.019] / +0.008 / +0.011; other +0.002 / +0.005 / +0.006; v3 +0.001 / +0.004 / +0.005; release gold +0.003 [+0.001, +0.007] / +0.015 [+0.010, +0.027] / +0.003 [-0.005, +0.009]; AMR release +0.006 / +0.025 / +0.018.

## NEG (F of negation; removed / covered)
| variant | arXiv | other | v3 | release gold | AMR release |
|---|---|---|---|---|---|
| 4.1 base F | 0.937 | 0.914 | 0.935 | 0.807 | 0.846 |
| O1 patterns (not only/just/to mention, no matter, no-X) | 0.973; 18/0 | 0.934; 10/0 | 0.947; 15/2 | 0.802; 2/2 | 0.849; 19/8 |
| O2a head is not an adverb/conjunction | 0.938; 5/4 | 0.914; 6/5 | 0.937; 9/6 | 0.795; 5/5 | 0.849; 28/13 |

## Reading
- **Time**: the filters add nothing noticeable. Only the filter step, per 20,000 sentences: O1 0.4-0.7 s for names and 0.2 s for negation, O2 0.02-0.04 s, O3 0.02-0.07 s. The base extraction (spaCy parse + GLiNER) already runs and costs minutes (43 s for the 414 release sentences, 384 s for v3). Efficiency does not separate the options; accuracy does.
- **O1 (patterns) is the cleanest for names**: it removes few anchors (5 to 67 per set) and none was a name the graph had (0 covered in all five sets). It helps where it was written (arXiv +0.011 TGF-C) and still gives a small positive change on data it was not written on (release gold +0.003, AMR +0.006), where it removes only generic phrases such as "The planner", "The country", "The transformer architecture". The "et al." trim only matters in arXiv (0 elsewhere, no harm).
- **O2 (root tagged NOUN) helps most on the data NOT used (release gold +0.064 NAME F, +0.015 TGF-C; AMR +0.099)** and little on ours (+0.018 in v3), so it does not favour our data. But it also removes real names: 134 of the 296 removed in v3 are names our graph has (KMOM-TV, KVKM-TV, Steegmans, Rays), 31-45 % in our sets and 10-18 % in the release sets, because the tagger calls rare names nouns. It is a tagger error being used as a filter, so I would not adopt it as is.
- **O3 (tighter GLiNER) loses real names**: 70-80 % of what a stricter threshold removes in our data is covered by the graph (v3, threshold 0.90: 1,181 of 1,495). The F of names goes up (+0.02) only because the metric's precision term improves when text anchors are removed, not because the anchors were false. Dropping the organization label hurts the release (F -0.007) and gains little. Not recommended.
- **NEG**: patterns work where the problem is (arXiv F 0.937 to 0.973, 18 removed, none covered; other sources 0.914 to 0.934; v3 0.935 to 0.947) but on the release gold they cost 0.005 (2 removed, both covered: the release annotates them), so the benefit is not universal; the dependency version does not catch "not only" (the parser attaches "not" to the verb, not to "only"): it removes 5 and 4 of them are covered. Not recommended.
- **Caveat**: "covered" assumes the graph is right (release gold: written by people; ours: reviewed or parser output). A removed uncovered anchor is a miss removed, not proven false: I did not read all of them. F going up after removing anchors is not by itself evidence of quality, since the metric's precision term rewards fewer text anchors; the share of covered anchors lost is the check.
- **Proposal** (not implemented in the library, awaits decision): rules 4.3 = 4.1 + O1 for names (et al. trim, generic "the + common noun", plural acronyms) and for negation (not only/just/to mention, no matter, no-X), reported next to 4.1. The name list can be extended with more patterns, but acronyms of common nouns (EMA, GRN, FSA, CNN) cannot be told apart from real acronyms (NASA, IBM) by token patterns, so they stay. Name "4.3" because my 4.2 is the copula rule. Adopting it means recomputing every TGF value in the brief.
