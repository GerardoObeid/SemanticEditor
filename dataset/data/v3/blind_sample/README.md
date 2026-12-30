# Blind sample (2026-12-13)

200 sentences for a person to judge: 100 from the expansion (agent-polished model output, not
reviewed) and 100 from v3 (reviewed gold), shuffled, with one graph layout for both so the source
does not show. Sentences of 4-45 words, excluded ones left out, seed 20261213
(`dataset/code/v2/blind_sample.py`).

- `review.html`: open it in a browser; answers are kept in the browser (localStorage) as you go;
  "Exportar respuestas" downloads `blind_answers.json`.
- `key/key.json`: item -> source and sentence id. Do not open it before finishing.
- Score: `venv/bin/python dataset/code/v2/blind_sample.py score PATH/blind_answers.json` prints, per
  source, the share judged correct / minor error / major error and the error kinds, and writes
  `results.json`.

What it decides: if the expansion's error rates are close to v3's, the expansion is at gold level
for the sentence graphs; if not, the error kinds say what to fix next. One reader only.

## First 30 judgments (2026-12-13)
The user judged the first 30 items with help from Gemini (`answers/blind_answers_2026-12-13_first30.json`).
Gemini applies some general AMR/UMR habits our guidelines do not follow (discourse markers, R13;
`umr-unknown`, A-NOUNK; frames it said do not exist), so every claim was adjudicated against the
guidelines and PropBank by 2 Sonnet agents that did not see the key (`adjudication/`): 55 claims
valid, 42 invalid.

| | items | correct | minor | major |
|---|---|---|---|---|
| expansion, as judged | 13 | 23% | 23% | 54% |
| expansion, adjudicated | 13 | 31% | 31% | 38% |
| v3, as judged | 17 | 41% | 35% | 24% |
| v3, adjudicated | 17 | 53% | 24% | 24% |

Too few items for a firm comparison (one major error more or less moves a row by 6-8 points).
Most frequent valid errors: something missing (a clause, "trying to", "this time", a person),
attachment (a clause hung on the wrong event), modal strength / aspect. The valid fixes were applied:
7 expansion sentences (`human_review` field) and 9 v3 sentences (`v3_changes`); the "worst" item
(d0479-s030, a split fragment) was excluded with 4 similar fragments. The user stopped here; the rest
of the measurement is planned with an agent judge.

## Agent judge, fresh sample (2026-12-13, after flow C)
A new blind sample of 100 expansion + 100 v3 sentences (not the first 200; seed 20261214;
`judge/`, key in `key/judge_key.json`), judged by 8 Sonnet agents against the guidelines and PropBank
without the key. Some judges did not read the whole guideline file, so absolute rates are rough; the
comparison is fair because the same judges saw both sources mixed.

| | correct | minor | major (95% CI) |
|---|---|---|---|
| expansion | 42% | 27% | 31% [23%, 41%] |
| v3 | 79% | 15% | 6% [3%, 12%] |

Major errors in the expansion, by kind: attachment 9, something missing 9, numbered role on the wrong
participant 7, negation/number/date 4, extra node 3, sense 2. The gap to v3 is real and large.

## After flow A (2026-12-14): same 200 sentences judged again
Same items, current graphs, new order and ids (`judge2/`, key `key/judge2_key.json`), same judge
instructions, 8 new Sonnet judges.

| | major before | major after | correct before | correct after |
|---|---|---|---|---|
| expansion (100) | 31% [23, 41] | 25% [18, 34] | 42% | 52% |
| v3 (100, control) | 6% [3, 12] | 7% [3, 14] | 79% | 74% |

v3 is stable, so the judges are consistent between rounds; the expansion's major-error rate fell by
about 6 points (flow A touched 31 of the 100 sampled sentences: 11 went from major to correct). Item
flips both ways (2 correct -> major, 5 minor -> major) show the judge noise of a single reading.
Remaining major errors in the expansion: attachment 7, numbered role 6, missing 5, sense 4, extra 4,
negation/number/date 2. The gap to v3 is still about 18 points.

## Cheap selectors for a targeted review (2026-12-14, not applied)
Tested on the 100 expansion items after flow A (25 major). Major errors caught among the top-ranked items:
TGF-core lowest: 8-9 in 30, 11-12 in 50 (about chance). Longest sentences: 13 in 30, 19 in 50.
TGF misses the remaining errors because they are structural (attachment, role, sense), not missing anchors.
GLM re-parse disagreement (glm-5.3-flash, 4 v3 examples in the prompt, per-sentence Smatch against the current graph;
200 calls, about 230k tokens in and 49k out): 8 in 30, 11 in 50, about chance. Mean Smatch is 0.60 for major items and
0.62 for the rest, so GLM's own errors drown the signal; adding it to length makes length worse (12 in 30, 16 in 50).
Conclusion: sentence length is the only cheap selector found.

