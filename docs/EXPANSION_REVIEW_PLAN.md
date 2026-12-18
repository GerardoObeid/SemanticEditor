# Plan: review of the 719 expansion documents, driven by detectors (draft, 2026-12-13)

Goal: bring the model output (`dataset/data/v3/expansion/model_output/`, 16,010 sentences, NOT
reviewed) as close as possible to the quality of v3 at a small fraction of the cost of the v2
revision (~300M tokens if repeated), and measure whether it got there.

Idea: programs (regex, spaCy, the word alignments, TGF, the validator) find WHERE something is
probably wrong; a cheap agent only answers a small closed question there; a rule applies the answer;
the gate checks it. The same approach fixed v3 (validator findings -> 109 sentences, 0 loops left).

## 1. Detectors (no model, free)

| # | detector | how | finds |
|---|---|---|---|
| D1 | numbers | regex on the text (digits, number words, fractions, %, money) vs `:quant` `:value` `:ord` in the graph, through the aligned token | missing or wrong quantities |
| D2 | dates and times | regex (years, months, weekdays, clock times) vs `date-entity` fields | missing dates, 12/24-hour errors (the "08:40" case) |
| D3 | negation | `not / n't / never / no / without` vs `:polarity -` or a negative strength on the aligned event | lost negations |
| D4 | names | capitalised spans / NER vs the `:name` strings | missing or misspelled names (part of `flags_v2` already) |
| D5 | missing events | content verb of the text with no aligned node (light verbs and "according to" ignored) | dropped events ("stumbled upon") |
| D6 | wrong word | lemma of the node vs lemma of its aligned token | `light-04` for "lightning", senses of another word |
| D7 | roles vs syntax | subject/object of the dependency parse vs `:ARG0`/`:ARG1`, passive handled | swapped roles |
| D8 | sense | lemma with several rolesets: each argument shown with its aligned text beside the role meanings | wrong sense |
| D9 | modality and aspect cues | hedges (may, might, could, probably) vs strength; habitual words, progressives vs `:aspect` (cues already in `make_packets.py`) | wrong strength or aspect |
| D10 | speech | speech verb without a speech event (`flags_v2`) | missing `say-01` |
| D11 | structure | official validator + v2 gate + loop search | loops, missing aspect, bare values |
| D12 | document level | DL rules (done in the pilot: 121 -> 11 problems), names repeated across sentences but not chained, pronouns without antecedent | coreference and modal tree |

D1-D5 already exist in TGF-core (`comparison/02_tgf_on_data/score_file.py` writes the missing
items per sentence); D11 in the validator run. New code: D6-D9 and D12's coreference part.

## 2. From alert to fix
Each alert becomes one closed question with only what it needs (the sentence, the node, its
neighbours, the rolesets, the aligned words): "which sense of `run` is this: run-01, run_out-05...?",
"is 7 in the text missing from the graph: yes/no, where". A Haiku agent answers (with the frame tool
and the gate, as in the pilot); a rule applies; the gate checks; every change is recorded and the
sentence stays marked as model output + review.

## 3. Calibration and measurement
- Run the detectors on v3 first: v3 is gold, so its alerts measure the false-alarm rate (or find
  real v3 errors).
- Blind sample: 100 random sentences of the reviewed expansion and 100 of v3, read in full by the same
  reviewer without knowing the source. Similar error rates -> the expansion can be called
  gold-equivalent with the method documented; otherwise we know which error type remains and only
  that goes to a targeted pass.

## 4. Order and cost
| step | cost |
|---|---|
| document-level rules on all 719 documents | 0 |
| Haiku fixes of the ~2,100 sentences that fail the gate (pilot: 73/78, ~85-90% right) | ~8M |
| detectors D1-D12 on v3 (calibration) and on the expansion | 0 |
| closed questions for the alerts (estimate 5k alerts × 0.5-1k tokens) | ~3-5M |
| document-level questions | ~5-10M |
| blind sample 100 + 100 | ~1-2M |
| total | ~15-25M (vs ~300M to repeat the v2 process) |

## Not covered by any detector
Whether a non-core relation is the right one (`:manner` vs `:purpose`), an argument attached to the
wrong event, a missing modifier. Only the blind sample shows how much of this remains.
