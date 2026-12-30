# Editing Meaning, Not Just Text: Semantic Control for Reliable LLM Writing

We built an English **UMR (Uniform Meaning Representation) parser**, the dataset we built it with, and the tools around it: raw text -> sentence graphs -> word alignments -> document-level links (modal, temporal, coreference), then graph-based editing and a web editor. This is the state on 2026-12-09. Every number comes from a file in this repository (named next to it), and where we did not measure something, we say so.

The question behind the project is whether an explicit semantic graph can help an LLM change exactly what a user asks for and keep everything else. The parser and the dataset are the first half of the answer; the editing experiment that answers it has not been run yet (section 9).

What makes the project different is **how we built the dataset**. We did not annotate from scratch. We ran a loop in which a model proposes graphs, rules and checks repair them, and the repaired data trains a better model that proposes the next batch. Section 2 explains it.

## 1. The whole project in one picture

```mermaid
flowchart LR
    T["texts<br/>490 open-licence documents<br/>dataset/corpus"] --> L["iterative loop<br/>model proposes, checks repair<br/>dataset/"]
    R["UMR release<br/>first model and first graphs<br/>not uploaded"] --> L
    L --> D["our dataset<br/>99 documents, 2,271 sentence graphs<br/>99 document-level annotations"]
    D --> TR["training<br/>training/ (Kaggle T4 x2)"]
    TR --> M["models<br/>sentence parser + document-level model<br/>models/"]
    M --> P["pipeline<br/>text to graphs, alignments, links<br/>pipeline/"]
    M -. "parses the next batch" .-> L
    P --> S["serving<br/>POST /parse_document<br/>serving/"]
    S --> W["web editor<br/>platform/"]
    P --> G["graph editing<br/>router and tools<br/>graph_editing/"]
    E["evaluation<br/>baselines, validator, metrics<br/>evaluation/"] -. "measures" .-> M
```

## 2. How we built the dataset: texts, model, annotate, repair, retrain

We did not annotate 99 documents by hand. Each generation of the parser proposed graphs for new texts, a fixed set of rules and checks repaired them, and we trained the next generation on the repaired data.

```mermaid
flowchart LR
    A["1 · texts<br/>490 open-licence<br/>documents"] --> B["2 · the parser<br/>proposes a graph<br/>per sentence"]
    B --> R["3–7 · repair<br/>rules, structure gate,<br/>judge and repair,<br/>long-context audit,<br/>hand fixes"]
    R --> H["v1<br/>99 documents<br/>2,271 sentences"]
    H --> I["8 · retrain<br/>the parser"]
    I -. "parses the next batch" .-> B
    H --> J["9 · document-level<br/>annotation and repair"]
    J --> K["10 · train the<br/>document-level model"]
```

We ran the loop three times:

| generation | parser that proposed the graphs | what it parsed | what the data became | score on our 170 frozen test sentences |
|---|---|---|---|---|
| 0 | BART-large trained on the UMR release | the first 40 documents | `frozen_40_v0`: 864 sentences, kept read-only | not measured on this test (its release-test score is 0.467, another test set) |
| 1 | Qwen3-1.7B + LoRA trained on those 40 documents (628 training sentences) | 59 new documents (`new20`, `new40`) | repaired with steps 3 to 7 | Smatch **0.717** (dev 0.691) |
| 2 | Qwen3-1.7B + LoRA retrained on 89 documents (2,035 training sentences) | the same documents again, to measure | `v1`: 99 documents, all passing the gate | Smatch **0.740**, 170 of 170 graphs valid |

> **Scores on older test labels.** The scores in this table, in section 4 and in the table below were measured on the labels of the day (the 170 frozen test sentences of dataset v1, before the full review of v3 on 2026-12-30). They are not comparable with scores on the corrected v3 test, and the corrected graphs were made by models, not reviewed by a person. The runs on the UMR release test are not affected. The stored 311-sentence predictions of later runs were scored again: `models/RESCORED_ON_CORRECTED_V3.md`.