AMR parser as second opinion (2026-12-17, not applied): amrlib `parse_xfm_bart_large` v0.1.0 (AMR 3.0, Smatch 83.7), run
locally on the 200 `judge2` sentences; compared with the judged graphs after removing UMR-only attributes and mapping the
main concept differences. Major errors caught in the 100 expansion items (25 major; chance 7.5 in 30, 12.5 in 50):
Smatch disagreement 6.6 in 30, 16 in 50; count of all disagreements 12 in 30, 16 in 50; length alone 13 in 30, 18 in 50;
length + AMR 12-13.5 in 30, 18 in 50. AMR adds nothing to length. Sense or role disagreement fires on 28 items, 6 of them
major (chance level); it catches 1 of the 4 items with a major sense error and 2 of the 6 with a major role error. Most
disagreements are conventions (have-91, have-rel-role-92, affixal negation) or errors of the AMR parser. It did point at a
few errors the judge missed (e.g. `recognize-01` "applaud" for "recognize the signs", v3 d0349-s004).

Review-lite pilot (2026-12-17): the 100 expansion items (the judged graphs) went through one Sonnet repairer per 33 sentences (frames
inside the packet, review sheet only) and an independent Sonnet judge of its changes. It changed 29 graphs: 21 of the 25 with a
known major error, 5 with a minor one, 3 judged correct. Cost about 3,200 new tokens per sentence (with 44 more sentences in the
same run), against about 6,000 for flow A. The judge accepted or fixed every change. Repairer, judge and the judges that found the known errors are the same
model, so errors they all miss are not counted. These 100 items are now corrected in the data: measure again only on a fresh sample.

## Third sample, after the long-sentence review (2026-12-17)
150 new sentences, none used before (100 expansion, 50 v3; 4-45 words; seed 20261217), same judge instructions, 6 new Sonnet judges with
25 mixed items each, about 590k tokens. Packets, verdicts and key are outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-17_blind_sample3/`.

| | correct | minor | major (95% CI) |
|---|---|---|---|
| expansion (100) | 57% | 27% | 16% [10, 24] |
| - up to 14 words | | | 5 of 41 |
| - 15 to 24 words | | | 10 of 39 |
| - 25 words or more (reviewed one by one) | | | 1 of 20 (12 of 24 before) |
| v3 (50) | 62% | 26% | 12% [6, 24] |

25% -> 16% is not conclusive alone (different samples, overlapping intervals); the drop in the long sentences is. v3: 6 of 50 now, 7 of 100
before, compatible; 9% together. Major errors in the expansion by kind: sense 8, attachment 5, extra 3, missing 2, numbered role 1.
Reviewer and judges are the same model. 
Afterwards the graphs with a major error in this sample were reviewed and corrected where the reviewer agreed (`../reviewed/README.md`), so it
cannot be used again to measure: take a fresh one.

## Fourth sample (2026-12-17, after the particle, AMR and duplicate passes)
150 sentences in none of the earlier samples, same instructions, six new Sonnet judges (about 620k tokens).

| | correct | minor | major |
|---|---|---|---|
| expansion (100) | 54% | 28% | 18% [12, 27] |
| v3 (50) | 70% | 22% | 8% [3, 19] |

Expansion by length: up to 14 words 6/32, 15-24 8/38, 25+ 4/30. No measurable change from the third sample (16%): the passes in between touched about
3% of the graphs. Third and fourth together: expansion 34/200 = 17% [12, 23], v3 10/100 = 10% [6, 17]. Items, answers and key outside the repository:
`~/Desktop/SEMPROJ_archive/2026-12-17_blind_sample4/`. The 22 sentences with a major error were corrected afterwards (21 graphs by hand, 1 excluded: damaged source), so the rates describe the data before that.

## Fifth sample, gold only (2026-12-25, before and after the full gold review)
150 gold sentences in none of the earlier samples, same instructions, six new Sonnet judges (about 740k tokens). The 49 sentences the review changed
were judged in both versions, by different judges, mixed with the rest; the other 101 were judged once and count in both rows.

| | correct | minor | major (95% CI) |
|---|---|---|---|
| before | 39% | 36% | 25% [19, 33] |
| after | 47% | 39% | 13% [9, 20] |

Of the 49 changed sentences, 21 lost their major error, 6 kept one and 3 got one according to the judge (minor before). These judges found more than those of
samples 3 and 4 (10% major in gold), so compare the two rows with each other, not with the earlier samples. The reviewers of the data were another
model (Opus) than these judges. No person took part. Files outside the repository: `~/Desktop/SEMPROJ_archive/2026-12-25_gold_review/sample5/` (key in `sample5_key/`).

## Files of samples 3 and 4
`judge3/` and `judge4/`: the instructions, the items as the judges saw them (`items_NN.jsonl`) and their answers (`out_NN.jsonl`, labels in English);
`key/judge3_key.json` and `key/judge4_key.json`: item -> source (v3 or expansion), sentence id and length. Judged by six Sonnet agents each, no person.
