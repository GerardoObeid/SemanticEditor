# evaluation/: how we measure the parsers and the graphs

All commands run from the project root with `venv/bin/python -m evaluation.<folder>.<module>` (the folders are packages; nothing here changes `sys.path` except to reach `training/umr_training`).

| folder | what | main entry |
|---|---|---|
| `tgf/` | **Text-Graph Fidelity**, our reference-free metric: how closely a sentence graph follows its text, with no gold graph. This is the focus of the evaluation work | `metric.py`, `full.py` |
| `scoring/` | scores of our models against gold or silver labels: sentence parser (Smatch), document level against a no-model baseline, and the metrics of every model generation | `score_sentence_parser.py`, `eval_baselines.py`, `metrics_history.py` |
| `shared_task/` | everything that comes from the 2026 UMR shared task: the UFAL validator and ju:mætf, the English test data, and our d0185 export checked with them | `compare_with_release.py`, `to_public_layout.py` |

## tgf/ (our metric)
Full description, formulas and results: **[`tgf/README.md`](tgf/README.md)**. Headline: TGF-C (content: names, numbers, negations, events; equal weights, rules 1.1, document-bootstrap interval); TGF-R (relations) is a preview and no combined score exists.
| file | what |
|---|---|
| `metric.py` | anchors, matching, scores (rule versions 1.0 to 2.0 by `set_rules`), validity and completeness beside the score, the pilot with injected errors |
| `api.py`, `formats.py`, `relmarkers.py`, `labels.py` | the library layer: `score(rows)`, format detection and profiles (umr, umr-release, amr, penman), the relation-cue check, label conversion between conventions |
| `relations.py` | the TGF-R preview (dependency pairs against graph edges through alignments) |
| `names.py` | the NAME tagger (GLiNER, proper-name filter, threshold 0.7) and the graph-side name reader |
| `full.py`, `names_compare.py`, `names_misses.py` | earlier full-scale run (older weights) and the name-coverage pilot diagnostics |
| `results/` | `pilot.json`, `full.json` (older runs), name-coverage files |

The current experiments, rules written before each run and results are in `comparison/` (index: `comparison/README.md`). `results/full.json` and the numbers `release gold 0.803, v1 0.822, v2 0.884` of the first version used self-information weights and rules 1.0; they are superseded by the table in `tgf/README.md`.

## scoring/
| file | what |
|---|---|
| `score_sentence_parser.py` | Smatch of a parsed set against gold, plain and role-agnostic (`make-inputs` writes the sets, `score` scores a parse). Usage in its docstring |
| `eval_baselines.py` | document-level model against trivial baselines without a model (every event full-affirmative; later events `overlap` the first) |
| `metrics_history.py` | recomputes the basic metrics of every model generation with the same code and writes `METRICS.md` and `metrics_history.json` (do not edit them by hand). Its "training set now" line reads `trainsets/sentence/` as it is when you run it, so it changes when the training data changes |

## shared_task/
| file | what |
|---|---|
| `umrtools/` | NOT uploaded (their code, no licence file in the clone): `git clone https://github.com/ufal/umrtools.git evaluation/shared_task/umrtools` gives the validator `validate.py` and the metric `compare_umr.pl` (ju:mætf) |
| `ref/` | English test of the 2026 shared task (UMR 2.2, LINDAT 11234/1-6132, CC BY-SA 4.0): gold and the two systems' outputs, plus cached release sentences (git-ignored, regenerated from `umr_data/`) |
| `ours/` | our export of d0185, the converted copy and the validator output |
| `to_public_layout.py` | layout only (blank lines, header) and `:poss` -> `:possessor`, so their validator can read our export |
| `compare_with_release.py` | prints our parser's graph next to the release gold graph for a few shared-task sentences, with the Smatch between them |

## Results kept from before (2026-12-06 to 2026-12-08)
- **Document level vs a no-model baseline** (test: 122 samples of 6 documents, 961 gold links, SILVER labels): all links F1 0.659 against 0.547; modal 0.778 against 0.753 (inside the noise), temporal 0.619 against 0.394, coref 0.410 against 0, same_event 0.087, relation 0 (4 gold links). Dev (94 samples, 3 documents): 0.709 against 0.575. Run `venv/bin/python -m evaluation.scoring.eval_baselines --data trainsets/doclevel --pred models/doclevel/predictions.jsonl --set test`. One seed; with 6 test documents a 1-2 point difference is noise. The labels are Gemini/GLM silver: this measures agreement with them, not correctness.
- **UFAL validator on our d0185 export** (`cd evaluation/shared_task/umrtools && python3 validate.py --lang en --max-err 0 ../ours/d0185.public.umr`): 1 error (an event without a temporal relation to `document-creation-time`, which our subset leaves out on purpose) and 117 warnings (36 for `:modal-strength` in the sentence graph, which they mark as deprecated; 82 for words without a node). The official guidelines text writes `:poss`, the validator and the release data use `:possessor`; our export converts it.
- **ju:mætf tool check** on the English test of the shared task: Orange 0.2219 (paper: 0.2219), Sema 0.1851 (paper: 0.1919); we cannot explain the small gap for Sema. We have NOT scored our own parser with it yet: that needs our output on `ref/` texts, and our conventions differ from the gold (no `document-creation-time`, no `:wiki`, `:modal-strength` in the graph).
- **Name coverage pilot** (GLiNER `urchade/gliner_medium-v2.1`, proper names): gold 0.91, Sema 0.74, Orange 0.64 (support: 0.98, 0.975, 0.83). The filter and threshold were chosen after looking at the gold misses of this same test set, so 0.91 is optimistic. The ordering differs from ju:mætf (Orange above Sema); TGF generalises this pilot.

## TGF as a library (2026-12-13)
`evaluation/tgf/api.py`: `score(rows, fmt="auto")` with rows `{text, graph, doc_id?}` returns the format, TGF-core with a document-bootstrap interval, recall, support and F per category, and a relation-cue table. `formats.py` detects the format (`umr`, `amr`, `penman`, `unknown`) from the graphs and holds the profiles (how each format writes `because`, `if` ...); `relmarkers.py` is the relation-cue check (exploratory, not part of TGF-core). Command line: `OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python -m evaluation.tgf.api --input file.jsonl --out res.json`. Tests: `venv/bin/python -m pytest -q comparison`.
Limits: names, numbers, negations, events and dates are read from any PENMAN graph, so UMR and AMR work as they are; a format that is not PENMAN needs an adapter that converts it to PENMAN first (none written). Tested on UMR graphs (v3, release gold) and on AMR-derived graphs in UMR layout (release auto-converted blocks); no real AMR corpus is available offline, so the `amr` profile has not been tried on native AMR files. English only (the cue table and the extractors).
