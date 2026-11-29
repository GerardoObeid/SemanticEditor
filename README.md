# Editing Meaning, Not Just Text: Semantic Control for Reliable LLM Writing

## Project status (updated 2026-11-29)

**Goal.** Let a small LLM edit a document by editing a semantic graph of it, so that only what was asked changes. That needs (1) a parser that turns English text into accurate sentence-level UMR graphs, (2) a document layer that tracks entities and dependencies between sentences, and (3) a set of graph-editing tools with a verifier.

**How we are doing it.**

```
gold UMR release --curate--> umr_curated --> baseline parser (BART-large, release data)
                                                        |
our documents (datasetGeneration/documents/) --> parser graphs --> rules, corrector, judge, review, gate --> our graphs
                                                                                            |
our graphs --> train --> chosen parser (Qwen3-1.7B + LoRA) --> new documents --> graph-editing tools --> editing experiments
```

Documents to read: [`docs/brief.tex`](docs/brief.tex) (the current status, for a reader outside the project), [`datasetGeneration/documents/README.md`](datasetGeneration/documents/README.md) (our documents by stage and what is gold), [`datasetGeneration/README.md`](datasetGeneration/README.md) (how our graphs are made), [`docs/README_MODEL.md`](docs/README_MODEL.md) (what the baseline parser gets right and wrong), [`docs/PLAN.md`](docs/PLAN.md) (the assessment of 2026-11-16, partly superseded), [`docs/schema.md`](docs/schema.md) (the prompt and output contract of the document annotator), [`CLAUDE.md`](CLAUDE.md) (working rules). The `docs/` folder also holds [`REPO_MAP.md`](docs/REPO_MAP.md) (a layout survey).

### 1. Parser: chosen model and baseline

- **Chosen: Qwen3-1.7B + LoRA** (`training/qwen/`, adapter in `results/qwen17_modal_final/adapter_1p7b/`). Trained on modal data from our 40 documents (train 628, dev 66, test 170 sentences), chosen from a 17-run matrix with one change per run. Test Smatch 0.717 on our 170 test sentences, dev 0.691 (`results/qwen17_modal_final/results/1.7B_modal/final_metrics.json`). Part of that test set is not fully reviewed (see `datasetGeneration/documents/README.md`).
- **Baseline: BART-large** (`training/kaggle/train_umr.py`, run in `results/umr_a8_large_fp32/`). Trained on the release data plus silver graphs. Dev Smatch 0.506 (62 sentences), test 0.467 (61 sentences), beam 5, one seed. Its weaknesses: missing content (recall below precision), extra `say-01` roots and extra `person` nodes.
- These numbers are on different test sets and conventions. They must not be put on one scale (see the appendix of `docs/brief.tex`).

### 2. Our documents and graphs

- **Training documents** (`datasetGeneration/documents/current/`): 40 documents, 864 sentences. Not all are reviewed: 20 come from the first growth batch (`datasetGeneration/documents/revision/`), which is judged but not gold.
- **New documents** (`datasetGeneration/documents/new_docs/`): 60 documents, 1,418 sentences, parsed on 2026-11-29 with the Qwen parser (reduced vocabulary, with alignments): 1,418 of 1,418 valid, 1,416 aligned (`datasetGeneration/documents/new_docs/parsed/summary.json`). 1,406 were valid on the first pass; a 5-beam retry recovered 11 of the 12 failures and d0360-s017 was annotated by hand. Not judged or reviewed yet.
- **In use, in total**: 100 distinct documents (union by id: the 40 and the 60 do not overlap; the batch-1 documents are inside the 40), with 2,282 sentences (864 + 1,418). Of the 490 documents in the pool, the other 390 are not used.
- **Corpus and flow** (`datasetGeneration/`): 490 open-licence documents (20,843 sentences, the raw pool count before our filters) are parsed by the baseline. Our graphs come from deterministic rules, a corrector model, a judge and repair loop, and a gate that checks the structure. A person reviewed 123 sentences from 5 documents; that set is reviewed with a model's help, not a purely human gold.
- **Guidelines**: `datasetGeneration/guidelines/OUR_GUIDELINES.md` (draft v1.0, 38 departures from UMR 0.9). Not signed off by annotators.
- **Gold versus silver**: only what a person has reviewed counts as gold. Judged or parsed graphs are silver and are never used for evaluation.

### 3. Editing and alignments

