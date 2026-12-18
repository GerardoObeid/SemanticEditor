# Does TGF-C / TGF-R per document find the noisy documents of the expansion? (01ae, 2026-12-17)

Read only, no LLM calls, no training. Rules 4.1, graphs BEFORE the review, one document = one row.
Target = share of the document's labelled sentences with `major > 0` (one Sonnet reviewer, long sentences only: noisy labels).
279 documents with >= 4 labels (noisy share 0.463), 159 with >= 8 (0.477). Scores from ALL sentences of the document (main) and from the labelled ones only (LAB).
Spearman with a document bootstrap (1,000 draws, seed 0). "Within source" and "source + length" remove the source dummies (and the rank of mean length) from both ranks before correlating.
Lift = noisy share of the worst 10 % / 20 % of documents (lowest score; for length, longest) divided by the average of all documents.
Scripts: `review_doc_counts.py`, `review_doc_level.py`. Numbers: `review_doc_level.json`.

## Scores on all sentences, >= 4 labels (279 docs)
| score | Spearman [95 %] | within source | source + length | lift 10 % | lift 20 % |
|---|---|---|---|---|---|
| TGF-C | -0.107 [-0.224, +0.010] | -0.129 [-0.243, -0.015] | -0.129 | 0.99 | 0.99 |
| NAME F | -0.016 | +0.005 | +0.005 | 0.91 | 0.94 |
| NUM F | -0.092 | -0.055 | -0.055 | 0.99 | 1.05 |
| NEG F | -0.190 [-0.296, -0.074] | -0.160 [-0.270, -0.040] | -0.162 | 1.12 | 1.09 |
| EVT F | -0.145 [-0.260, -0.027] | -0.172 [-0.283, -0.070] | -0.174 | 1.04 | 1.08 |
| TGF-R link F1 | -0.146 [-0.251, -0.028] | -0.076 [-0.189, +0.049] | -0.081 | 1.06 | 1.06 |
| TGF-R role plausibility | -0.144 [-0.260, -0.021] | -0.097 [-0.216, +0.024] | -0.097 | 1.01 | 1.06 |
| TGF-R cue recall (274 docs with cues) | -0.073 | -0.085 | -0.086 | 0.94 | 0.99 |
| mean length (baseline) | -0.042 | -0.005 | -0.006 | 0.98 | 0.98 |
| source, leave-one-out mean (baseline) | -0.146 | | | 1.10 | 1.17 |

## Scores on all sentences, >= 8 labels (159 docs)
TGF-C +0.039 [-0.117, +0.199], lift 0.90 / 0.93; NAME +0.041; NUM +0.007; NEG -0.138 [-0.291, +0.025], 1.03 / 0.99; EVT -0.084, 1.01 / 1.01; link F1 -0.222 [-0.380, -0.079] (within source -0.071 [-0.218, +0.089]), 1.06 / 1.04; role -0.168 (within source -0.116), 1.02 / 1.00; cue recall -0.125, 1.01 / 1.05; length -0.053, 1.02 / 0.94; source 1.24 / 1.14.

## Scores on the labelled sentences only (LAB)
Same picture: TGF-C -0.046 (>= 4) and +0.058 (>= 8), lift 0.87-0.97 and 0.81-0.92 (below 1 means the worst-scored documents are LESS noisy than average); NEG -0.154 / -0.120; link F1 -0.146 / -0.226 (within source -0.054 / -0.076); length alone +0.135 [0.015, 0.248] (>= 4) and +0.168 (>= 8) with lift 1.14-1.18, but 0.03-0.06 within source and 0.00 with source and length removed.

## Reading
- Nothing clearly beats the baselines. TGF-C per document is at chance (|rho| <= 0.11, lift about 1.0 or below). The best lifts of any score are 1.12 (NEG) at 10 % and 1.09 at 20 %, equal to the source baseline (1.10 / 1.17) and inside noise: the worst 10 % of 279 documents is 28 documents.
- The weakly negative correlations (NEG, EVT, link F1, role) have the right sign and some intervals exclude zero in the >= 4 set, but they shrink or vanish at >= 8 and in LAB, and about 30 intervals were computed, so a few nominal "significant" ones are expected by chance. Link F1 and role lose most of their correlation within source: they mostly follow the source (arXiv text parses worse).
- Length explains nothing within source. The raw LAB correlation (+0.14) is the source effect.
- The cross-validated combinations (ridge, 5 folds by document, seed 0) are not interpretable: a cross-validated prediction of a near-null signal correlates negatively with the target by construction once the source is removed, so the "within source" values of the `CV:` rows (-0.1 to -0.4) are an artefact; their raw Spearman is +0.05 to +0.16, lift 1.0-1.3, at most the source baseline.
- Caveats: labels from one reviewer, only 25+ word sentences; target share per document has 4-10 labelled sentences, so it is itself noisy; the TGF per document is computed on ALL sentences (most not reviewed); single seed.
Part 2 (ranking of the current data) is therefore not produced.
