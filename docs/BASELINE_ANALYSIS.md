# UMR parser: what the baseline does well, what it gets wrong

Status of the first trained model (bart-large, fp32, single seed 0, beam 5, syntax-constrained decoding), written 2026-11-09.
Run: the A8 baseline (archived outside the repo, see `docs/PATH_MAP.md`; it was in `results/umr_a8_large_fp32/results/umr_a8_large/`). Project overview: [`README.md`](../../README.md). Working rules: [`CLAUDE.md`](../../CLAUDE.md).

**Read the numbers with care:** dev has 62 sentences, test 61. Differences of 1-2 points are noise. Everything below comes from that one run. Analyses marked *dev only* were not run on test.

## Accuracy

| | Smatch P | Smatch R | Smatch F1 | concept F1 | valid graphs | role violations | unknown predicates |
|---|---|---|---|---|---|---|---|
| dev (62) | 0.547 | 0.471 | **0.506** | 0.583 | 100% | 1.3% | 10.9% |
| test (61) | 0.493 | 0.444 | **0.467** | 0.576 | 98.4% | 2.4% | 10.0% |

These are not comparable with the older phase-based results (bart-base, old data): the dev/test sets changed.

## What works

- **Well-formed output.** Every dev graph and 60 of 61 test graphs parse as valid PENMAN.
- **Core structure.** Simple sentences usually get the right predicate and agents. "I want to go home" gets `want-01` with a `person` node (`:refer-person 1st`, `:refer-number singular`), `go-01` sharing that person as its mover, and `:ARG4` for the destination, which is the correct PropBank role for `go-01`.
- **Roles respect PropBank.** Only 1-2% of numbered roles fall outside the frame's role list (dev: 7 of 238 predicted ARGs).
- **Frames are mostly real.** On dev, 25 of 229 predicted frames are not in the inventory (11%), close to the gold's own 9% (29 of 315), many of them legitimate UMR frames (`have-modal-strength-91`, ...). Invented frames are not the main problem. *Dev only, regex-based.*

## What it gets wrong

1. **Missing content.** Recall is below precision on both splits. On dev it predicts 229 frames against 315 in the gold; exact-sense frame precision/recall is 0.69/0.50 (lemma only: 0.79/0.58). *Dev only.*
2. **Wrong sense.** For example `leave-11` where the gold has `leave-02`, and a `:purpose` turned into `:ARG1`.
3. **Over-generation.** Root `say-01` wrappers: 12 predicted vs 6 gold on dev, 8 vs 2 on test. Extra `person` nodes: +13% dev, +23% test, some with invented arguments.
4. **`:aspect` defaults to `state`.** Predicted `state` nodes: dev 100 vs 88 in the gold, test 101 vs 79 (+28%). Where the same concept appears in both prediction and gold, the aspect value agrees only 33 of 53 times on dev (62%) and 25 of 48 on test (52%). Rarer values (`habitual`, `inceptive`, `iterative`) are mostly missed. See the aspect example below.
5. **Negation and modality are inconsistent.** From the manual example "I don't want to go home": `:polarity -` appears on both `want-01` and `go-01` (a double negation), `go-01` also gets `:modal-strength full-negative` while `want-01` gets `full-affirmative` next to `:polarity -`, and `go-01` gets `:ARG0` (not allowed for `go-01`) with the destination as `:ARG1`. Three dev predictions and one test prediction carry two or more `:polarity` triples. This example is one sentence, not a measurement; there is no gold for it.
6. **Instability across paraphrases.** "I want to go home" and "I don't want to go home" give different role assignments for the same `go-01` (`ARG1`+`ARG4` vs `ARG0`+`ARG1`).

## Aspect: why `:aspect state` appears on `go-01`

Checked against the official guidelines (`umr4nlp/umr-guidelines`, `guidelines.md`, Parts 3-1-3-3, 3-3-1-3, 3-3-3):
- **`want-01` = `State` is correct.** The guidelines annotate modal verbs as state, and their own example "She wants to go to school" has `want-01 :aspect State`.
- **The complement is NOT state.** In the same example, `go-01` gets `:aspect Performance`, with `:ARG1 p` and `:ARG4 (s / school)`. The same holds for "He wants to travel to Albuquerque" (`travel-01 :aspect Performance`). So `state` on `go-01` is an error by the guidelines; the correct value for "go home" is `performance`. The complement is still an event and gets its own aspect even though it is unrealised.
- **Polarity:** the guidelines say `:polarity` only flags the morphosyntactic negator in the clause, and propositional negation lives in the document-level modal dependency. "Don't" attaches to `want`, so `:polarity -` belongs on `want-01` only. On `go-01` it is spurious (our model's double negation).
- Note: the guidelines write `:modstr`, `:ref-person`, `:modpred`; our dataset (from the UMR release files) uses `:modal-strength` and `:refer-person` and has no `:modpred` (0 in train/dev/test, 0 in the predictions). Not a model error, just a naming/scope difference. Not checked further.
- The gold data has `want-01` = `state` in 4 of 4 cases, matching the guidelines, but only 2 `go-01` nodes (`performance`, `activity`), too few for the model to learn from.
- Why the model guesses `state`: it is the most frequent aspect in the gold (435 of the roughly 1,000 aspect-bearing nodes), and the silver data (1,502 of the 1,789 training sentences) has almost no aspect (125 aspect values on about 15,000 nodes; gold: aspect on 94% of graphs). The model has about 287 gold sentences to learn it from, so it falls back on the majority class.
- Conclusion: `state` on `go-01` is something the model learned as a prior, and the guidelines contradict it. It is a data/fine-tuning problem; the guideline question for the complement of `want` is settled (`performance` for a bounded motion event).

## What to improve (in order)

1. **Full error analysis on dev and test** (frame sense, missing roles, non-core roles, aspect, polarity, extra `say-01`/`person`, invalid graphs). The frame check above covers dev only.
2. **Decode-time checks, no retraining:** rerank beam candidates by inventory/role validity; reject duplicate `:polarity` and `:ARG0` on frames that forbid it; suppress an extra root `say-01`.
3. **Aspect:** the guidelines are now read for the `want` case (see above); read the decision procedure for the other values (Part 3-3-1), then try a verb-class prior or a small aspect post-step; test with the aspect agreement number above (33/53 dev, 25/48 test).
4. **Compare curated vs old data** with the same script (still open).
5. **Frames experiment:** auxiliary frame head or frozen base + head, judged on frame precision/recall and extra-content counts, not Smatch alone.
6. **More gold-like data:** review the model's low-confidence output (the old `annotation/annotate_docs.py`, archived; use `python -m sentence_parser.predict`), keep it silver, never use it for evaluation.

## Not verified

- No frame analysis on test (the script failed on the one invalid test output).
- No comparison with the old data, no second seed (by decision), no human review of the two example sentences beyond the checks above.
- The two numbers printed next to the sentences in `evaluate_umr.ipynb` (1.08, 0.72) appear to be decode time in seconds, not a confidence score; I have not confirmed it.
