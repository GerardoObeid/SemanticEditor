# Platform: conclusions from the SEMPROJ study

Written 2026-11-28 by the platform session after reading `README.md`, `CLAUDE.md`, `PLAN.md`,
`README_MODEL.md`, `schema.md`, `graph_editing/README.md` and the layout of `graph_editing/`.
This file states what the project is, what is actually built and measured, and what it means
for the `platform` we are about to build here.

## 1. What SEMPROJ is

**Research question:** can an explicit semantic representation (a graph) help an LLM change
*exactly* what the user requests in a document, while preserving everything else byte-for-byte?

The chain the project built:

```
gold UMR release --> umr_curated (train data) --> BART-large parser (Smatch ~0.5)
      --> parse open-licence corpus (20k sentences, noisy silver graphs)
      --> graph_editing/ : prompt -> tools -> target sentences/nodes (no edits applied yet)
```

Key resources and their sizes:

| thing | where | size / state |
|---|---|---|
| curated training data | `umr_curated/` | 1,789 train (287 gold), dev 62, test 61; 17 validation gates |
| trained parser | `results/umr_a8_large_fp32/` | bart-large, dev Smatch 0.506 / test 0.467, beam 5 |
| silver corpus + graphs | `datasetGeneration/` | 20,066 kept sentences of 490 docs, all silver |
| reviewed graphs | `datasetGeneration/out/ours_gold/` | 123 sentences human-checked (user + Gemini) |
| editing prototypes | `graph_editing/` | router + grounding + index + graph_ops, 18 docs with graphs, 40 eval prompts |
| gold documents with doc-level links | `umr_curated/documents_gold.jsonl` | 7 documents, 249 sentences (coref/temporal/modal) |
| PropBank inventory | `propbank/frames.jsonl` | 11,198 frames, no examples |
| UMR alignments | `umr_data/` | only ~468 gold sentences have node->word spans |

## 2. What is actually built (vs. aspirational)

The `graph_editing/README.md` loop diagram is honest about this. Built and measured:

- **Router / retrieval**: prompt -> tool(s) + affected sentences + nodes. Hybrid retrieval
  (grounded entities/frames/dates/facts + whole-prompt similarity) is the default; a learned
  ranker exists but is opt-in (worse on terse real prompts). Tool top-1 33/40, first-ranked
  sentence correct 30/36 — with the strong caveat that the labels were written by the assistant.
- **Grounding**: spaCy analysis of the prompt, entity/frame/date/fact matching against the
  graphs, old-vs-new value extraction from syntax, "NEW" words reported for the planner.
- **Graph operations** (`graph_ops.py`, 209 lines): 11 node-level tools as PENMAN operations,
  each returns (new graph, report), refuses bad requests, re-validates. Verified by 11,565
  exhaustive operations (well-formedness only, not UMR correctness).
- **Explainability**: `explain.py` gives per-word groundings, per-sentence score decomposition
  and counterfactuals. This is a real asset — every retrieval decision is inspectable.

Not built (this is what `platform` is for):

- **Planner** (`fill_params`): filling tool arguments from the prompt. Old/new values are
  already read by the grounder; the planner just has to use them.
- **Regeneration** (`write_sentence` / `rewrite_span`): graph -> text for touched sentences only.
  Needs `align_nodes` (node -> word spans), which itself can be measured on the 468 gold
  alignment sentences.
- **Verification wiring**: the structure gate `check.py` is not wired in; `check_realization`
  (re-parse + Smatch) is uncalibrated (parser is ~0.5).
- **Commit layer**: stable sentence ids, incremental index update, document versions, undo.
  The index is rebuilt from scratch today.
- **Document layer**: coref/temporal/modal links exist only for the 7 gold documents; no link
  predictor yet.

## 3. Measured findings that must shape the platform

