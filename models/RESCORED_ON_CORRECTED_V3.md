# Stored predictions scored again on the corrected v3 (2026-12-30)

The gold graphs of dataset v3 were corrected after a full review (1,655 gold graphs changed; ids, texts and splits did not). The corrections were made by models and were not reviewed by a person. Scores measured on the older labels cannot be compared with scores on the corrected ones, so this page keeps the old value beside the new one.

**What is covered.** Only the 311 sentences of `test_frozen` (180) and `test_extra` (131), which all lie inside the 870-sentence gold test of the current split. It is NOT the whole gold test: the 559 other test sentences have no stored predictions. One seed, so differences of one or two points are noise on 311 sentences.

**Three versions of the gold**, all scored with the same code (`sentence_parser.evaluate.score`, the `constrained` graph; a missing or unreadable graph counts as empty):

- *stored*: the graphs stored with the predictions, i.e. the labels of the day each run was scored (the values that `models/README.md` and `METRICS.md` quote; this column reproduces them within 0.001);
- *2026-12-22*: the training sets built on 2026-12-22 from v3 before the review (commit `f2bd266`);
- *corrected*: v3 after the review (commit `38f0557`, rebuilt into `trainsets/` in this change).

## Sentence parser, 311 sentences

| system | stored | 2026-12-22 | corrected | corrected minus 2026-12-22 | corrected minus stored | invalid graphs (corrected) |
|---|---|---|---|---|---|---|
| 2026-12-11_v2 | 0.8016 | 0.8018 | 0.8008 | -0.0010 | -0.0008 | 3 |
| 2026-12-14_our_v2_2712 | 0.7973 | 0.7976 | 0.7976 | +0.0000 | +0.0003 | 0 |
| 2026-12-14_our_v3_2712 | 0.7794 | 0.7797 | 0.7786 | -0.0011 | -0.0008 | 2 |
| 2026-12-05 | 0.7678 | 0.7671 | 0.7632 | -0.0039 | -0.0046 | 2 |
| 2026-11-28 | 0.7242 | 0.7233 | 0.7229 | -0.0004 | -0.0013 | 5 |
| 2026-12-13_release_big | 0.5631 | 0.5634 | 0.5665 | +0.0031 | +0.0034 | 1 |
| 2026-12-14_release_clean | 0.5398 | 0.5400 | 0.5423 | +0.0023 | +0.0025 | 5 |
| 2026-12-14_release_clean, second file (T-ours-v3) | 0.5496 | 0.5497 | 0.5519 | +0.0022 | +0.0023 | 3 |

**The order of the systems does not change** (best to worst, the same on all three versions of the gold): 2026-12-11_v2, 2026-12-14_our_v2_2712, 2026-12-14_our_v3_2712, 2026-12-05, 2026-11-28, 2026-12-13_release_big, 2026-12-14_release_clean. Every change is below 0.005 (the largest: 2026-12-05, -0.005 against the stored value), well inside the noise. The two release systems were trained on the UMR release, not on our data, and score near 0.55 on our sentences.

By subset, on the corrected gold (`test_frozen` 180 / `test_extra` 131): 2026-11-28 0.7198 / 0.7272; 2026-12-05 0.7370 / 0.7984; 2026-12-11_v2 0.8038 / 0.7986; 2026-12-13_release_big 0.5630 / 0.5716; 2026-12-14_our_v2_2712 0.7903 / 0.8084; 2026-12-14_our_v3_2712 0.7707 / 0.7897; 2026-12-14_release_clean 0.5405 / 0.5445.

## Sets with 164 sentences (older 170-sentence test)

These two files hold predictions for the first 170-sentence test; 164 of those sentences are in the current gold test (6 sentences, of d0036, d0209 and d0215, are no longer in v3 and are not scored), so **n = 164**, all in `test_frozen`. The predictions were written in the conventions of that time, so against the current v3 graphs the score drops a lot between the stored value and the 2026-12-22 one for a reason that has nothing to do with the review. Compare only the last two columns.

| set | n | stored | 2026-12-22 | corrected | corrected minus 2026-12-22 |
|---|---|---|---|---|---|
| 2026-12-05 (170-sentence file) | 164 | 0.7317 | 0.6249 | 0.6276 | +0.0027 |
| 2026-11-28 1.7B_modal (170-sentence file) | 164 | 0.7182 | 0.6105 | 0.6127 | +0.0022 |

## Document-level model of 2026-12-11 (v2)

The same 311 test samples (one per sentence) and the 175 dev samples, scored with the trainer's own link F1 (`doclevel.data.link_scores`, exact link lines) against the completions of `trainsets/doclevel`. Gold versions as above.

| set | samples | stored | 2026-12-22 | corrected | gold links (corrected) |
|---|---|---|---|---|---|
| test | 311 | 0.833 | 0.831 | 0.822 | 2745 |
| dev | 175 | 0.823 | 0.819 | 0.804 | 1491 |

Read this with care. The stored predictions were produced from the sentence graphs of the time (the model read them in its prompt) and name nodes by the variables of those graphs. Where a correction renamed or changed nodes, a link that was right can now count as wrong, so part of the drop (test 0.831 to 0.822) is a mismatch between old prompts and new labels, not a real loss of the model. A fair score needs the model to be run again on the corrected graphs, which needs a GPU and is not done here. Of the 311 test samples, 278 have exactly the same links as before the review.

The document-level model of 2026-12-08 (`models/doclevel/predictions.jsonl`, 216 rows) cannot be scored again: it was trained on the older 100-document data in another link layout, its stored labels agree with the current completions in only 4 of 122 test rows, and most of its test documents are now in train. The 0.659 in `models/README.md` stays as the number of that older setup.

## Not scored

- The 868 predictions of the 919-document run (`2026-12-16_our_v3_919_8ep`). They were held out in that run, but under the current split 556 of those sentences are in train and 132 in dev, so they are not a test score for the current split.
- The runs on the release test (`predictions_on_T-release.jsonl`, 61 sentences): they are not v3 data and the review does not touch them.

`models/rescored_on_corrected_v3.json` has every number above, with the `test_frozen` / `test_extra` split of each.
