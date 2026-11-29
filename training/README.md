# training/: UMR sentence parser (BiLAD plan)

Goal of this stage: show that a solid text -> UMR sentence-graph parser can be trained, and measure whether PropBank/UMR frame
knowledge (the BiLAD idea) improves it over a plain seq2seq baseline.

> **Status (2026-11-04): first real training run done (Phase 2 baseline, `bart-base`, laptop/MPS, one seed).** On unseen sentences it
> reaches **Smatch 0.441 (dev) / 0.427 (test)** with beam-5 selection (see [F12](#f12-first-real-result-phase-2-baseline)). Phase 3
> (frames) was also trained and showed **no gain and no use of the frames** (F18); the cleaning ablation, multiple seeds and the GPU runs are **not done yet**. No reference UMR
> score exists in this project, so these numbers say the pipeline learns the task, not yet that it is "good". See
> [Viability evaluation](#viability-evaluation).

## Contents
1. [Phases](#phases) · 2. [Run order](#run-order) · 3. [Findings](#findings) · 4. [Viability evaluation](#viability-evaluation) ·
5. [Evidence of iteration 1](#evidence-of-iteration-1) · 6. [Experiment grid](#experiment-grid) · 7. [Design decisions](#design-decisions) ·
8. [Bugs found and fixed](#bugs-found-and-fixed) · 9. [Known limits](#known-limits)

## Phases

| phase | dir | what | status |
|---|---|---|---|
| data | `../umr_frames/` | extended frame inventory, cleaned splits, larger gold dev set, per-record candidates + alignments | done, all gates pass |
| 1 | `phase1_frames/` | frozen BGE (`BAAI/bge-base-en-v1.5`, the model already used in `propbank/`) embeddings of every inventory frame, tied to `inventory.jsonl` by sha256 | done |
| 2 | `phase2_baseline/` | plain BART text -> graph (the anchor for every comparison) | built, tested, **not yet trained** |
| 3 | `phase3_frames/` | baseline + frame memory + retrieval loss + dense candidates + constrained selection | trained once locally: **no gain over Phase 2, frame memory unused** (F18) |
| 4 | `phase4_document/` | document-level layer | **plan only**: 8 annotated documents in total, see its README |

Two different models are involved: **BGE** only turns frames into vectors (Phase 1); **BART** is the parser that writes the graph
(Phases 2-3). BART was chosen because it is cached locally and is the usual choice for AMR-style parsing; it has **not** been compared
with other parsers (T5, decoder-only LLMs). The base model is one line in the config.

## Run order

```bash
# from the project root (SEMPROJ/)
venv/bin/python training/check_env.py                                   # pre-flight
venv/bin/python training/tests/test_pipeline.py                         # ~6 min: units + overfit baseline + overfit frames
bash training/scripts/run_local.sh smoke                                # ~3 min wiring check of both phases
bash training/scripts/run_local.sh baseline                             # Phase 2 on a laptop (bart-base)
bash training/scripts/run_local.sh frames                               # Phase 3 on a laptop
bash training/scripts/run_local.sh ablate                               # cleaning + component ablations
venv/bin/python training/compare_runs.py                                # table of all finished runs
venv/bin/python training/eval_run.py RUN_NAME --split test              # re-evaluate a checkpoint
# GPU box: pip install -r training/requirements.txt; bash training/scripts/run_gpu.sh large both
# Kaggle (free GPU, base vs large, several seeds): see training/kaggle/README.md
```

Every run writes `training/runs/<name>/`: `config.json`, `env.json`, `data_stats_*.json`, `metrics.jsonl` (per-epoch dev),
`ckpt_<stage>.pt` (best on dev Smatch), `final_metrics.json`, `{dev,test}_predictions.jsonl`.

## Findings

All numbers below were measured in this project; the commands that reproduce them are in
[Evidence of iteration 1](#evidence-of-iteration-1).

### F1. The training data is almost entirely silver
| split | gold | silver (`partial`, AMR auto-converted) |
|---|---|---|
| released train | 359 | 15,768 |
| released dev / test | 13 / 42 | 0 |
| **ours after re-carve + cleaning**: train / dev / test | 299 / 73 / 42 | 11,208 / 0 / 0 |

Gold is what the UMR guidelines actually describe, and there is very little of it. Dev was enlarged from 13 to 73 gold sentences by
moving whole small documents out of train (no document overlap between splits; no sentence-text leakage).

### F2. UMR does not simply "use PropBank": the `-91` abstract concepts are separate
* The guidelines name only **17** abstract concepts (`have-role-91`, `identity-91`, ...), and state that e.g. `have-91` is deliberately
  *not* PropBank `have-03`.
* Train gold uses **33 more** `-9x` concepts that the guidelines do not list (`say-91`, `have-manner-91`, `have-org-role-92`, ...), and
  dev/test gold use them too. So "not in the guidelines" does **not** mean "wrong"; gold attestation is the better evidence.
* Initial analysis on the released split: 71.2% of gold predicate occurrences are PropBank rolesets (69.4% directly + 1.8% after fixing
  spelling); abstract concepts are 12.8% (guideline-named) plus a further 12.8% not named in the guidelines.

### F3. A third of the apparent "missing PropBank frames" was a spelling mismatch
UMR writes multiword predicates with hyphens (`put-down-17`); PropBank writes `put_down-17`. The data contains **zero** underscore
concepts. After normalising the PropBank side, 5,785 silver and 28 gold occurrences (14.0% of silver predicate occurrences) matched.

### F4. Silver data contains many concepts the gold/guidelines do not support
`cartesian-framework-91` alone is 3,378 occurrences (3 gold, 3,375 silver, mostly from AMR conversion); spatial concepts such as
`on-top-03`, `above-01` and `between-01` appear only in silver. Cleaning dropped **3,664 silver sentences** (of 14,872) and kept all gold;
every drop is logged in `umr_frames/data/clean/clean_log.jsonl`. Whether this cleaning *helps the parser* is untested (see the ablation grid).

### F5. PropBank role frames are a safe hard constraint on core arguments
On gold, **99.5%** (train), **99.5%** (dev) and **99.7%** (test) of `:ARGn` edges on PropBank predicates are allowed by the frame.

### F6. Lemma lookup alone cannot find the right frame for every predicate
Gold PropBank concept present among a sentence's lemma candidates: **83.8%** train, **84.6%** dev, **73.8%** test. Misses are mostly
derived words (*governor* -> `govern-01`, *survivors* -> `survive-02`, *suddenly* -> `suddenness-01`); `say-01` is the largest single
miss (25 occurrences; cause not verified). This is the argument for a learned retrieval component rather than a dictionary.

### F7. The inventory generalises to held-out gold, with a gap
Built from **train gold only**: concept coverage of gold is 100% (train), **94.4% (dev)** and **94.4% (test)**. The remaining ~5.6% are
unseen concepts the parser must be able to produce, so the concept vocabulary must not be hard-constrained.

### F8. UMR alignments are too sparse to supervise retrieval directly
Alignments exist for 226 of 299 train gold sentences, 2 of 73 dev, 29 of 42 test and **none** of the silver data. Phase 3 therefore uses
real alignments where available and a weak unique-lemma-match alignment otherwise (so retrieval learns sense choice for words lemma
lookup already reaches, not derived words).

### F9. How the frames are injected matters; the literal design fails on BART
Same 16 sentences, same seed, 90 steps, final NLL (lower is better):

| variant | NLL @ step 90 |
|---|---|
| baseline (no frames) | 0.039 |
| frame vectors concatenated into cross-attention (literal README design) | **3.849** (does not learn) |
| gated, zero-initialised injection (our default) | 0.041 |
| retrieval loss only | 0.061 |
| gated injection + retrieval loss | 0.062 |
| gated injection + retrieval loss + dense candidates | 0.067 |

### F10. Zero-shot BGE retrieval is not enough
Frozen BGE gives sensible neighbours for some queries (*"The committee approved the plan"* -> `approve-01`) and poor ones for others
(*"She runs the company"* -> `woman-01`). This supports training the retrieval head instead of relying on frozen embeddings.

### F11. Representation evidence (memorisation): valid syntax is shown, frame usage is not
Overfit checks on 16 train sentences (raw numbers: `training/artifacts/overfit_evidence.json`, written by the test suite):

| model | steps | NLL first -> last | Smatch | valid PENMAN | role violations |
|---|---|---|---|---|---|
| Phase 2 baseline (no frames) | 150 | 8.04 -> 0.016 | 0.958 | 16/16 | 0 |
| Phase 3 frames (inject + L_ret + dense) | 300 | 8.04 -> 0.010 | 1.000 | 16/16 | 0 |

What this **shows**: the architecture, targets, decoding and scoring can represent and reproduce UMR graphs, with valid syntax, for the
sentences they were trained on. This is the "can it represent and solve the problem, even by memorisation" evidence.

#### A literal example of what the model generates
Sentence (a **memorised training sentence**): `200 dead , 1,500 feared missing in Philippines landslide .`

The frames model's generated output is **identical to the gold graph** (the plain baseline's is too). The model emits one line with
canonical variables; it is re-indented here only for reading:

```
(a / publication-91
    :ARG1 (b / landslide-01
        :ARG3 (c / and
            :op1 (d / die-01
                :ARG1 (e / person
                    :quant 200)
                :aspect state)
            :op2 (f / fear-01
                :ARG1 (g / miss-01
                    :ARG1 (h / person
                        :quant 1500)
                    :aspect state)
                :aspect state)
            :aspect process)
        :place (i / country
            :wiki "Philippines"
            :name (j / name
                :op1 "Philippines"))))
```

What it contains: PropBank framesets with numbered roles (`landslide-01`, `die-01`, `fear-01`, `miss-01`), an abstract UMR/AMR concept
(`publication-91`), the coordinating `and` with `:op1`/`:op2`, UMR `:aspect` attributes, quantities, a named entity (`country` + `name`),
and balanced parentheses. A second sample with a re-entrant node (`:ARG1 c`, `:quote a`):

`She described the village as totally flattened .`
```
(a / describe-01
    :ARG0 (b / person
        :refer-person 3rd
        :refer-number singular)
    :ARG1 (c / village)
    :ARG2 (d / flatten-01
        :ARG0 (e / event)
        :ARG1 c
        :extent (f / total)
        :aspect state
        :quote a)
    :aspect performance)
```
All 16 sentences with the gold graph, the baseline output and the frames output are in `training/artifacts/overfit_evidence.json`
(`examples`). Frames model: 16/16 identical to gold; baseline: 15/16 (it misses the longest-but-one sentence, index 13).
Remember: this is memorisation, so it proves the representation and decoding work, not that the model can parse new sentences.

What this **does not show**:
* **Generalisation.** These are training sentences.
* **That frames produce the valid syntax.** The plain baseline is equally valid (16/16, 0 role violations). Syntax validity is learned from
  the graph format; frames are expected to help predicate choice, sense choice and argument roles, not bracket structure.
* **That the model uses the frames.** Frame-usage test on the same frames model (real memory vs memory shuffled across sentences vs no
  memory at all): Smatch 1.000 in all three cases, and the injection gate stayed at tanh(gate) = -0.00003 (it starts at 0 and never
  opened). The model recited the memorised graphs without consulting the frames, so on this test the frames contribute nothing.
  That is expected for memorisation and says nothing yet about real training, but it is also a **risk**: if frames do not reduce the loss
  on real data, the gate can stay shut and Phase 3 would reduce to Phase 2. The same test (`eval_run.py --frame-usage`) must be run on a
  Phase 3 model evaluated on **unseen** sentences, and the gate value must be reported with it.

### F12. First real result: Phase 2 baseline
Run `p2_baseline_local` (`bart-base`, MPS, seed 42, effective batch 8): stage A = 3 epochs on cleaned silver + gold (weighted), stage B =
8 epochs gold only. Checkpoints chosen on dev Smatch; **test was never used for selection**. Beam 5.

| split | decoding | Smatch | P / R | valid graphs | concept F1 | role violations |
|---|---|---|---|---|---|---|
| dev (73) | `constrained` | **0.441** | 0.492 / 0.400 | 98.6% | 0.515 | 2.7% |
| test (42) | `constrained` | **0.427** | 0.514 / 0.364 | 95.2% | 0.546 | 3.0% |
| dev | `raw` (top beam as generated) | 0.181 | 0.562 / 0.108 | 38.4% | 0.196 | 4.0% |
| test | `raw` | 0.143 | 0.584 / 0.082 | 40.5% | 0.173 | 10.3% |

"Valid" is **strict**: one complete graph that consumes the whole output. (An earlier version used `penman.decode` alone, which silently ignores
trailing text after a prematurely closed root; it reported dev `constrained` 0.438 / 100% and dev `raw` 41.1% valid. Smatch had already scored those
graphs as zero, so scores barely moved, but the validity figures were too generous. Fixed in `bilad/graph.py: try_parse`, with unit tests.)
`constrained` = first of the 5 beams that is well-formed after appending missing closing parentheses; if none is, the graph counts as a miss.

Greedy dev Smatch per epoch (after adding missing closers): A: 0.120, 0.326, 0.324; B: 0.306, 0.339, 0.368, 0.353, 0.361, **0.403**, 0.372, 0.379.

What this supports:
* **The parser generalises to a useful degree** with ~300 gold sentences plus cleaned silver: test 0.427 is close to dev 0.441 even though only dev
  was used to pick the checkpoint. (One run, one seed; no reference UMR score, so "useful" means "learns the task", not "state of the art".)
* **Gold fine-tuning helps.** Stage A plateaued around 0.33 (it learns silver-style graphs: small, almost no `:aspect`; see the silver/gold table
  below). Stage B lifted the best dev score to 0.403. Silver graphs average 15.2 triples and 1% carry `:aspect`; dev gold averages 40.2 triples and
  97% carry `:aspect`.
* **Role frames are being learned**: violations fell from 12.2% (epoch 1) to under 6%.

What it does not support, and caveats:
* **Dev epoch scores are noisy** (0.353 to 0.403 between neighbouring epochs, 73 sentences), so the "best epoch" is partly luck; the dev number is slightly
  optimistic. Test has only 42 sentences.
* **The model does not emit well-formed graphs on its own.** Only ~38-41% of top beams are strictly valid. The per-epoch dev lines (valid 0.95 to
  1.00) already included the repair step and overstated strict validity. Breakdown of the 73 dev top outputs under the strict check
  (`p2_baseline_local`, stage-B checkpoint): beam-5 top: 28 valid, **43 missing closing parentheses at the end**, 2 root closed too early / extra `)`;
  greedy: 22 valid, 45 missing closers, 6 root closed too early. 44 of 73 sentences have at least one strictly valid beam among the 5.
* **The end-of-string repair is purely syntactic.** Appending the missing `)` makes the string well-formed but cannot know whether the omitted `)` belonged
  mid-graph, so a branch may end up nested under the wrong parent, and Smatch reflects that. We also saw content simply left out: for *"The earthquake
  destroyed many houses in the village, and rescue teams arrived on Monday."* the model produced an `and` with only the first clause. The cause of the
  under-closing is **not established** (premature end-of-sequence vs. mis-counting depth in long graphs are both candidates, untested).
* **Possible fix, not implemented, outcome unknown:** forbid end-of-sequence while parentheses are open during decoding. It guarantees well-formedness
  but could force the model to invent a closer in the wrong place, so it must be measured against the repair approach, not assumed better.
* The headline `constrained` numbers therefore depend on the repair/selection step; both modes should always be quoted together.
* The same graphs were not compared against any other parser; Phase 3 and the cleaning ablation are still to run.

### F13. Logit-level parenthesis constraint vs. post-hoc repair
Same checkpoint (`p2_baseline_local`, stage-B best), beam 5, scored with `eval_run.py`. The constraint (`bilad/decode.py: ParenConstraint`) forbids ending
while parentheses are open, forbids a stray `)`, and allows only end-of-sequence once the root has closed.

| | dev Smatch | dev raw valid | test Smatch | test raw valid |
|---|---|---|---|---|
| repair + beam selection (default) | **0.441** | 38.4% | **0.427** | 40.5% |
| logit constraint | 0.413 (raw 0.414) | **97.3%** | 0.403 | **95.2%** |

* The constraint makes the **raw** output usable (0.181 -> 0.414 on dev) but scores **about 2.5 Smatch points lower** than repair + selection on both splits.
  Not diagnosed; a hypothesis is that the omitted `)` is usually a harmless end-of-graph omission, so appending it is right, while forcing the model to
  continue lets it add content that is not in gold. 3-5% of outputs stay invalid even with the constraint (cause not traced).
* Decision: keep repair + beam selection as the default decoder; the constraint stays available (`paren_constraint: true`, `eval_run.py --paren-constraint`).
  An optional heavier loss on `)` / end-of-sequence (`struct_weight`) exists but has **not been tried**.

### F14. The model's own syntax failures depend on graph size (and training has few large graphs)
`p2_baseline_local`, dev + test pooled (115 sentences), top beam strictly valid with no repair, by gold graph size:

| gold triples | sentences | raw valid |
|---|---|---|
| <= 20 | 32 | 88% |
| 21-35 | 30 | 43% |
| 36-55 | 30 | 13% |
| > 55 | 23 | 9% |

Only 5.1% of training graphs have more than 35 triples (1.2% more than 55), against 46% of dev/test graphs. Correlational evidence (long graphs also
have more places to go wrong), but it supports the hypothesis that the model has not learned to track nesting depth in graphs larger than it usually sees.
Candidate fixes to test, in order of cost: heavier loss on `)`/EOS (`struct_weight`, exists, untried); up-weighting or over-sampling large graphs;
a representation that makes nesting explicit; `bart-large`. Success criterion for "the model produces correct syntax": **strict raw validity** (no repair, no
constraint) at or above ~95% on dev and test, without losing Smatch.

### F15. Heavier loss on `)` / end-of-sequence did not fix syntax
`p2_structw4_B_local`: stage B repeated from the baseline's stage-A checkpoint (same 298 gold sentences, lr, 8 epochs, seed), the only change being
`struct_weight=4` (tokens containing `)` and EOS count 4x in the loss). Strict validity rule, beam 5:

| | dev raw valid | dev Smatch (constrained) | test raw valid | test Smatch (constrained) |
|---|---|---|---|---|
| baseline | 38.4% | 0.441 | 40.5% | 0.427 |
| `struct_weight=4` | 31.5% | 0.388 | 40.5% | 0.421 |

No improvement in raw validity (down on dev, equal on test) and lower dev Smatch. One run, one seed, 73 dev sentences: not proof of harm, but no sign of benefit.
Interpretation (untested): re-weighting closing tokens does not give the model more practice on large graphs. Large graphs are available to emphasise:
gold has 88 train graphs over 35 triples (29%) and 40 over 55 (13%); silver has 504 (4.5%) and 95 (0.8%). Next test: `long_boost` (config
`local_longboost3_B.json`, stage B only, graphs over 35 triples weighted 3x), not yet run.
Note: `compare_runs.py` reads each run's own `final_metrics.json`; the baseline's file predates the strict-validity fix, so its validity columns are
lenient. The strict baseline numbers (dev 0.441 / 38.4%, test 0.427 / 40.5%) come from `eval_run.py`.

### F16. Three stage-B variants from the same stage-A checkpoint: the run-to-run noise is as large as the effects
All start from `p2_baseline_local/ckpt_A_mixed.pt`, same 298 gold sentences, lr, epochs and seed; only the loss weighting differs. Strict validity, beam 5:

| stage-B variant | dev raw valid | test raw valid | pooled raw valid (115) | dev Smatch (constrained) | test Smatch (constrained) |
|---|---|---|---|---|---|
| baseline | 38.4% | 40.5% | 39.1% | 0.441 | 0.427 |
| `struct_weight=4` | 31.5% | 40.5% | 34.8% | 0.388 | 0.421 |
| `long_boost=3` (graphs over 35 triples) | 46.6% | 47.6% | 47.0% | 0.398 | 0.389 |

* `long_boost=3` raised raw validity by about 8 points on both splits (about 9 more well-formed sentences of 115) but lowered constrained Smatch by about 4 points.
  Still nowhere near the ~95% target. `struct_weight=4` did not help.
* **Single runs cannot separate these effects from noise.** Dev Smatch across the three runs spans 0.388 to 0.441 although they differ only in loss weights, so the baseline
  number may be at the lucky end (its best epoch was already flagged as partly luck). A validity gain of 8 points is about the size of the spread between runs.
* To measure the noise: repeat the baseline's stage B with other seeds (`local_B_repeat.json`, `--set seed=N name=p2_B_repeat_seedN`), prepared, not run.
  Until then, treat Smatch differences below ~0.05 and validity differences below ~10 points between single runs as unresolved.
* Syntax is probably not fixable by loss tweaks on 298 gold sentences locally; the remaining candidates (bigger model, more large-graph data, an explicit-depth
  output format) need GPU time or new data.

### F17. Reference floors: how much of the score is the model?
Trivial predictors scored with the same Smatch code (no model, no training):

| predictor | dev Smatch | test Smatch |
|---|---|---|
| random gold graph from train | 0.180 | 0.177 |
| nearest training sentence (bag-of-words), copy its graph, gold+silver pool | 0.201 | 0.220 |
| nearest training sentence, copy its graph, gold-only pool | 0.244 | 0.242 |
| **BART-base baseline, `constrained`** | **0.441** | **0.427** |
| BART-base baseline, `raw` (top beam, mostly malformed) | 0.181 | 0.143 |

The model is roughly **twice the floor** with repair/selection; its `raw` output is no better than copying a similar sentence's graph. Unrelated graphs already
share ~0.18 Smatch because of common structure (`person`, `name`, `:aspect`), so the useful comparison is the nearest-sentence copy (0.20-0.24).

### F18. Phase 3 (frames) vs Phase 2: no gain, and the model does not use the frames
Run `p3_frames_local` (`bart-base`, gated injection + retrieval loss `ret_weight=0.3` + dense candidates `k=16`; same data, schedule and seed as the baseline).
Strict validity, beam 5:

| | dev Smatch (constrained) | test Smatch (constrained) | dev / test raw valid | PropBank concept F1 dev / test | unknown-predicate rate dev / test |
|---|---|---|---|---|---|
| Phase 2 baseline | **0.441** | **0.427** | 38.4% / 40.5% | 0.489 / 0.510 | 9.1% / 8.1% |
| Phase 3 frames | 0.423 | 0.402 | 31.5% / 42.9% | 0.476 / 0.478 | 8.2% / 8.9% |

Per-epoch greedy dev: stage A epoch 3 tied (0.3238 vs 0.3244); best stage-B epoch 0.4093 vs 0.4028. Training loss identical. Differences of ~0.02 are inside the ~0.05 run-to-run spread (F16): **no gain, not proof of harm**.

**Frame-usage test on the trained Phase 3 model (dev, greedy, same sentences, only the frame memory changed):**

| frame memory at evaluation | Smatch | PropBank concept F1 |
|---|---|---|
| real (lemma candidates + abstract list + dense) | 0.4102 | 0.5105 |
| shuffled across sentences | 0.4082 | 0.5154 |
| none | 0.4048 | 0.5098 |

Differences are at most 0.005 Smatch, and the injection gate stayed at tanh(gate) = **-0.0011** (it starts at 0 and never opened). **The model ignores the frame memory**;
the injection path is inert, so Phase 3 reduces to Phase 2 plus an auxiliary retrieval loss on the encoder. This is the risk anticipated in F11, now observed on real data.

What is and is not known about why:
* **Not diagnosed.** Candidate explanations (untested): the vectors add nothing BART cannot already get from fine-tuning on 11k sentences; vector memory read by the *encoder* is a weak
  route for choosing a concept *string* in the decoder; the retrieval supervision is mostly weak lemma matches (F8) so the head learns what lemma lookup already gives.
* **Where frames could still matter:** PropBank concept F1 is only ~0.48-0.51 for both models (sense choice), so there is room. ~8-9% of predicted predicates are outside the inventory
  (some legitimate: ~5.6% of gold concepts are outside it too, F7).
* **Untested alternative designs** that use the frames more directly: (a) put the candidate frames in the model's *input as text* (name + role descriptions) instead of as projected
  vectors, so BART can read them natively; (b) constrain decoding of the concept token to inventory entries / the sentence's candidate set. Neither is built.
* Conclusion at this scale (~300 gold sentences, `bart-base`, one seed): the gated vector-injection design does not help. It does not rule out the BiLAD idea in other forms.

### F19. Silver/gold input tag (`p2_tier_tag_local`): faster start, same destination
Each training sentence gets `[SILVER]` / `[GOLD]` at the start; dev and test get `[GOLD]`. Same schedule and seed as the baseline. Strict validity, beam 5:

| | dev Smatch (constrained) | test Smatch (constrained) | dev raw Smatch | dev / test raw valid |
|---|---|---|---|---|
| baseline | **0.441** | **0.427** | 0.181 | 38.4% / 40.5% |
| with tag | 0.435 | 0.410 | **0.238** | **45.2% / 45.2%** |

Per-epoch greedy dev: end of stage A **0.398 vs 0.324** (tag vs baseline, +0.07); stage-B epochs 0.395-0.421 (baseline 0.306-0.403), best 0.421 vs 0.403.
* The tag gives a **much better stage-A model** (the score the baseline only reached after the gold stage) and **steadier gold epochs**, and the raw output is somewhat cleaner
  (raw Smatch +0.06 on dev, raw validity +5 to +7 points; precision 0.537 vs 0.492).
* The **final repaired scores are not better** (-0.006 dev, -0.017 test, inside the ~0.05 noise): stage B on gold closes the gap. Reading: the gold-only stage already teaches gold style,
  so the tag mainly speeds it up. Possible practical use (untested): a single stage with the tag instead of two stages.
* One run, one seed.

### F20. First GPU runs (Kaggle T4, fp16): `bart-large` clearly ahead; read from screenshots, result files not saved
Setup: transformers 5.20.2 / torch 2.11, fp16 autocast, effective batch 20 (micro-batch 10 x accumulation 2), stage A 3 epochs + stage B 8, beam 5, strict validity.
**Provenance: these numbers were read from notebook screenshots; the session was killed before the result files were saved, and `large` seed 0's final numbers were not captured.**

| run | dev Smatch (repaired) | test Smatch (repaired) | raw valid dev / test | other |
|---|---|---|---|---|
| `large` seed 1 | **0.473** | **0.471** | **68.5% / 57.1%** | concept F1 0.543 / 0.604; raw Smatch 0.342 / 0.249; 34 min per run |
| `large` seed 0 | not recorded | not recorded | not recorded | best per-epoch greedy dev 0.431 (seed 1: 0.450) |
| `base` seed 0, batch 20 | 0.403 | not recorded | 32.9% / - | 19 min per run; 7.2 GB |
| `base` seed 1, batch 20 | 0.370 | 0.374 | 28.8% / 45.2% | |
| `base`, batch 8, local (F12) | 0.441 | 0.427 | 38.4% / 40.5% | |

* At the **same batch (20)**, `large` is ahead of `base` by about +0.07 to +0.10 Smatch, with much more well-formed raw output (the syntax weakness of F14 improves a lot).
* Against the **best `base` (batch 8)**, `large` leads by only about +0.03 dev / +0.04 test, inside the usual noise. A larger batch (fewer updates, 1,725 vs 4,314) seems to hurt `base`, so `large` at batch 20 is probably also undertrained.
* fp16 is usable for `large` on real data. An 8-sentence overfit check first failed (150 steps: all outputs empty) and passed at 400 steps in both fp16 and fp32, so the failure was undertraining, not precision;
  the check also showed that transformers 5 loads `facebook/bart-large` in fp16, which is why the model wrapper now forces fp32 master weights.
* One or two seeds per row: **not conclusive**. The plan for refining `large` with >= 3 seeds is `training/kaggle/PLAN.md`.

## Viability evaluation

**Question: is it possible to build a solid UMR sentence parser with this approach?** The honest answer after iteration 1 is
**"not yet shown"**. What the evidence supports, and what it does not:

### Supported by evidence
| claim | evidence |
|---|---|
| The architecture can represent the task: it can learn graphs and decode them back with valid syntax (memorisation only, not generalisation, and not caused by frames) | overfit tests (F11, `training/artifacts/overfit_evidence.json`): baseline Smatch 0.958 / 16 of 16 valid; frames model Smatch 1.000 / 16 of 16 valid |
| The evaluation is trustworthy | identity Smatch = 1.0 on 100 gold graphs after the fixes (before seeding, 798 of 799 graphs matched themselves exactly and one large graph scored 0.9999); identical scores across repeated runs on 100 pairs; invalid output scores zero, never excluded |
| The data is prepared defensibly | all `umr_frames/gates.py` gates pass; no document or text leakage; inventory built from train gold only |
| Frame information can be added without breaking learning | F9 (gated injection matches baseline) |
| Core-argument role constraints are safe to use | F5 (99.5%+ of gold edges allowed) |
| A baseline trained on this data learns the task on unseen sentences | F12: dev 0.441 / test 0.427 Smatch (constrained), gold fine-tuning gain, role violations falling |
| The model's syntax errors are of a few simple kinds | F12 breakdown: mostly missing closing parentheses at the end (43/73 dev top beams), a few closed-too-early roots; cause not established |
| A learned retrieval component is justified | F6, F10 |

### Not established (the real viability questions)
| open question | what would answer it |
|---|---|
| Does the parser generalise to unseen sentences? | **Partly shown** (F12): dev 0.441 / test 0.427 Smatch, constrained, one seed. Still needed: more seeds, a reference point, error analysis |
| Is ~300 gold + cleaned silver enough? | Unknown. Gold fine-tuning clearly helped (0.33 to 0.40 greedy dev), but there is no learning curve vs. amount of gold yet |
| Does cleaning the silver data help? | `p2_baseline_local` vs `p2_baseline_local_uncleaned` |
| Do frames (Phase 3) beat the baseline? | **Not at this scale with gated vector injection** (F18): dev 0.423 vs 0.441, test 0.402 vs 0.427, within noise, no gain |
| Does the Phase 3 model actually use the frames (and does the gate open)? | **No** (F18): shuffled / no memory change Smatch by <= 0.005, gate = -0.0011 |
| Do frames improve predicate/sense/role choice (not syntax)? | Phase 3 vs Phase 2: PropBank concept F1, role-violation rate (`raw`), Smatch on dev and test |
| Is BART a good choice? | not compared with any other parser model |
| Does it scale on GPU with bart-large? | not run |

### Main risks, in order of how much evidence we have
1. **Little gold data (299 train sentences).** Silver is auto-converted and lacks aspect/modality, so the parser may learn AMR-like
   output rather than UMR. Mitigations built in: gold up-weighting, gold-only fine-tuning stage, cleaning. Unproven.
2. **Small evaluation sets (73 dev / 42 test).** Scores will be noisy; model selection and ablations can mislead. No fix beyond more
   gold data or document-level cross-validation (not built).
3. **Frame gains may be modest.** Retrieval supervision is partly weak (F8), and the baseline may already learn most sense choices.
   Phase 3 is only worth keeping if it beats Phase 2 by more than the noise.
4. **Concept vocabulary shift.** ~5.6% of held-out gold concepts are unseen (F7); the parser must produce concepts outside the inventory.

### Proposed decision rules (to fix before seeing results, so they cannot be tuned afterwards)
These are proposals, not established standards; no reference UMR score was found in this project.
* **Baseline is viable** if the Phase 2 run produces valid graphs for >= 95% of dev/test sentences and its Smatch is clearly above
  an untrained / trivial output. The first run *defines* the reference number.
* **Phase 3 is worth keeping** only if its dev *and* test Smatch exceed Phase 2 by more than the run-to-run spread (to be measured with
  at least 2 seeds) and the gain survives the `raw` decoding mode. It must also pass the frame-usage test on unseen sentences (scores
  clearly lower with shuffled / no frame memory, and a gate that opened); otherwise any gain is not attributable to the frames.
* **Cleaning is worth keeping** only if the cleaned run is not worse than the uncleaned run on dev and test.

## Evidence of iteration 1

| deliverable | evidence | reproduce |
|---|---|---|
| Concept analysis (F2-F4) | `umr_frames/concept_analysis.ipynb` | open and run all cells |
| Larger gold dev, no leakage | `umr_frames/data/splits/split_log.json`; assertion in `make_splits.py` | `python umr_frames/make_splits.py` |
| Extended inventory | `umr_frames/data/inventory.jsonl` (11,266: 11,197 PropBank, 17 guidelines, 28 gold-attested, 24 gold singletons), `inventory_meta.json` | `python umr_frames/build_inventory.py` |
| Cleaning with full audit trail | `umr_frames/data/clean/clean_log.jsonl` | `python umr_frames/clean_splits.py` |
| Readiness gates (F5-F7) | gate output | `python umr_frames/gates.py` |
| Frame embeddings tied to inventory | `training/artifacts/frames_emb_meta.json` (sha256) | `python training/phase1_frames/build_frame_embeddings.py` |
| Pipeline correctness (memorisation) | `training/tests/test_pipeline.py`: units PASS; baseline overfit PASS (Smatch 0.958); frames overfit PASS (Smatch 1.000); numbers saved in `training/artifacts/overfit_evidence.json` | `python training/tests/test_pipeline.py` |
| Frame-usage diagnostic (built; result on memorised data: frames not used, gate ~0) | `bilad/diagnostics.py`, `eval_run.py --frame-usage`; F11 | `python training/eval_run.py RUN --split dev --frame-usage` |
| Wiring of both phases at full code path | smoke configs run to final dev/test evaluation | `bash training/scripts/run_local.sh smoke` |
| Injection design choice (F9) | overfit ablation numbers above | see `phase3_frames/README.md` |

## Experiment grid

| run | question |
|---|---|
| `p2_baseline_local` vs `p2_baseline_local_uncleaned` | does cleaning the silver data help? |
| `p2_baseline_local` vs `p3_ret_only_local` | does the retrieval loss alone help? |
| `p2_baseline_local` vs `p3_inject_only_local` | does reading frame memory alone help? |
| `p3_frames_local` (all on) vs the above | do the pieces add up? |
| `p3_frames_local` vs `p3_concat_local` | literal README injection (concat) vs gated |
| `raw` vs `constrained` columns in every run | value of validity / PropBank role-frame selection |
| `p2_strip_wiki_local` vs `p2_baseline_local` re-scored with `eval_run.py --strip-wiki` | does removing `:wiki` from targets help? (`:wiki` is ~2.8% of gold triples; scoring without it moved the baseline by +0.0035 dev / -0.0009 test, so a large effect is not expected) |
| `p2_tier_tag_local` vs `p2_baseline_local` | does a `[GOLD]`/`[SILVER]` input tag stop the model blending silver (small, no `:aspect`) and gold (large, `:aspect` in 97% of dev graphs) styles? Aspect + modal-strength are ~21% of gold triples with ~0.1 recall |
| `p2_tag_nowiki_local` | both together |

| `p2_v2_longer_nowiki_local` (stage A 6 epochs, stage B 12, `:wiki` stripped) | the "best Phase 2" attempt: longer schedule + no wiki. Changes two things at once, so a gain cannot be attributed; compare with `p2_strip_wiki_local` (same schedule as the baseline) to separate them. Evidence so far that more epochs help is weak: stage A plateaued by epoch 2-3 and stage B peaked at epoch 6 of 8 |

These three runs are prepared (`bash training/scripts/run_local.sh data`, about two hours on the laptop) but **not run yet**; the baseline must be re-scored with `--strip-wiki` so every arm is compared on the same gold.

## Design decisions

* **Target = canonical single-line PENMAN, variables renamed `a, b, c...`.** Smatch ignores variable names; the model does not
  have to memorise annotator variables. Round-trip verified on every graph tested.
* **Two-stage training**: gold + silver (gold weight x3), then gold only at a lower LR.
* **Metrics** (`bilad/metrics.py`): corpus Smatch (micro), validity rate, concept F1 (all / PropBank / abstract), PropBank role-violation
  rate, unknown-predicate rate. An invalid graph counts as a miss; it is never excluded.
* **Decoding**: beam 5, `raw` and `constrained` always reported. `constrained` is *selection over beams* (first beam that parses and
  respects PropBank role frames). **True logit-level role masking is not implemented**; it needs a prefix-aware LogitsProcessor.
* **Frame injection is `gated` by default** (see F9 and `phase3_frames/README.md`).
* **L_ret supervision is partly weak** (F8).
* **Inventory is built from train gold only**, so dev/test coverage (F7) is a leak-free estimate.

## Bugs found and fixed

Each of these would have silently distorted results. `tests/test_pipeline.py` guards against 1-3.

1. **BART's shipped generation config has `no_repeat_ngram_size=3`.** Graphs repeat `:ARG1 (` constantly, so decoding produced
   corrupted relations (`:ARF3`, `:ARGV0`) while teacher-forced accuracy was 99%. Decoding parameters are now set explicitly in
   `BilAD.generate`.
2. **`smatch.get_amr_match` keeps a global cache** keyed by node mapping only, cleared only inside smatch's own loop. Called directly,
   it leaked scores between graphs (we saw precision 1.05). The cache is now cleared per pair.
3. **Smatch's restarts are seeded from OS entropy**, so scores changed between identical runs. A deterministic per-pair random source is
   installed; scores are reproducible (checked on 100 pairs) and identity scores 1.0 (checked on 100 graphs).
4. **An empty placeholder graph scores above zero** (smatch counts the root as a triple). Invalid predictions now contribute zero
   matches and zero predicted triples.
5. **Concatenating frame vectors into BART's cross-attention prevents learning** (F9). Replaced by gated injection.

Also corrected along the way: an overfit test that first "passed" only because of bug 2 failed once the metric was fixed; the diagnosis
was under-training (too few steps for free-running decoding), not a decoding bug, so the test now uses 150 steps (baseline) and 300
(frames, whose new modules start from scratch).

## Known limits

* Dev/test are small (73 / 42 gold sentences); the released UMR English training data is mostly silver (F1).
* One real run exists (Phase 2, one seed). Claims about the value of cleaning, the value of frames, seed-to-seed variance and GPU scaling are still open.
* Local (MPS) runs are for checking that the idea works; the GPU configs use bart-large and longer schedules and have not been run.
* No resume-from-checkpoint inside a stage. A stage can be restarted from the previous stage's checkpoint with `init_from`.
* Evaluation is Smatch over the sentence graph; UMR-specific breakdowns (e.g. aspect/attribute accuracy) are not implemented.
* Only the sentence level is covered; Phase 4 (document level) is a plan, constrained by having only 8 annotated documents.