- **Graph tools** (`graph_editing/`): a router and a registry of 22 edit tools are built. 11,565 tool applications on our 480 sentences gave valid graphs. That checks well-formedness only, not correctness. The planner, the rewrite of changed sentences and the re-parse check are not built, so no end-to-end edit has run yet.
- **Alignments**: a rule-based aligner (`training/lora/aligner.py`) reaches F1 0.79 against the release's human alignments and aligns about 80% of our nodes. Learned alignments did not work (F1 0.09).
- **Editing experiment** (archived in `datasetGeneration/_archive/`): on one 106-sentence document with 10 edits in a row, splitting an edit into planned tool calls kept more original sentences verbatim than a full rewrite (for `gpt-4.1-mini`: 77 of 106, against 36). Whether the graph itself is what helps has not been tested.

### What is next

1. Review the 28 open sentences of the first batch and the 60 new documents, starting with the sentences the judge flagged.
2. Decide whether `parse_docs.py` should quote bare x/y values (such as 3/4) automatically; bare values were among the causes of the 12 first-pass failures. Open, awaiting a decision.
3. Judge the 60 documents. This costs money, so a dollar cap is needed before any Azure call.
4. Add reviewed long examples to training, and report Smatch on long sentences next to the full test.
5. Run Qwen3-4B on the same setting; keep 1.7B unless it gains more than 2 points.
6. Build the planner and the re-parse check, then test whether graph-conditioned editing beats a plain rewrite.

### Where things are

| path | what |
|---|---|
| `datasetGeneration/documents/` | OUR documents by stage: `current/` (the 40 the parser trains on), `revision/` (batch 1, judged, not gold), `new_docs/` (60 to parse). Read `datasetGeneration/documents/README.md` |
| `training/qwen/` | the chosen parser (Qwen3-1.7B + LoRA): the trainer and `parse_docs.py` to parse new documents |
| `docs/` | `brief.tex` (the status brief), `PLAN.md`, `README_MODEL.md`, `schema.md` (moved here from the root), `REPO_MAP.md` (layout survey, 2026-11-28) |
| `datasetGeneration/` | our corpus, the parse of it, the guidelines, the current flow (`pipeline/6_improve`), and the archive of the first run (`_archive/`). Start at its README |
| `umr_curated/` | the clean release dataset (gold and silver), used as the baseline's training input. Its build code (`umr_curation/`) is not in the project any more: the folder `legacy/` no longer exists |
| `training/kaggle/` | the baseline trainer, its notebooks and tests |
| `training/lora/` | LoRA fine-tuning of the baseline on our data, and the rule-based aligner (not trained yet) |
| `graph_editing/` | the router, tools and evaluation of graph-based editing (see its README) |
| `platform/` | the graph editor web app (TypeScript monorepo; see its README) |
| `results/` | outputs of the runs in use (the chosen parser's adapter and the baseline) |
| `annotation/` | parse whole documents with the OLD BART parser (the Qwen parser is `training/qwen/parse_docs.py`) |
| `legacy/` | does not exist any more (checked 2026-11-29). It held old pipelines and old runs; the user approved its removal, and none of it is used by active code |
| `propbank/`, `umr_data/` | frame inventory; raw UMR release (read-only source) |
| `training/bilad/` | older code still imported by the dataset builders and tests; `training/README.md` is the record of the old phase-based results |

---

## Overview

Large Language Models excel at rewriting text but often fail to change _only_ what is requested, unintentionally altering facts, entities, or arguments. This project investigates whether maintaining an explicit structured semantic representation can serve as a "contract" specifying what an LLM is allowed to change and what it must preserve.

## Core Research Question

Can an explicit semantic representation help an LLM change exactly what the user requests while preserving everything else?

## Proposed Methodology & Plan

- **Semantic Representation:** We will utilize a hybrid graph combining **Abstract Meaning Representation (AMR)**, **Uniform Meaning Representation (UMR)**, external knowledge graphs, and PropBank complements.
- **Pipeline Structure:**
  `Text` $\rightarrow$ `Semantic Graph` $\rightarrow$ `Requested Semantic Edit` $\rightarrow$ `Constrained Rewrite` $\rightarrow$ `Semantic Verification`
- **Core Components:**
  - **Extraction & Maintenance:** A lightweight open-weight LLM maintains the semantic argument graph (leveraging resources like PERSUADE 2.0 for argumentation components).
  - **Constrained Generation:** A stronger generative LLM produces revised text conditioned explicitly on graph constraints.
  - **Verification:** Post-edit analysis checks whether the requested semantic transformation was correctly realized.
- **Extended Project (200 Hours):**
  - Expand semantic representations and evaluate sophisticated editing scenarios.
  - Develop an interactive writing interface for visualizing and editing semantic structures.
  - Conduct user studies comparing conventional prompting vs. semantic editing.

## Evaluation Tasks

- Shortening or rephrasing passages while preserving meaning.
- Removing evidence while maintaining corresponding claims.
- Emphasizing selected information without altering factual content.
- Modifying specific claims while preserving unrelated information.
- Changing selected entities or relations without collateral semantic drift.