[`dataset/data/README.md`](dataset/data/README.md) describes each step in detail, with the tool and the counts from the files (12 steps). In short, 274 of the 2,271 sentences carry a tagged correction from steps 6 and 7, and the 40 old documents changed 58 graphs after we froze them. We reviewed the 20 `new20` documents and part of the old 40 by hand, but nobody checked every sentence of the 99 documents. The gate checks structure, not meaning.

```mermaid
flowchart LR
    subgraph corpus["dataset/corpus"]
        C1["downloads/raw.jsonl<br/>526 downloaded"] --> C2["raw.jsonl<br/>490 cleaned"]
    end
    subgraph data["dataset/data"]
        D0["frozen_40_v0<br/>first 40 documents, read-only"]
        D1["v1<br/>final sentence graphs"]
        D2["doclevel<br/>99 annotations"]
    end
    C2 --> D0
    C2 --> D1
    D0 -. "same graphs, then repaired" .-> D1
    D1 --> D2
    D1 --> TS["trainsets/sentence"]
    D2 --> TD["trainsets/doclevel"]
```

### Where we want to go: from 99 to almost 500 documents

The corpus already holds **391 documents we have not annotated yet** (18,446 sentences, mostly news, stories, encyclopedia, science and how-tos). We want to run the same loop on them, with the current parser as generation 3, to reach about **490 documents**. The English UMR release is much larger in total, but almost all of it is a conversion from AMR with no document-level layer, so our dataset is already comparable in its fully annotated part:

| | documents | sentences | document-level relations |
|---|---|---|---|
| English UMR release (our copy of `umr4nlp/umr-data`, `umr_data/umr_statistics.txt`) | 584 | 31,534 | 2,287, all in the 176 documents with a full annotation (1,476 sentences); the other 569 documents are conversions with no document-level layer |
| 2026 shared task, English training data (paper, Table 1) | 4 clean files + 570 converted files | 180 clean + 29,872 converted | not given |
| **Ours today** | **99** | **2,271** | **18,931** links (made by a model, not by people) |
| **Target** | **about 490** (99 + 391) | **about 20,800** | same method |

```mermaid
flowchart LR
    A["corpus<br/>490 documents<br/>20,843 sentences"] --> B["done<br/>99 documents<br/>2,271 sentences"]
    A --> C["to do<br/>391 documents<br/>18,446 sentences"]
    C --> D["the loop of this section:<br/>propose, check, repair, review a sample"]
    D --> E["about 490 documents<br/>with document-level links"]
    B --> D
    D -. "retrain, parse the next batch" .-> C
```

Two things have to come before the extension. First, the reference-free metrics of section 5, so we can see whether adding documents keeps the dataset consistent. Second, a person-checked sample, so we can measure the growth against something real. The document counts above come from the files named in the table. The sentence counts of the corpus use our own sentence splitter, so they differ slightly from the 2,271 graphs of the final data.

## 3. The modules

### `dataset/`: texts, rules and the quality-control code
`corpus/` (download and clean), `guidelines/` (our annotation rules, 37 departures from UMR 0.9, numbered up to DEP-38), `code/` (the gate `code/gate/check.py`, the judge and repair tools, the document-level tools; `code/README.md` says which scripts still run), `data/` (the three folders above). Start at [`dataset/README.md`](dataset/README.md).

### `training/`: fine-tuning with LoRA, locally and on Kaggle
```mermaid
flowchart LR
    LIB["umr_training/<br/>shared helpers"] --> SP["sentence_parser/<br/>train and predict"]
    LIB --> DL["doclevel/<br/>train"]
    SP --> KG["kaggle/<br/>code zip + short notebooks"]
    DL --> KG
    KG --> AD["adapters and metrics<br/>copied to models/"]
```
Both models are small Qwen3 models that we adapt with LoRA, so we train only a few million parameters. The two trainers share one library of helpers (graphs, scores, devices, checkpoints), and the Kaggle notebooks run exactly the same code: `kaggle/build_package.py` packs it into a zip and the notebook only unpacks and runs it, with nothing copied into the notebook. We can resume a run after a stop. See [`training/README.md`](training/README.md). We have not yet verified a full Kaggle run with this packaging.

