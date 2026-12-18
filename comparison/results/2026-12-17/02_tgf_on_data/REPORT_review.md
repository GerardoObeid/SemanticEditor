# TGF before and after the review of the long expansion sentences, and TGF as a selector of noisy sentences

Rules 4.1 (TGF-C: names, numbers, negations, events), document bootstrap (2,000 draws, seed 0, same draw for before and after), 137 excluded sentences left out. Read only: before = `SEMPROJ_archive/2026-12-17_review_lite/before_pilot/expansion_sentences.jsonl`, after = `dataset/data/v3/expansion/model_output/sentences.jsonl`, labels = `review_labels.jsonl`. Scripts: `comparison/02_tgf_on_data/review_counts.py`, `review_effect.py`. Data: `review_effect.json`, `review_drops.jsonl`.

## 1. Did it improve?

| set | sentences | before | after | difference [95%] |
|---|---|---|---|---|
| a) all expansion | 15,873 | 0.923 | 0.925 | +0.002 [+0.001, +0.003] |
| b) the 3,104 long | 3,104 | 0.911 | 0.915 | +0.004 [+0.001, +0.008] |
| c) the 1,477 corrected | 1,477 | 0.908 | 0.916 | +0.008 [+0.001, +0.015] |
| control: long, not changed | 1,627 | 0.914 | 0.914 | +0.000 [+0.000, +0.000] |
| short, not reviewed (includes the 26 of the pilot) | 12,769 | 0.929 | 0.930 | +0.001 [+0.000, +0.001] |

Graphs that differ: 1503 (1,477 reviewed + 26 outside the labelled set = the pilot). The control gives exactly 0.000. The 26 pilot sentences go from 0.213 to 0.913 and are the whole change of the short set.

By category (F, difference with interval), corrected sentences: NAME +0.013 [+0.007, +0.020], NUM +0.025 [+0.010, +0.043], NEG -0.008 [-0.028, +0.012], EVT +0.003 [+0.000, +0.005]. Long sentences: NAME +0.007 [+0.004, +0.010], NUM +0.013 [+0.005, +0.022], NEG -0.004 [-0.014, +0.006], EVT +0.001 [+0.000, +0.003].

By source (long sentences, difference [95%]): Wikinews-multilingual +0.000 [-0.008, +0.006] (n=259); cosmopedia +0.004 [-0.005, +0.015] (n=575); arxiv-abstracts-large -0.014 [-0.056, +0.013] (n=223); arxiv.org +0.010 [-0.001, +0.023] (n=1035); open-license-corpus +0.001 [-0.006, +0.009] (n=382); TinyStories +0.000 [+0.000, +0.000] (n=16); wikipedia +0.010 [+0.003, +0.017] (n=614).

Corrected only: Wikinews-multilingual -0.001 [-0.018, +0.010] (n=154); cosmopedia +0.008 [-0.016, +0.035] (n=263); arxiv-abstracts-large -0.025 [-0.100, +0.033] (n=103); arxiv.org +0.021 [-0.002, +0.048] (n=457); open-license-corpus +0.002 [-0.016, +0.016] (n=206); TinyStories +0.000 [+0.000, +0.000] (n=2); wikipedia +0.021 [+0.007, +0.033] (n=292).

Per corrected sentence: TGF falls in 82, rises in 160, unchanged in 1235. The 82 that fall are in `review_drops.jsonl` (uid, TGF before/after, reviewer's errors, the categories that fall, counts before/after), largest fall first. Falls by category: EVT 50, NEG 15, NAME 11, NUM 5, SAY 2. Some are limits of the measure and not damage, e.g. d0753-s003 (the reviewer restored the negation of 'Little did I know'; TGF reads it as an invented negation because the text side has no negation word). They need reading one by one; I have not.

Reading: TGF moves a little (+0.002 on the whole expansion, +0.008 on the corrected sentences), mostly through numbers and names. Most corrections are in roles and structure, which TGF does not read (its anchors are names, numbers, negations and events), so it cannot confirm them.

## 2. Does TGF find the noisy sentences?

Before graphs, 3,104 labelled sentences from 514 documents; noisy = major > 0: 1,433 (46.2%). Noisy rate by length quintile: 25-30 words 0.40, 30-32 words 0.45, 32-36 words 0.46, 36-43 words 0.47, 43-176 words 0.52.

| score (higher = noisier) | AUC [95% document bootstrap] | AUC inside length quintiles |
|---|---|---|
| length (words) | 0.541 [0.521, 0.561] | 0.5 |
| TGF-C | 0.515 [0.494, 0.535] | 0.51 |
| NAME | 0.512 [0.500, 0.522] | 0.51 |
| NUM | 0.511 [0.505, 0.517] | 0.51 |
| NEG | 0.501 [0.495, 0.507] | 0.501 |
| EVT | 0.500 [0.479, 0.519] | 0.494 |

Combined (logistic regression, 5-fold cross-validation grouped by document):

| signals | AUC [95%] | inside length quintiles |
|---|---|---|
| length only | 0.539 [0.518, 0.558] | 0.498 |
| TGF-C only | 0.511 [0.491, 0.533] | 0.506 |
| length + TGF-C | 0.545 [0.524, 0.566] | 0.508 |
| all signals + length | 0.551 [0.530, 0.572] | 0.536 |
| all signals, no length | 0.549 [0.528, 0.570] | 0.539 |

Errors found by reviewing the worst 10/20/30% (total: 1,433 noisy sentences, 1,700 errors):

| share | random | longest first | worst TGF-C | combined (CV) |
|---|---|---|---|---|
| 10% | 170.0 errors, 143.3 sent. | 205 errors, 163 sent. | 185 errors, 159 sent. | 223 errors, 181 sent. |
| 20% | 340.0 errors, 286.6 sent. | 418 errors, 327 sent. | 362 errors, 309 sent. | 411 errors, 334 sent. |
| 30% | 510.0 errors, 429.9 sent. | 597 errors, 476 sent. | 516 errors, 441 sent. | 615 errors, 501 sent. |

**Answer: no selector works.** TGF-C alone is at chance (AUC 0.515, interval includes 0.5; 0.51 inside length quintiles); the categories are at 0.50-0.51. Length alone gives 0.541. The combination of all my signals with cross-validation reaches 0.55, which is 0.01 above length and not a usable selector. At 10% the combined score finds 223 errors against 170 for random and 205 for the longest sentences; at 20% it is below the longest-first rule (411 against 418). TGF cannot rank the 12,745 short sentences, so no ranking was produced.

Limits: labels come from a model, not a person, and cover only sentences of 25+ words; 46% of them are noisy, so there is little contrast; the reviewer's errors are mostly in roles and structure, which TGF does not read; the cross-validation uses one feature set chosen by me (no tuning on the labels). I did not test the dataset's own flags (`flags_v2`, `gate_v2`) as a selector.
