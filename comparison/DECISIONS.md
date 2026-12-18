# Decisions of the evaluation session (log; newest facts first)
Status 2026-12-13. "Taken" = follows from a pre-registered test or from what Gerardo asked; "Open" = needs Gerardo or another session.

## Metric (TGF)
- **Taken: headline = TGF-core**, equal weights over NAME NUM NEG EVT, speech (SAY) only as a diagnostic, number rules 1.1, self-adapting weights (a category with no anchor on either side drops out), epsilon against zero division. Rules 1.0 and 1.1 reproduce byte for byte. Rules are frozen once the hash is written (Open: write the hash).
- **Taken: not adopted, kept as documented negative results:** negation rules 1.2 (fails N3: text-side over-counting; recall 0.93 -> 0.78 on v2) and the relation component REL-link (edge support and link recall mostly measure aligner and parser error; gold ceiling 0.67). The code stays in the repo but is switched off.
- **Taken: role agreement** (coarse subject/object role check, ceiling 0.99, detects role swaps) is a preliminary component of the PropBank/UMR profile, not part of the headline.
- **Taken: TGF stays inventory-free** (no PropBank inside the score). Standardization is a separate axis: inventory conformance, official validator errors per sentence, required attributes, amount of conforming data.
- **Taken: statistics** = document bootstrap (2,000 draws, seed 0); paired when the same sentences, independent when texts differ; per-category counts shown; sentence and document scores are diagnostics only (geometric mean collapses on 1-2 anchors).
- **Open: a single combined score** is not defined until a human-rated sample exists. Open: relation fidelity needs a semantic role labeller that runs offline (none installed) or a human/LLM judge.

## Claims allowed today (dataset against the UMR release)
- Content fidelity (TGF-core): v2 above release gold, difference [0.026, 0.103] (document bootstrap); v1 not separable from the release. Texts and domains differ, TGF and our guidelines share an author.
- Official validator, sentence level: release gold 1,935 errors per 1,000 sentences, ours 87 (mostly missing :aspect, :wiki values, alignments); our fix list is in `results/.../03_validator/ours_sentence_level_messages.txt`.
- Not allowed yet: "our data is better". Needs equal-amount training (parser session), a blind human comparison, and per-category intervals.

## Gemini study (experiment 05)
- **Taken:** one model for every cell (gemini-3.6-flash), batched 10 sentences per request, 60 sentences per test set (seeded, spread over all documents), cells ours-5 / official-5 / noguide-5, our model scored on the same sentences from its stored parse.
- **Open:** the free quota is 20 requests a day; the run waits for the reset. The key was pasted in chat: rotate it. Our model on T-release is not parsed yet (needs the parser session).

## Order of work now
1. Write the hash of the frozen rules; update comparison/README and STATUS (this session).
2. Tell the schema session: self-adapting weights, parser fidelity (02), validator result (03) and the validator caveats.
3. Per-category intervals for v2 vs release; word-list baseline under rules 1.1.
4. Gemini runs when the quota resets; clean-up list from the validator to the dataset session.