### `models/`: the two adapters and their numbers
`sentence_parser/` (adapter of 2026-12-05, plus the metrics of the first adapter) and `doclevel/` (adapter, `keep_tokens.json`, metrics, predictions, training log). The weights are git-ignored (133 and 145 MB; GitHub refuses files over 100 MB). See [`models/README.md`](models/README.md).

### `pipeline/`: text in, three layers out
```mermaid
flowchart LR
    X["raw text"] --> S1["split sentences"]
    S1 --> S2["sentence parser<br/>Qwen3-1.7B + LoRA"]
    S2 --> S3["unique variables<br/>s1a, s1b, s2a ..."]
    S3 --> S4["rule-based aligner<br/>node to words"]
    S3 --> S5["document-level model<br/>window 6 + 8 entity-only sentences"]
    S5 --> S6["clean and validate the links"]
    S4 --> S7["UMR text<br/>graphs, alignments, links"]
    S6 --> S7
```
Call `Pipeline().parse_document(text)` or run `python -m pipeline.run`. It handles one request at a time, and the output is a prediction. See [`pipeline/README.md`](pipeline/README.md).

### `serving/` and `platform/`: the page
```mermaid
flowchart LR
    U["web editor<br/>platform/apps/web"] --> API["API<br/>platform/apps/api"]
    API -->|"Analyze document"| SV["serving/parser<br/>POST /parse_document"]
    SV --> PL["pipeline/"]
    API --> DB[("sentence graphs, words, alignments,<br/>document links marked as prediction")]
    U -. "locate an edit" .-> ED["serving/editor<br/>POST /locate"]
```
Saving a document never calls the model; analysis is an explicit action. We have not verified the browser UI against the real parser live.

### `graph_editing/`: edit by editing the graph
A router decides which tool an edit request needs and where it acts, and a registry of tools changes the graph. The tests are in `graph_editing/tests`. See [`graph_editing/README.md`](graph_editing/README.md).

### `evaluation/`: checks that do not need our own labels
```mermaid
flowchart LR
    PR["model predictions"] --> B["scoring/eval_baselines.py<br/>against a baseline with no model"]
    PR --> V["UFAL validator and ju:mætf<br/>shared-task tools"]
    PR --> N["Text-Graph Fidelity (tgf)<br/>reference-free metric"]
```
See [`evaluation/README.md`](evaluation/README.md).

## 4. Results (read the limits)

> **Scores on older test labels.** The scores in this table, in section 4 and in the table below were measured on the labels of the day (the 170 frozen test sentences of dataset v1, before the full review of v3 on 2026-12-30). They are not comparable with scores on the corrected v3 test, and the corrected graphs were made by models, not reviewed by a person. The runs on the UMR release test are not affected. The stored 311-sentence predictions of later runs were scored again: `models/RESCORED_ON_CORRECTED_V3.md`.

| layer | model / method | result | where |
|---|---|---|---|
| sentence graphs | Qwen3-1.7B + LoRA r32, adapter of 2026-12-05 (89 documents) | Smatch 0.740 on our 170 frozen test sentences, 170 of 170 graphs valid; measured on 2026-12-09 on the Mac with greedy decoding and the full output vocabulary; dev not scored; one seed | `models/README.md` |
| sentence graphs | first adapter (2026-11-28, 628 training sentences) | Smatch 0.717 on the same test, dev 0.691; this adapter is archived | `models/sentence_parser/2026-11-28/` |
| sentence graphs | BART-large baseline on the release data | dev 0.506, test 0.467 (another test set and convention: not comparable) | `docs/BASELINE_ANALYSIS.md` |
| alignments | rule-based aligner | node-level F1 0.79 against the release's human alignments; aligns about 80% of our nodes | `pipeline/aligner.py` |
| document level | Qwen3-1.7B + LoRA | test 122 samples of 6 documents: F1 0.659 against 0.547 for a baseline with no model (modal 0.778 vs 0.753, temporal 0.619 vs 0.394, coref 0.410 vs 0, same_event 0.087, relation 0 on 4 links) | `models/doclevel/metrics.json`, `evaluation/` |

