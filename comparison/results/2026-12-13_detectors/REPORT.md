# Detectors calibrated on v3 (2026-12-13)

Code: `dataset/code/v2/detectors.py` (spaCy `en_core_web_sm` on the given tokens, the word
alignments, PropBank aliases, Porter stems). Alerts: `v3_alerts.jsonl` (4,362 gold sentences),
`expansion_alerts.jsonl` (15,988 model-output sentences with a graph). Run time 14 s and 50 s.

| detector | v3 alerts | per 1k | expansion alerts | per 1k | ratio | real errors, v3 (read all) | real errors, expansion (sample of 12) |
|---|---|---|---|---|---|---|---|
| D9 hedge (may, might, could, probably...; "would" removed) | 3 | 0.7 | 17 | 1.1 | 1.5 | 2 / 3 | ~11 / 12 |
| D3 negation on the verb | 5 | 1.1 | 56 | 3.5 | 3.1 | 0 / 5 (rhetorical "doesn't that...", "not only", "why don't we") | ~6 / 12 |
| D9 habitual adverb vs aspect | 7 | 1.6 | 63 | 3.9 | 2.5 | ~4 / 7 (A5: habitual first) | ~6 / 12 |
| D9 progressive vs performance | 5 | 1.1 | 22 | 1.4 | 1.2 | ~2 / 5 | ~5 / 12 (copula + gerund "the goal is generating" is a false alarm) |
| D7 role swap (syntax vs ARG0/ARG1) | 3 | 0.7 | 4 | 0.3 | 0.4 | 0 / 3 | 0 / 4 (quotation inversion "replied Sarah" misparsed) |
| D6a event aligned to a function word | 26 | 6.0 | 75 | 4.7 | 0.8 | ~2 / 26 (prepositional frames are right: like = resemble-01, against = oppose-01) | not read |
| D6b event aligned to another word | 285 | 65.3 | 763 | 47.7 | 0.7 | few (wander-01 for "wondering" is one); mostly the reviewers' deliberate synonyms (wedding = marry-01) | not read |

## What this shows
- **Precise and useful:** hedge (~90% real in the model output), then negation and habitual (~50%),
  progressive (~40%). Negation and habitual fire 2.5-3x more often on the model output than on gold.
- **Not useful as they are:** D7 (spaCy misparses quotation inversion) and D6 (it fires LESS on the
  model output than on gold: the parser copies the text's word, the reviewers chose synonyms; it
  measures style, not errors).
- **Real v3 errors found:** about 8 (aspect by A5, "may or may not pledge" as full-affirmative,
  `wander-01` for "wondering", a few alignments to the wrong word).
- **Coverage is small:** these detectors give about 160 alerts on 16,000 model-output sentences, so
  ~100 real errors, while the parser's Smatch of 0.80 implies far more. Most model errors are in
  relations and structure, which no detector sees. Only the blind sample can measure them.

TGF (numbers, dates, names, negation, events) on the model output: `expansion_tgf/`.

Note (2026-12-18): the per-sentence files (`sentence_scores.jsonl`, `missing_event_verbs.json`) of the earlier rounds `expansion_tgf`, `_conventions`, `_lists` and `_polished` were moved out of the repository; `expansion_tgf_final/` keeps them, and every `summary.json` stays. Regenerate with `02_tgf_on_data/score_file.py`.
