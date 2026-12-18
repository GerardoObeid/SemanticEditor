# Why the SETUP parser scores so high, and what its data contains (2026-12-17)

SETUP (Markle, Gutierrez Bach and Wein, LREC 2026, arXiv 2512.07068) reports the highest English UMR parsing scores we know of: Smatch
88.8, SMATCH++ 91.0 (fine-tuned BiBL, its Table 5). It trains and tests on the English part of UMR 2.0. We measured that data in our copy
of the release (`umr_data/`, 30,683 sentences with a graph and a text; the paper counts 29,912, so the copies may differ a little).
Scripts: `dataset/code/v2/release_variety.py`, `dataset/code/v2/release_copy_baseline.py`.

## Variety
| | release, all | its Minecraft part | release, manual graphs | our v3 | ours, v3 + expansion |
|---|---|---|---|---|---|
| sentences | 30,683 | 26,502 (86%) | 629 | 4,362 | 20,235 |
| distinct sentences | 13,726 (45%) | 9,866 (37%) | 413 | 4,357 | 20,084 (99%) |
| running words | 282,890 | 224,834 | 8,422 | 77,653 | 357,618 |
| distinct words | 8,164 | 2,053 | 1,843 | 11,666 | 25,002 |
| distinct concepts | 5,573 | 1,466 | 1,352 | 7,386 | 16,207 |
| distinct PropBank rolesets | 2,419 | 581 | 618 | 2,315 | 3,975 |
| share of the text covered by its 100 most common words | 82% | 92% | 54% | 41% | 41% |

Same amount of text (random samples of 70,000 running words, mean of 10):
| | release, all | its Minecraft part | our v3 | ours, v3 + expansion |
|---|---|---|---|---|
| distinct words | 3,906 | 1,229 | 11,110 | 11,870 |
| distinct concepts | 2,910 | 941 | 7,047 | 7,831 |
| distinct rolesets | 1,295 | 361 | 2,209 | 2,195 |

30,054 of the 30,683 graphs (98%) are marked `partial_conversion`: converted from AMR by program. The release's own non-Minecraft
text is varied (at 30,000 words: 5,104 distinct words and 1,667 rolesets; our v3: 7,215 and 1,522), but it is only 3,569 sentences.

## A parser that learns nothing
It copies the graph of the most similar training sentence. Smatch:
| | random split | document split | our data, document split |
|---|---|---|---|
| test sentences | 2,941 | 3,039 | 180 |
| whose exact text is in training | 1,656 (56%) | 1,772 (58%) | 0 |
| **all** | **73.9** | **74.7** | **32.7** |
| Minecraft | 82.8 | 82.0 | - |
| rest | 33.5 | 36.1 | 32.7 |

More splits of the release, without repeated texts (same script):
| | no test text in training | each text once | each template once |
|---|---|---|---|
| test sentences | 2,941 | 1,658 | 1,145 |
| **all** | **74.6** | **55.5** | **41.6** |
| Minecraft | 83.5 | 66.1 | 49.1 |
| rest | 29.6 | 29.7 | 28.6 |

In the paper: AMR-to-UMR baseline 35.6 at best, SPRING 79.0, T5 with UD 80.6, BiBL 88.8. The baseline by part: Minecraft 30.6, rest 64.8
(its Tables 3 and 4); the fine-tuned models have no such breakdown.

## The shared-task systems (English, 195 sentences of the clean data)
| | Smatch | official metric (alignment and document level included) |
|---|---|---|
| Orange (Heinecke and Asadullah, 2026) | 46.25 | 22.19 |
| Sema (de Vergnette and Amblard, 2026) | 41.69 | 19.19 |

Source: Tables 2 and 5 of the overview (Stepanek et al., 2026). Both systems cover seven languages; average of the official metric 19.35 and 19.43.
Different test data from SETUP, so no ranking between them.

## What this supports
- Most of the release's test can be answered by repetition, so a high score there says little about varied English.
- The models are fine-tuned AMR parsers, tested on graphs that come from AMR.
- Our scores and theirs are not comparable: copying gives 74 on their data and 33 on ours.

## What it does NOT support
- That SETUP only learned Minecraft. The paper gives no score without Minecraft for the fine-tuned models; about 88.8 needs more than
  copying. It notes itself that most of the test is Minecraft and shows an error outside it. To settle it, run their public checkpoint on the non-Minecraft part.
- That the results are invented: they fit this data.
- The splits are ours. The paper uses all the English data (22,938 / 6,680 / 2,941, which add up to 32,559, more than its 29,912 sentences); it does not
  say how sentences were assigned nor whether repeated ones were removed. It also tried a split with only 1,000 "[Builder" sentences and kept the full one.

Possession: the guidelines use the abstract `have-91`; the release has 188 `have-03` and 7 `have-91` (manual graphs: 13 and 7). One guideline
example also has `have-03`. We follow the guideline text (rule C23).