### The basic metrics, generation by generation
We recompute the same metrics for every generation from saved predictions, with the same code, on the same 170 frozen test sentences (`evaluation/scoring/metrics_history.py` writes [`evaluation/scoring/METRICS.md`](evaluation/scoring/METRICS.md)):

| generation | trained on | Smatch P | R | F1 | valid graphs | concept F1 | role violations | unknown predicates |
|---|---|---|---|---|---|---|---|---|
| 0: BART on the UMR release | release sentences | not measured on this test | | | | | | |
| 1: Qwen3-1.7B + LoRA, 2026-11-28 | 628 sentences, 30 documents | 0.715 | 0.719 | **0.717** | 99.4% | 0.757 | 2.6% | 6.6% |
| 2: Qwen3-1.7B + LoRA, 2026-12-05 | 2,035 sentences, 89 documents | 0.743 | 0.737 | **0.740** | 100% | 0.768 | 2.4% | 6.5% |

Going from 628 to 2,035 training sentences improved every metric a little, and Smatch by 2.3 points (one seed, 170 sentences: more than the 1 to 2 point noise, but we have not confirmed it on dev). The two weak spots did not move: about 2.4% of numbered roles are not allowed by PropBank, and 6.5% of predicates get a sense that is not in the inventory. For the document-level model, `evaluation/scoring/METRICS.md` has a table of the same kind (precision, recall and F1 per link type, against a baseline with no model).

**Limits.** A model made the document-level labels (Gemini, partly repaired by GLM) and a validator checked them, not a person, so these numbers measure agreement with the labels, not correctness. The test is 6 documents: 1 or 2 points are noise, and the modal result is inside the noise of the baseline. The training loss reached 0.019 (likely overfitting). Our conventions depart from UMR 0.9 in documented places (`dataset/guidelines/OUR_GUIDELINES.md`), so our scores are not on the scale of the 2026 shared task.

## 5. Measuring graph quality: the metrics we want to build

Today there is no good way to say **how good a UMR graph is**. The usual score, Smatch (and `ju:mætf` in the 2026 shared task), compares a graph with a reference graph, so it needs a gold annotation that is expensive, often incomplete, and depends on the annotation conventions of whoever made it. In the shared task, systems ranked differently under different metrics, and the organisers say that the scores depend on word alignment and on what each gold file happens to annotate. Without a measure that works on any graph, it is hard for us to compare conventions, hard to say whether a dataset is consistent, and therefore hard to **standardise UMR**. To our knowledge (one literature search, not exhaustive) no reference-free metric for UMR exists.

We want to develop such metrics, ones that look at the graph and its text and need no reference graph:

```mermaid
flowchart LR
    G["a graph and its text"] --> A["structure<br/>valid, allowed roles, aspect, senses<br/>BUILT: the gate, dataset/code/gate"]
    G --> B["coverage<br/>are the names in the text in the graph?<br/>PILOT: evaluation/tgf/names.py"]
    G --> C["modality behaviour<br/>does a negation or a may change the value as it should?<br/>PLANNED"]
    G --> D["consistency<br/>across sentences, and sentence graph versus document links<br/>PLANNED"]
    G --> E["a small human sample<br/>to check that the metrics track correctness<br/>PLANNED"]
```