1. **The graph's benefit is not yet isolated.** The one editing demo (106 sentences, 10 edits)
   kept 77/106 sentences verbatim vs 36 for full-text rewrite — but candidates were found by
   lemma matching, and the text-only ablation was never run. The core research question is open.
   *The platform must make the graph-vs-text ablation a first-class experiment, not an afterthought.*
2. **Small LLMs are bad relevance judges and bad zero-shot classifiers, but fine at closed jobs.**
   qwen2.5 1.5B/7B filtering and tool-choosing stages all measured WORSE than pure retrieval.
   Design rule confirmed: code retrieves and verifies; the model only fills parameters and
   writes text, with closed choices and line formats.
3. **Retrieval distribution problem.** A learned ranker beats similarity on its own synthetic
   data (single-target paraphrases) but loses on terse multi-target entity-centric prompts.
   Two test sets = two different tasks. The platform needs a way to collect REAL user prompts
   with labels (this is also the top item in graph_editing's plan).
4. **"Passes the checker" ≠ accurate.** 92% of 159 polished sentences had a material difference
   per the round-trip judge; repair to 73% cost $0.030/sentence. Gate is form, not meaning.
5. **Parser is the bottleneck for verify/regenerate.** At ~0.5 Smatch, re-parse verification is
   unreliable without calibration. Entity identity, roles, names, quantities are the things
   that matter for editing; aspect/sense numbers less so.
6. **Alignment is the highest-leverage missing piece for editing.** With node->word spans, an
   edit rewrites ONLY the aligned words and everything else stays verbatim — the strongest form
   of "change only what was asked". Sparse in gold (80% of nodes, 55% of words), absent in silver.
7. **Data provenance discipline is strict.** Generated data is always silver, never used for
   evaluation; single seed; honest noise bands (dev/test are 62/61 sentences: 1-2 points is noise);
   every number in the READMEs carries its caveats. The platform must preserve this culture:
   every automated decision traceable (`explain.py` precedent), every claim measured.

## 4. What "platform" should be

Synthesis of `graph_editing/`'s plan section and `PLAN.md` section 4: a runnable application
that completes the loop the prototype only starts:

```
text + graphs --> document state (sentences, entities, links, versions)
user prompt    --> LOCATE (ground, find sentences) -> PLAN (tools + params)
               --> EXECUTE (graph_ops) -> REGENERATE (spans or one sentence)
               --> VERIFY (structure gate, re-parse compare, preservation)
               --> COMMIT (stable ids, index update, version, undo)
```

Recommended build order (each step measurable before the next, per project rules):

1. **Document state + commit layer**: stable sentence ids, versions, undo, incremental index.
   Cheap, unblocks everything else, and `check_preserved` becomes trivial.
2. **Wire the structure gate** (`check.py`) after every operation, plus frame-role compatibility
   from PropBank for `change_frame`.
3. **Planner** (small LLM, closed choices over grounded candidate sites).
4. **Aligner** (`align_nodes`), scored on the 468 gold alignment sentences; then `rewrite_span`.
5. **Regeneration** for touched sentences only; `check_realization` calibrated on unedited
   sentences first.
6. **The isolating experiment**: same small model, graph-routed edits vs plain full-text rewrite,
   same prompts, collateral change measured.
7. **Real prompt collection** from actual use of the platform (the #1 evaluation gap).

## 5. Concrete reuse candidates from `graph_editing/`

The prototype code is small (~1,500 lines in the five core modules) and directly reusable:
`doc_graph.py` (PENMAN loading, no-op model so `:ARG1-of` keeps direction), `index.py`
(lookups + lexical/dense search, 0.15 s build for 480 sentences), `ground.py` (grounding),
`router.py`, `graph_ops.py`, `tools.py`, `explain.py`. The 18 documents in
`graph_editing/data/docs/` and the 40 eval prompts are the starting test material.
Note the environment constraints: `venv/bin/python`, faiss-before-torch import order,
`HF_HUB_OFFLINE=1`, MPS device, smatch not thread-safe.
