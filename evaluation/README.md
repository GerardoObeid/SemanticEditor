# evaluation/: checks that do not need our own gold

Here we keep two things: the tools of the 2026 UMR parsing shared task (not ours), and our own small checks.

| file | what |
|---|---|
| `umrtools/` | NOT uploaded (their code, no licence file in the clone): `git clone https://github.com/ufal/umrtools.git evaluation/umrtools` gives us the shared task's file validator `validate.py` and the metric `compare_umr.pl` (ju:mætf) |
| `to_public_layout.py` | layout only (blank lines, header) and `:poss` -> `:possessor`, so their validator can read our export |
| `metrics_history.py` | recomputes the basic metrics of every model generation with the same code and writes `METRICS.md` (the evolution of the project in one table) and `metrics_history.json` |
| `compare_with_release.py` | prints our parser's graph next to the release gold graph for a few sentences of the shared-task English test, with the Smatch between them |
| `eval_baselines.py` | scores the document-level model against trivial baselines without a model (every event full-affirmative; later events `overlap` the first) on the same samples |
| `ne_coverage.py`, `ne_misses.py` | pilot of a reference-free metric: GLiNER finds proper names in the TEXT, the metric is the share the graph has as `name` nodes (recall) and the share of graph names found in the text (support) |
| `ref/` | English test of the 2026 shared task (UMR 2.2, LINDAT 11234/1-6132, CC BY-SA 4.0): gold and the two systems' outputs; result files of the pilot |
| `ours/` | our export of d0185, the converted copy and the validator output |

## Results (2026-12-06 to 2026-12-08)
- **Document level vs a no-model baseline** (test: 122 samples of 6 documents, 961 gold links, SILVER labels): all links F1 0.659 against 0.547; modal 0.778 against 0.753 (inside the noise), temporal 0.619 against 0.394, coref 0.410 against 0, same_event 0.087, relation 0 (4 gold links). Dev (94 samples, 3 documents): 0.709 against 0.575. Run `venv/bin/python -B evaluation/eval_baselines.py --data trainsets/doclevel --pred models/doclevel/predictions.jsonl --set test`. One seed; with 6 test documents a 1-2 point difference is noise. The labels are Gemini/GLM silver: this measures agreement with them, not correctness.
- **UFAL validator on our d0185 export** (`python3 umrtools/validate.py --lang en --max-err 0 ours/d0185.public.umr`): 1 error (an event without a temporal relation to `document-creation-time`, which our subset leaves out on purpose) and 117 warnings (36 for `:modal-strength` in the sentence graph, which they mark as deprecated; 82 for words without a node). The official guidelines text writes `:poss`, the validator and the release data use `:possessor`; our export converts it.
- **ju:mætf tool check** on the English test of the shared task: Orange 0.2219 (paper: 0.2219), Sema 0.1851 (paper: 0.1919); we cannot explain the small gap for Sema. We have NOT scored our own parser with it yet: that needs our output on `ref/` texts, and our conventions differ from the gold (no `document-creation-time`, no `:wiki`, `:modal-strength` in the graph).
- **Name coverage pilot** (GLiNER `urchade/gliner_medium-v2.1`, proper names): gold 0.91, Sema 0.74, Orange 0.64 (support: 0.98, 0.975, 0.83). We chose the filter and threshold after looking at the gold misses of this same test set, so the 0.91 ceiling is optimistic; we need a second untouched set. The ordering differs from ju:mætf (Orange above Sema): that is the point of the check, not yet a validated metric.
- GLiNER needs transformers < 5, so we ran it in a separate environment outside the project (`pip install gliner "transformers<5" penman protobuf`).