What exists, with its limits:
- **Structure**: our gate (`dataset/code/gate/check.py`) rejects invalid graphs without any reference, and all 2,271 final graphs pass. It checks form, not meaning.
- **Name coverage (pilot)**: an entity extractor (GLiNER) finds proper names in the text, and the metric asks whether the graph has them. On the 2026 shared-task English test it scored the gold graphs 0.91, one system 0.74 and the other 0.64, and it caught misspelled names that `ju:mætf` did not. We tuned the filter on that same test set, so the 0.91 is optimistic and we need a second, untouched set.
- **Consistency (a first number)**: in an earlier check over 40 documents, the document-level modal links disagreed with the sentence graphs' `:modal-strength` in 19% of cases. That is a measurable inconsistency, but we have not re-measured it on the final data.
- **Planned, not built**: tests of modality (the same sentence with and without a negation or a modal verb, where we know the right change), cross-sentence consistency, and a small sample checked by two people to see whether the metrics follow correctness.

## 6. Quick start
- Whole document, Mac, models in `models/` (weights are not in git): `venv/bin/python -B -m pipeline.run --text article.txt --out OUT` writes `OUT/document.umr.txt` and `OUT/result.json`.
- Service for the page: `serving/run_parser.sh`, then `POST /parse_document {"text": "..."}` on `127.0.0.1:8101`.
- Train on Kaggle: `venv/bin/python training/kaggle/build_package.py`, create datasets from the zips, run a notebook (see `training/kaggle/README.md`).
- Rebuild a training set: `venv/bin/python -B dataset/code/doclevel/build_doc_training.py` (defaults reproduce `trainsets/doclevel` byte for byte).

## 7. Where things are

| path | what |
|---|---|
| `dataset/` | corpus, guidelines, quality-control code, the data (`frozen_40_v0`, `v1`, `doclevel`) |
| `trainsets/` | the data the trainers read |
| `training/` | `umr_training/` (library), `sentence_parser/`, `doclevel/`, `kaggle/`, `tests/` |
| `models/` | the two adapters, their metrics and README |
| `pipeline/` | text to the three layers (and the rule-based aligner) |
| `serving/` | local services; `models.json` says which model each slot uses |
| `platform/` | the graph editor web app (TypeScript monorepo) |
| `graph_editing/` | router and tools of graph-based editing |
| `evaluation/` | `tgf/` (our reference-free metric), `scoring/` (model scores and baselines), `shared_task/` (validator, ju:mætf, release data) |
| `propbank/`, `umr_data/`, `umr_curated/` | PropBank frames and retriever; the UMR release scripts (data not uploaded); the PropBank concept and role inventory (`inventory.jsonl`) |
| `docs/` | `RUN_PIPELINES.md`, `PATH_MAP.md`, `BASELINE_ANALYSIS.md`, `EXAMPLE_DOC_d0185.txt` |

We moved the things the final pipeline does not use (the BART baseline code and checkpoint, old runs, intermediate files of the dataset iterations) out of the repository. `docs/PATH_MAP.md` lists them.

## 8. What we used the UMR release for (and why it is not in the repository)
The English UMR release (`umr4nlp/umr-data`, CC BY-SA 4.0) is **not uploaded**; `umr_data/README.md` says how to download it again. We used it for four things: (1) the first model, the BART-large baseline trained on the clean release data; (2) generation 0 of the loop above: that baseline proposed the first graphs of our own documents, which rules, judge models and a structure gate then repaired; (3) calibrating and scoring the rule-based aligner against the release's human alignments; (4) evidence for our guidelines. Without it the pipeline still runs (it needs only `umr_curated/data/inventory.jsonl`, the PropBank concept and role inventory, which stays); the BART baseline checks, the aligner's own evaluation and `graph_editing`'s `load_gold` need it.

## 9. What is next
1. Read concrete document-level predictions against the labels: which "errors" are the model's and which are gaps in the labels.
2. Extend the dataset from 99 to about 490 documents with the same loop (section 2), after the metrics and the human-checked sample.
3. Modal links: use the sentence graphs' `:modal-strength` as the default and the model for exceptions; the model only reaches the baseline there.
4. Have a person review a sample of the labels (two readers), so the numbers mean correctness.
5. Early stopping and a lower learning rate for the document-level model.
6. Build the reference-free metrics of section 5 (modality tests and consistency first) and validate them against a small human-checked sample.
7. Decide how we publish the adapters (GitHub refuses files over 100 MB).
8. Review the `-00` senses (after the repository is stable). `dataset/data/v1/clean_docs.jsonl` has 362 `X-00` nodes; for 166 of them (107 distinct, e.g. `leave-00` x11, `found-00` x8, `lie-00` x7) the lemma does have frames in `umr_curated/data/inventory.jsonl`. Some are adjectives that should take no sense (rule C13), some need a real frame, some may stay. The cause is that `dataset/code/gate/check.py` accepts any `X-00` without checking the lemma, and the parser learned to write `-00` even when a frame exists (the pipeline demo wrote `found-00` for "founded"). Our plan is to make the gate flag `X-00` whose lemma has frames, review them, and retrain. We also still have to decide on one leftover `umr-unknown-00` in d0343-s025 and two `unit-unknown` (d0252-s014, d0358-s028). Counts from 2026-12-09.
9. Small consistency findings in the final data, which we found when `graph_editing` loaded all 99 documents (we checked them in the files and have changed nothing yet): two document-level chains name a node that the final graphs no longer have (`d0053`: same-event chain with `s12v`; `d0070`: coreference chain with `s8r`); and `:polarity` is written as a relation to a node (not as `-`) in `d0011-s010` (`:polarity (h / help-01 ...)`) and `d0343-s021` (`:polarity (m / maybe)`). A third case reported for `d0298-s029` we could not confirm in a quick check.
10. Run the editing experiment: the same edit requests through the graph and as a plain rewrite, counting the changes nobody asked for.
11. **On hold:** compare our graphs with the release gold (`evaluation/shared_task/compare_with_release.py` already prints them side by side). The release gold is human annotation, while ours is mostly model-proposed and then repaired, so a comparison needs a person to judge the differences, and a wider run (all 195 shared-task sentences) only measures distance, not who is right. We will resume after the reference-free metrics and the human-checked sample.

## 10. Licences
The source texts come from open datasets on the Hugging Face hub, each under the licence its dataset card states; `dataset/corpus/downloads/sources.json` records the licence of every source. Two of them are share-alike: English Wikipedia (CC BY-SA 3.0 and GFDL) and TinyStories (CDLA-Sharing-1.0), so anything that redistributes their text, including our graphs with their sentences, has to keep compatible terms. The UMR release (CC BY-SA 4.0) and the shared task's tools (`umrtools`) are not in this repository; follow their own licences when you download them. We have not chosen a licence for our own code yet.

---

## 11. The original proposal (start of the semester)

This is the plan we started from, kept for reference. The main change since: we use one UMR graph instead of a hybrid of AMR, UMR and external knowledge graphs. The constrained rewrite and the verification step are not built yet.

### Overview

Large Language Models excel at rewriting text but often fail to change _only_ what is requested, unintentionally altering facts, entities, or arguments. This project investigates whether maintaining an explicit structured semantic representation can serve as a "contract" specifying what an LLM is allowed to change and what it must preserve.

### Core research question

Can an explicit semantic representation help an LLM change exactly what the user requests while preserving everything else?

### Proposed methodology and plan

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

### Evaluation tasks

- Shortening or rephrasing passages while preserving meaning.
- Removing evidence while maintaining corresponding claims.
- Emphasizing selected information without altering factual content.
- Modifying specific claims while preserving unrelated information.
- Changing selected entities or relations without collateral semantic drift.
