# graph_editing: edit a document through its UMR graphs (state on 2026-11-23)

Goal: given a document (sentence graphs from our parser) and a user prompt, decide **which graph tools the request needs** and **which sentences and nodes they act on**; then run the tools on the graph, regenerate only what changed, merge, and iterate. The project rules in `../CLAUDE.md` apply here (single seed, honest numbers, LLM keys only from environment variables, a dry run is the default, ask for a dollar cap before any Azure call).

**Constraint: everything runs on small local models (Qwen-class).** The end goal is to make small LLMs write better, so every model-driven step must work with a 1.5-9B model. Design rules: code retrieves and verifies, the model only makes short closed choices; line formats instead of JSON; invalid answers fall back to the deterministic result; one atomic edit per call; the evaluation compares the same small model with and without the graph pipeline. Azure/GLM only offline, never in the editing loop.

## The loop

```
text --parse--> sentence graphs (+ document links, when annotated)
                      |
prompt --ROUTER--> requests -> TOOLS ranked by meaning -> target sentences (index) -> nodes where each tool can act -> EditPlan
                      |
          PLANNER      fill the tool's parameters (which node, which new frame/name/value/subgraph)             [not built]
          EXECUTE      graph_ops.py: the node-level tools as penman operations; result re-parsed and checked     [built for the 11 `executable` tools; `set_quantity`, `set_aspect`, `set_person_number` are `set_attribute` calls, only 7 tools are exercised by the tests]
          VERIFY       structure gate (`datasetGeneration/pipeline/5_standardize/check.py`), the tool did what it promises  [not wired]
          REGENERATE   text for the touched sentences only, from the edited subgraph (+ frozen interface nodes)  [not built]
          RE-PARSE     parse the new text, Smatch against the edited graph (the parser is at ~0.5: calibrate first)  [not built]
          MERGE        untouched sentences stay verbatim; update links; report stale sentences                    [not built]
          ITERATE      merged document is the input of the next prompt; history, undo                             [not built]
```

## Try it
Each text (document) lives in its own file, `data/docs/<doc>.txt` (made from the export by `split_docs.py`; `--list` shows them). **`--doc` chooses which text runs** (the index, the embeddings and the grounding vocabulary are built from that text only).
```
venv/bin/python graph_editing/suggest.py --list
venv/bin/python graph_editing/suggest.py "Replace Mousepox with smallpox everywhere" --doc d0025
venv/bin/python graph_editing/suggest.py --doc d0036                      # interactive (models loaded once)
venv/bin/python graph_editing/suggest.py "..." --doc d0025 --retrieval lexical   # how sentences are found: lexical | grounded | hybrid (default) | dense | learned (opt-in)
venv/bin/python graph_editing/suggest.py "..." --all                      # every text in one index, the document is inferred from the prompt
venv/bin/python graph_editing/suggest.py "..." --doc d0025 --llm qwen2.5:1.5b --llm-stages filter   # light LLM stages (Ollama; opt-in, they measured WORSE: see "LLM stages" below)
venv/bin/python graph_editing/eval_tools.py --retrieval all               # held-out prompts: the three retrieval modes side by side
venv/bin/python graph_editing/test_router.py
```
Output per request: the best tool (+ alternatives, confidence), **what the prompt talks about** (entities/frames grounded in the graph, and NEW words that are not in the text), the affected sentences with the evidence, the nodes where the tool can act, the sentences to preserve verbatim. Nothing is edited and no LLM is called unless `--llm`.

## The tool library (`tools.py`)
The router does not classify prompts into "edit types". An edit is made of a small set of **tools**; each declares where it can act on a graph (`applies`), how its target sentences are chosen (`select`) and what it does to the text. Composite tools (`resize_document`, `assert_claim`) are not primitives: they expand into primitives in the planner, but the router still needs to recognise the intent.

| tool | level | effect | what it does | applies to | select | status |
|---|---|---|---|---|---|---|
| `add_subgraph` | node | graph | Attach new content (a modifier, detail, argument or clause) under an existing node. | any concept node | best | executable (graph_ops) |
| `remove_subgraph` | node | graph | Delete a part of a sentence: a node with everything hanging below it. | non-root node | best | executable (graph_ops) |
| `replace_subgraph` | node | graph | Replace a whole part of a sentence (a node and its subtree) by different content, keeping its role. | non-root node | best | executable (graph_ops) |
| `change_frame` | node | graph | Change the event/relation of a node (the verb or predicate, e.g. kill -> murder) keeping its participants. | frame nodes (`-01`) | all | executable (graph_ops) |
| `change_concept` | node | graph | Change what a thing is (a noun concept), e.g. dog -> cat, disease -> illness. | non-frame concepts | all | executable (graph_ops) |
| `change_name` | node | graph | Rename a named entity (person, place, organisation). | nodes with `:name` | all | executable (graph_ops) |
| `set_quantity` | node | graph | Change a number, amount, date or measure. | nodes with `:quant`/`:value`/date attrs | all | executable (graph_ops) |
| `set_polarity` | node | graph | Negate an event or state, or make a negated one affirmative. | frame nodes | best | executable (graph_ops) |
| `set_aspect` | node | graph | Change when/how an event happens: past or future, completed, ongoing, habitual, state. | frame nodes | best_or_doc | executable (graph_ops) |
| `set_modality` | node | graph | Change how certain the text is about an event: fact, probable, possible, hedged, denied. | frame nodes | best | planned |
| `set_person_number` | node | graph | Change grammatical person or number of a participant: I/you/he/they, singular/plural. | nodes with `:refer-person`/`:refer-number` | best_or_doc | executable (graph_ops) |
| `change_role` | node | graph | Change which role a participant plays (who does what to whom), including swapping subject and object or active/passive. | non-root node (its incoming edge) | best | executable (graph_ops) |
| `restyle_text` | sentence | text | Change tone, register or wording (formal, casual, friendly, simpler, polished) WITHOUT changing the meaning. | - | best_or_doc | planned |
| `reframe_focus` | sentence | text | Change emphasis: what is stressed, comes first, or stands out, WITHOUT changing the facts. | - | best | planned |
| `split_sentence` | sentence | doc | Break one long sentence into two or more. | - | best | planned |
| `insert_sentence` | document | doc | Write a new sentence at a given place in the document. | - | best | planned |
| `delete_sentence` | document | doc | Remove a whole sentence from the document. | - | best | planned |
| `merge_sentences` | document | doc | Join two or more sentences into one. | - | best | planned |
| `reorder_sentences` | document | doc | Move sentences or parts of the text to a different position. | - | best | planned |
| `resize_document` | document | doc | Make the whole text shorter (summarise) or longer (elaborate). | - | doc | composite |
| `assert_claim` | document | graph | The user states what should be true; find the sentences that say otherwise or nothing and bring them in line. | - | best | composite |
| `clarify` | document | doc | No identifiable change: ask the user what they want. | - | best | planned |

- `effect`: `graph` = the sentence graph changes and its text is regenerated from it; `text` = the graph must stay IDENTICAL (tone/wording/emphasis), the check is re-parse and compare; `doc` = sentences are added, removed, moved or joined.
- `select`: `all` = every sentence that mentions the matched entity/number; `best` = the best matches; `best_or_doc` = best match, else the whole document ("make it first person", "put it in the past tense"); `doc` = the whole document.
- **Tone is not in UMR**: `restyle_text` and `reframe_focus` leave the graph unchanged. Their verification (re-parse: did the meaning drift?) is where the graph earns its keep for "change only what was asked".
- `set_modality` has no sentence-level graph representation (UMR modality lives in the document layer, which we do not have yet): it is identified but not executable.
- `tools_at(sentence, var)` answers the reverse question: which tools can act on this node, independent of any prompt.

## The pipeline around the tools: supporting tools and chains (including growth)
An edit is not one tool call: it is a **chain**. The planner's output (and the training samples' "trace") is the ordered list of calls. Stages: LOCATE (which part is involved) -> PLAN (which tools, which arguments) -> CREATE (new material: write the sentence first, then its graph; align nodes to words) -> LINK (tune the new graph against the rest of the document) -> VERIFY -> COMMIT (stable ids, versions, incremental index). Status counts: 5 built, 4 partial, 13 planned.

| stage | tool | what it does | takes -> gives | status | where |
|---|---|---|---|---|---|
| LOCATE | `ground_prompt` | Read the prompt for entities, frames, dates, facts, old/new values, new material. | prompt + document -> groundings, novel words | built | ground.py |
| LOCATE | `find_sentences` | Rank the sentences the request is about (graph evidence + similarity). | groundings + document -> sentences with scores and matched nodes | built | router.score_sentences |
| LOCATE | `follow_links` | From the targets, reach the sentences linked by coreference / temporal / modal links. | targets + links -> linked sentences | partial | doc_graph.py (needs document-level links) |
| LOCATE | `find_anchor` | Where does new text go: after which sentence, in which section. | prompt + document -> anchor position | partial | router.positional_targets (only explicit positions) |
| PLAN | `select_tools` | Choose the edit tool(s) the request calls for; split compound requests. | prompt -> tool names + confidence | built | tool_select.py, router.py |
| PLAN | `fill_params` | Fill the tool's arguments: which node, the old/new value, what new content to bring. | tool + sites + prompt -> arguments | planned | planner (small LLM), old/new already in ground.py |
| CREATE | `draft_content` | Turn what the user wants to add (their words, notes, or an elaboration) into the sentence(s) to write. | request + context sentences -> new sentence text | planned | light LLM |
| CREATE | `parse_text` | Parse new or regenerated text into a sentence graph. | sentence text -> sentence graph | built | annotation/annotate_docs.py (BART parser) |
| CREATE | `align_nodes` | Align each graph node to the words that realize it (UMR alignment: `node: first-last` over the sentence's words, 0-0 for abstract nodes). Sparse: ~80% of nodes, 93% single words, ~55% of the words. | sentence text + graph -> node -> word span | planned | UMR gold has it for 468 sentences (umr_data, 1.5%); our graphs and the parser have none: needs an aligner, measurable on those 468 |
| CREATE | `rewrite_span` | Rewrite ONLY the words aligned to the changed nodes and keep every other word verbatim (falls back to write_sentence when the node has no words). | edited graph + spans + text -> patched sentence text | planned | light LLM; needs align_nodes |
| CREATE | `write_sentence` | Regenerate the text of an edited graph, constrained to it and to its neighbours. | edited graph + neighbours -> sentence text | planned | light LLM |
| LINK | `align_entities` | Reuse the document's existing entities in the new graph (same names, coreference) instead of duplicating them. | new graph + document graphs -> graph with shared entities + coref links | planned | needs entity index (index.entities) + coref |
| LINK | `rename_variables` | Rename the new graph's variables so they do not clash with the document's. | new graph + document -> graph | built | graph_ops.add_subgraph |
| LINK | `set_doc_links` | Add temporal / modal / coreference links between the new sentence and the others. | new graph + document -> links | planned | needs the link predictor |
| LINK | `check_redundancy` | Is the information to add already in the document? | new facts + fact index -> present / absent | partial | index.facts (frame + participants match) |
| LINK | `check_conflict` | Does the new content contradict an existing fact? | new facts + fact index -> conflicting sentences | planned | index.facts + polarity/values |
| VERIFY | `check_structure` | The sentence graph follows our structure contract. | graph -> pass / errors | partial | datasetGeneration/pipeline/5_standardize/check.py (not wired in) |
| VERIFY | `check_preserved` | Every sentence that had to stay is unchanged (text and graph). | document before/after + preserve set -> pass / changed ids | planned | trivial given stable ids |
| VERIFY | `check_realization` | The new text says what the edited graph says: re-parse and compare (Smatch). | new text + edited graph -> score | planned | parser + smatch (parser is ~0.5 Smatch: calibrate) |
| COMMIT | `update_index` | Add / remove / replace a sentence in the index (frames, entities, dates, facts, embedding, vocabulary). | sentence change -> updated index | planned | index.py is built once today |
| COMMIT | `commit_state` | New document version with stable sentence ids and history. | edit result -> versioned document | planned |  |
| COMMIT | `undo` | Return to the previous version. | version -> document | planned |  |

Chains (`tools.chain_for(tool)` gives the full list; `<tool>` is the edit tool itself):

| edit tool(s) | chain |
|---|---|
| `add_subgraph`, `replace_subgraph`, `change_frame`, `change_concept`, `change_name`, `set_quantity`, `set_polarity`, `set_aspect`, `set_modality`, `set_person_number`, `change_role`, `split_sentence`, `merge_sentences` | `select_tools` -> `ground_prompt` -> `find_sentences` -> `follow_links` -> `fill_params` -> `align_nodes` -> `<tool>` -> `rewrite_span` -> `parse_text` -> `check_realization` -> `check_structure` -> `check_preserved` -> `update_index` -> `commit_state` |
| `remove_subgraph`, `delete_sentence` | `select_tools` -> `ground_prompt` -> `find_sentences` -> `follow_links` -> `fill_params` -> `<tool>` -> `check_structure` -> `check_preserved` -> `update_index` -> `commit_state` |
| `restyle_text`, `reframe_focus` | `select_tools` -> `ground_prompt` -> `find_sentences` -> `write_sentence` -> `parse_text` -> `check_realization` -> `check_preserved` -> `commit_state` |
| `insert_sentence`, `resize_document` | `select_tools` -> `ground_prompt` -> `find_sentences` -> `find_anchor` -> `fill_params` -> `check_redundancy` -> `check_conflict` -> `draft_content` -> `parse_text` -> `align_nodes` -> `align_entities` -> `rename_variables` -> `set_doc_links` -> `check_structure` -> `check_preserved` -> `update_index` -> `commit_state` |
| `reorder_sentences` | `select_tools` -> `ground_prompt` -> `find_sentences` -> `follow_links` -> `fill_params` -> `<tool>` -> `check_preserved` -> `update_index` -> `commit_state` |
| `assert_claim` | `select_tools` -> `ground_prompt` -> `find_sentences` -> `follow_links` -> `check_conflict` -> `fill_params` -> `<primitive tools>` -> `write_sentence` -> `parse_text` -> `check_realization` -> `check_structure` -> `check_preserved` -> `update_index` -> `commit_state` |
| `clarify` | `select_tools` -> `ground_prompt` |

Growth ("make the text bigger") uses the `insert` chain: locate the anchor and the entities the new content talks about, check the information is not already there and does not contradict anything, write the new sentence, parse it, align its nodes to its words, **reuse the document's existing entities** (`align_entities`: no duplicate "the clinic"), add the links, verify that everything else is unchanged, update the index incrementally and commit a new version. The unbuilt parts that growth needs first: stable sentence ids (positions shift on insert), `update_index` (the index is built once today), `align_entities` and `set_doc_links` (need coreference).

**Alignment (`align_nodes`, `rewrite_span`).** UMR annotates, next to each sentence graph, an alignment `node: first-last` over the sentence's words (`0-0` = no words: abstract nodes such as `publication-91`, `and`, `name`). Measured on the 468 gold sentences that carry it (`umr_data/data/english`, 4,177 nodes): 80% of the nodes are aligned, 93% of the spans are a single word, and only **55% of a sentence's words belong to any node**, so the alignment is sparse and is not a copy of the sentence: the other 45% of the words are exactly what the graph does not say. It is needed for the editing the project is about: with it an edit rewrites only the words of the edited node (`rewrite_span`) and keeps every other word verbatim, which is the strongest form of "change only what was asked" and also lets the verifier compare spans. It is not needed for the search (a literal check against the sentence text gives most of the surface-form benefit). Gap: only 1.5% of the UMR sentences have it, all gold; our silver graphs and the parser have none, so an aligner has to be built and can be MEASURED against those 468 sentences (node-level span accuracy).

## How tools are identified (no keyword rules)
1. The prompt is split into requests (sentence boundaries, "and then / and also"; abbreviations like "Dr." protected).
2. Each request is embedded (bge-base) and a logistic regression trained on ~210 example phrasings of the tools (`data/tool_exemplars.jsonl`) gives a probability per tool.
3. For the top 5 tools the router finds the target sentences (below) and checks on the graph which matched nodes the tool can act on. A node tool that cannot act on what the prompt is about is demoted (x0.85), so "change the verb" does not pick a tool that needs a number node.
4. Confidence = probability margin between the best and the runner-up (>= 0.16 = full). Below 0.5 the router says so, and if a local LLM is configured it chooses among the top 4 tools + `clarify` (line format `tool | sentences | request`). The LLM path has only been tested with fake answers.
5. **Retrieval ignores operation words**: words that describe the tool (its description, and words recurring in its examples: "person" for `set_person_number`) are dropped from the retrieval query, otherwise "make it first person" matches every `person` node.

## How sentences are found: grounding (`ground.py`, `index.py`, `router.py`)
The prompt is first read for **what it is about**: entities, frames, dates and facts. They are tied to the graph, and the sentences that contain them are ranked.
1. **Analyse the prompt** with spaCy (POS, lemmas, dependency parse). The instruction verb itself ("say", "make", "remove": a root verb with no subject) is dropped by syntax, not by a word list; words that describe the tool ("first person") are dropped too.
2. **Entities, frames, concepts**: exact (same normalised lemma / name tokens) = 1.0; embedding similarity from 0.80 (died~die, illness~disease, dehydration~dehydrate; a word that already matches also gets neighbours above 0.85: `abortions` ~ `abort`); part-of-speech aware (the noun "measures" does not match a sentence where `measure` is a verb). **Names are matched whole, as part of a longer name ("Mississippi" in "Jackson Mississippi", weight 0.6) and as the inside of one ("Supreme Court" in "Supreme Court of United States", 0.9).**
3. **Dates**: `date-entity` nodes of the graphs are indexed as normalised dates (`('ymd', 2022, 7, 6)`, `('ym', 2017, 3)`, `('y', 2022)`, `('m', 7)`). A prompt date ("July 6, 2022", "March 2017", "2022", "in March") matches the components it specifies (more specific = higher), instead of being a loose number.
4. **Facts: who did what to whom.** Every event node of a graph is indexed with its participants (`provide(ARG0={JWHO}, ARG1={abort, service, ...})`, labels from the participant and what hangs below it, coordination followed). The prompt's predicate-argument structure (from the dependency parse: "JWHO does not provide abortions" = provide(JWHO, abortion)) is matched against them, with a bonus when the role agrees (JWHO as subject). This tells the sentence where JWHO provides abortions from the one where someone provides support *for* JWHO. Only produced when at least one participant matches.
5. **Old vs new values, from the syntax** ("2022 should be 2021", "replace X with Y", "X instead of Y", "X not Y", "called Y"): the replacement value is not evidence of where to edit (weight x0.15), the replaced one is. So "2022 should be 2021" targets the 2022 sentences only.
6. **Text evidence**: a content word found in the sentence text counts too (weight 1.0 vs 3.0 entity / 2.0 frame / 1.5 concept / 5.0 fact), because graphs are imperfect.
7. **New material**: candidates that ground nowhere (`xray`, `smallpox`) are reported as NEW, for the planner.
8. **Sentence score** = sum of weight x score x idf, normalised, + 1.0 x similarity of the whole prompt with the sentence (`hybrid`; the weight is a compromise between the two test sets below); keep sentences >= 75% of the best (60% for tools that edit every mention); tools that rename an entity or change a number take EVERY sentence that mentions it. Positional references are read structurally ("first and second sentences", "sentences 6 and 7", "at the end").
9. **Linked sentences** (only if the document has links): entity tools follow `same-entity` coref; event tools follow `same-event` coref and temporal/modal links.

**Graph repair (`repair.py`)**: parser mistakes that contradict the sentence's own text are repaired when the graphs are loaded (files are never modified; every change is logged on the sentence and listed by `python repair.py`). Today: acronym names mangled by the parser, 2 cases in the 480 sentences (`Japan WHO` -> `JWHO`, `American College of Obstetricians Gynecologists` -> `ACOG`). I measured the rest: only 19 of 412 names do not occur verbatim in their sentence and nearly all are legitimate normalisations (`Ukraine` for "Ukrainian", a dropped "the"), so they are left alone. Other graph errors (a noun read as a verb frame: "abortions" -> `abort-01`; "birth control" -> `bear-01`/`control-01`) are not repaired; they are bridged by the semantic/text matching above.

`index.py` holds the lookups (built in ~0.15 s for 480 sentences): `frames`/`frame_lemma`/`concept_lemma`, `entities`, `dates`, `facts`/`facts_by_frame`, `post[name|concept|number|word]` and one bge vector per sentence card.

## Files
| file | what |
|---|---|
| `suggest.py` | runnable: prompt -> tools + affected sentences and nodes (one-shot or interactive, `--json`, `--llm`) |
| `tools.py` | the tool registry (table above), `applicable_nodes`, `tools_at` |
| `graph_ops.py` | executable node-level tools on a PENMAN string: `add_subgraph`, `remove_subgraph`, `replace_subgraph`, `change_concept` (also `change_frame`), `change_name`, `set_attribute` (polarity, aspect, quantity, person, number), `change_role`; each returns (new graph, report), refuses bad requests, re-validates the result |
| `tool_select.py` | semantic tool ranking, operation-word extraction, clause splitter, `ollama_llm` backend |
| `router.py` | `route(doc, prompt, llm=None, index=None) -> EditPlan` |
| `ground.py` | `Grounder`: prompt analysis (spaCy), grounding of entities/frames/dates/facts in the graphs, old/new values, sentence scoring |
| `eval_synthetic.py` | retrieval statistics on the model-written requests (table above) |
| `gen_train_prompts.py`, `gen_graph_prompts.py`, `learned_rank.py` | training data (single-target requests written by a local model; multi-target requests derived from the graphs) and the learned ranker; `data/train/{prompts,graph_prompts}.jsonl`, `ranker.pkl`, `ranker.json` (opt-in, see above) |
| `repair.py` | repairs parser mistakes that contradict the sentence text (acronym names); `python repair.py` lists them |
| `index.py` | `GraphIndex`: lookups (frames, entities, concepts, dates, facts, numbers, words) + lexical/dense search |
| `split_docs.py` | splits the export into one file per text: `data/docs/<doc>.txt` |
| `doc_graph.py` | `DocGraph` / `Sentence` (penman, no-op model so `:ARG1-of` keeps its direction), loaders (`from_export_txt`, `load_gold`), document links from the gold `doc_annotation` |
| `schema.py` | `Site`, `Target`, `Edit`, `EditPlan` |
| `data/tool_exemplars.jsonl` | the example phrasings per tool (written by the assistant): a training library, NOT tests |
| `data/docs/` | the texts, one file each (graphs in PENMAN + sentence text) |
| `data/eval_prompts.jsonl` | 40 held-out prompts with the acceptable tools and, for 36, the expected sentences (2 prompts written by the user; all other prompts and ALL labels by the assistant) |
| `eval_tools.py`, `test_router.py` | accuracy script; tests |
| `prompts/router.md` | the short prompt for the optional LLM step |
| `.cache/` | embeddings (regenerated if the graphs or examples change; safe to delete) |

Needs `scikit-learn`, `spacy` + `en_core_web_sm`, `sentence-transformers` (all already in `venv`; not in `requirements.txt`).

## Retrieval on requests written by the local model (`eval_synthetic.py`) vs on my prompts: two different tasks
`venv/bin/python graph_editing/eval_synthetic.py` ranks ALL sentences of the document for each of the 675 requests that the local model wrote (18 documents, one known target sentence each; the learned mode uses leave-documents-out predictions so it never scores a document it trained on; the other modes are untrained). Run with the final settings:

| mode | top-1 | top-3 | top-5 | MRR | set contains the target | mean set size | precision |
|---|---|---|---|---|---|---|---|
| lexical (word matching) | 0.812 | 0.917 | 0.942 | 0.871 | 0.892 | 1.5 | 0.778 |
| grounded (entities, frames, dates, facts) | 0.773 | 0.916 | 0.954 | 0.851 | 0.840 | 1.4 | 0.745 |
| hybrid (default) | 0.828 | 0.936 | 0.963 | 0.886 | 0.893 | 1.5 | 0.778 |
| similarity alone | 0.850 | 0.939 | 0.960 | 0.899 | 0.905 | 1.4 | 0.824 |
| learned (leave-documents-out) | 0.861 | 0.942 | 0.961 | 0.906 | 0.889 | 1.1 | 0.861 |

By request style (top-1: lexical / grounded / hybrid / similarity / learned): delete or drop 0.93 / 0.88 / 0.91 / 0.97 / 0.98; shorten 0.95 / 0.90 / 0.95 / 0.98 / 0.97; plain claim 0.95 / 0.93 / 0.98 / 1.00 / 0.98; change tone 0.73 / 0.71 / 0.76 / 0.74 / 0.77; correct a fact 0.70 / 0.66 / 0.73 / 0.69 / 0.75; **add a detail 0.59 / 0.55 / 0.62 / 0.69 / 0.68** (n = 101-129 each). 22 of 675 requests (3%) ground to nothing in the graph.

**The two test sets disagree, and that is the finding.** On the model-written requests, which paraphrase ONE sentence, similarity alone beats my grounded scoring (0.85 vs 0.77 top-1) and word matching (0.81). On my 36 edit prompts, which name entities, numbers and claims and may touch several sentences, `hybrid` is best (29/36 first-correct, recall 0.77, precision 0.78) and similarity alone collapses (24/36, recall 0.46: it returns only 1-2 sentences). The two sets are two different tasks ("find the sentence that was described" vs "find everything the edit touches"); the real use is in between, and I do not have real prompts. Choices made with both sets in view: the similarity weight in `hybrid` went from 0.5 to 1.0 (sweep on both: on the paraphrase set top-1 rises 0.77 -> 0.86 as the weight goes 0 -> 4; on my prompts recall stays 0.77-0.78 and precision falls 0.80 -> 0.72; 1.0 keeps precision at 0.78). Gains are small (+1.3 top-1 on the paraphrase set, within noise on the 36). Limits of this test: the requests are written from the sentence text (similarity-friendly), one target each, not reviewed, "add a detail" requests are often ambiguous about which sentence they came from, and 125 of 675 hybrid errors (19%) are real misses (the target is not the first sentence; in 60 of them it is not even in the returned set).

## LLM stages (very light model): built, measured, NOT better, so opt-in
Two stages can call a local model through Ollama (`ollama_llm`; `qwen2.5:1.5b` is installed here, `ollama serve` must be running): **filter** (closed yes/no question per retrieved sentence, `router.llm_filter`; the model can only remove, an all-"no" answer is ignored, tools that take every mention are never filtered) and **tool** (choice among the classifier's top 4 tools when its confidence is < 0.5). Measured on the same 40 prompts / 36 labeled (my labels):

| setup | sentences recall / precision | first sentence is expected | tool top-1 |
|---|---|---|---|
| no model (retrieval + classifier) | 0.78 / 0.78 | 30/36 | 34/40 |
| filter, qwen2.5:1.5b, hard yes/no | 0.77 / 0.62 | 29/36 | 33/40 |
| tool stage, qwen2.5:1.5b | 0.74 / 0.79 | 29/36 | 32/40 |
| tool stage, qwen2.5:7b | 0.78 / 0.76 | 29/36 | 30/40 |

Offline on the 36 prompts with P(yes) read from the log-probabilities (Ollama exposes them) for every candidate: using P(yes) as a **score** combined with the retrieval score, or as a relative/absolute cutoff, never beats retrieval alone (best combination 0.76 / 0.78 vs 0.76 / 0.77) for 1.5B or for 7B; the model's first choice is an expected sentence in 12/24 prompts against 15/24 for retrieval. A listwise prompt (all candidates + the matched words, "answer with the numbers") is worse too: precision 0.43 (1.5B) and 0.57 (7B) against 0.72 without the model, on the 15 filterable prompts. So this is not just the size of the model: asked zero-shot "does this request need changing this sentence?", models of both sizes say yes to most on-topic sentences, while the labels (and, I think, the user) want the few that are the target.

What I would try before giving the LLM another chance at filtering: (1) fine-tune the light model on this exact task with automatically generated data (a sentence of a graph + a request synthesized from it = positive; its neighbours on the same topic = negatives); that is the project's own thread (improve small models) and needs no hand labels; (2) a small learned combiner over the signals we already compute (grounded score, fact match, date match, sentence similarity, position) trained on YOUR labeled prompts; (3) use the light model where it is strong (filling the tool's parameters, writing the new sentence), not as a relevance judge. All numbers here are indicative: n is 36 prompts and I wrote the labels.

## Learned ranker (`learned_rank.py`): built, measured, NOT better on real prompts, so opt-in
The hand weights of the scoring (entity 3.0, frame 2.0, similarity 0.5, cutoff 75%) are my choices, so I tried to learn them. `gen_train_prompts.py` had a local model (`qwen2.5` 7B through Ollama; no cost, not reviewed) write natural edit requests for each sentence of the 18 documents that are NOT the evaluation documents (806 requests in 7 styles; the "merge with another sentence" style is dropped because its target is ambiguous: 675 used); the answer is the sentence it was written for. `learned_rank.py` trains a gradient-boosting model on (request, sentence) pairs with the signals as separate features (evidence per kind, coverage of the prompt, rarity of the matched items, sentence similarity raw/normalised/rank, the old hand score, position, length). Retrieval mode: `--retrieval learned` (selection: probability >= 50% of the best, fixed in advance).

| ranking | synthetic requests, leave-documents-out (675) top-1 | my 40 held-out prompts: recall / precision | first sentence is expected |
|---|---|---|---|
| hand-weighted score | 0.76 | (grounded 0.78 / 0.80) | 30/36 |
| sentence similarity alone | 0.85 | - | - |
| similarity alone | 0.85 | 0.46 / 0.66 | 24/36 |
| learned (single-target training only) | 0.86 | 0.59 / 0.70 | 24/36 |
| learned (+ graph-derived multi-target training) | 0.87 | 0.58 / 0.74 | 27/36 |
| `hybrid` (current default) | - | 0.76 / 0.77 | 29/36 |

Reading: on its own kind of data the learned model is only 1 point better than similarity alone (so the lesson there is that similarity deserves more weight than I gave it), and on the prompts I wrote it is clearly worse: the synthetic requests have exactly one target and are paraphrases of the sentence, so the model learned "one sentence wins" and a similarity-heavy ranking, and it loses on entity-centric, multi-target and claim-style prompts.

**Second attempt: add multi-target requests derived from the graphs** (`gen_graph_prompts.py`: 187 requests "remove everything about X" in 8-10 casual forms, X an entity / real-word concept / number that occurs in 2-6 sentences, truth = every sentence whose graph contains it, exact, no model; the cutoff was then chosen by cross-validation on the training requests, 0.6, not on my prompts). Cross-validated by document, those requests are easy (top-1 0.98, set recall 0.89-0.92, precision 0.98) and the Qwen ones stay at top-1 0.87. On my 36 prompts it **improved but still does not beat `hybrid`**: first sentence expected 24 -> 27 of 36 (hybrid 29), precision 0.70 -> 0.74 (hybrid 0.78), recall 0.59 -> 0.58 (hybrid 0.77). Where recall is lost: for requests worded differently from the training templates (e.g. "replace Mississippi with Alabama") it returns one dominant sentence (1 of 8 expected). Writing more templates shaped like my own prompts would be tuning to the test, so I stopped; this is the distribution problem again, now shown by the one thing that changed.

**Changing the features, and what the ablation says.** The training data is only requests + their target sentences (`data/train/*.jsonl`); the 25 feature numbers are recomputed from them by `learned_rank.features()` every time, so improving a feature is: edit the code, then `venv/bin/python graph_editing/learned_rank.py train` (about 2 minutes; it prints leave-documents-out results, saves `ranker.pkl` together with the feature list and `ranker.json` with the cutoff; loading a ranker trained with a different feature list raises an error instead of silently mis-scoring). `learned_rank.py ablate` retrains with one feature group removed, leave-documents-out, on the TRAINING requests only (so features are never chosen on the 36 evaluation prompts):

| features removed | Qwen requests top-1 | graph multi-target F1 | pooled F1 |
|---|---|---|---|
| none | 0.867 | 0.941 | 0.892 |
| position, length | 0.868 | 0.944 | 0.887 |
| similarity (4 features) | **0.806** | 0.954 | 0.840 |
| old scores (hand, word-match) | 0.868 | 0.923 | 0.875 |
| fact evidence | 0.873 | 0.944 | 0.890 |
| text evidence | 0.858 | 0.943 | 0.887 |
| coverage, rarity | 0.867 | 0.942 | 0.884 |

(differences of ~0.005 are noise at 675 requests). Feature importance of the full model: the word-match score 0.71, then similarity z-score 0.08, then the strongest-item and coverage features 0.05 each; most of the 27 features are unused. Findings: position and length add nothing (and tie the model to document length), so they were removed (25 features now; same results on the 36 prompts: 27/36 first-correct, recall 0.59, precision 0.72); **fact evidence adds nothing here because the training requests never depend on who-did-what**, which is exactly why the ranker misses the `provide(JWHO, abortion)` sentence that the hand-weighted score finds. More feature engineering will not fix that: the data has to contain cases where the facts decide (sentences with the same words but different roles, with requests that say which). That is the next training-data change worth making: pairs of sentences that share the frame and participants in different roles (found in the graphs), plus requests that spell out the role (written by the local model from the fact structure).

**Does it generalize across request styles?** Leave-one-style-out on the 6 Qwen styles (train on five, test on the sixth; same 675 requests): weighted top-1 0.86, identical to leave-documents-out (0.86), and per style within 0.02 (e.g. "add a detail" 0.69 vs 0.70, "correct a fact" 0.75 vs 0.75), against 0.83 for `hybrid` and 0.85 for similarity alone. So it generalizes across phrasings of the SAME task. That is a weak test of diversity: all styles come from one generator and share the task (paraphrase of one sentence, one target). What failed (my 36 prompts) is a different task, not a different wording. Not tuned further (my evaluation prompts are the only real test and I did not fit to them). To make this route work: train on REAL prompts (yours) and include multi-target and whole-mention requests.

## Pilot of the writing-LLM samples (3 documents, 2026-11-24)
`TRAINING_BRIEF.md` + `make_llm_packets.py` gave a writing LLM three documents (`d0163`, `d0202`, `d0333`: encyclopedic, finance news, narrative; reviewed graphs) with their graphs; it wrote requests with targets, hard negatives and `ops` (the edit as operations on graph nodes). Result: 205 samples returned, **201 accepted** by `validate_training_samples.py` (98%): the 4 rejections were 3 `change_role` ops on the wrong node and 1 op outside its targets. Before that the first pass accepted 86%, but most rejections were MY mismatches (my validator required `sid` for document-level ops the brief told the LLM to write with `sids`/`after_sid`; my executor lacked `:year`/`:month`/`:day`), fixed; three unescaped-quote slips are repaired automatically. `eval_llm_samples.py` compares our search with the LLM's targets (177 samples with explicit targets; **the LLM's targets are model judgment, not ground truth**): hybrid recall 0.81 / precision 0.71 / first sentence is a target 0.80; similarity alone 0.79 / 0.77 / 0.80; word matching 0.76 / 0.66 / 0.75. Weakest: `positional` (recall 0.39), `insert_sentence` (precision 0.41; the LLM's target is the ANCHOR sentence, which our search does not model), `topic_wide` (recall 0.64: misses mentions such as the adjective "psychedelic"). I read 8 disagreements (`data/pilot/disagreements.jsonl` has all 95): in 6 the LLM's answer was better than ours (we over-return: sentences that already use the full name for a rename, an extra sentence in a reorder, a second rain sentence; we miss real mentions), 2 were a different question (insert anchor). The review found one bug of mine (a number edit also returned sentences matched only through an entity; fixed: value_change precision 0.77 -> 0.92). Next: hand-check ~20 samples to estimate label accuracy, then scale to the other 15 documents.

**Training the ranker on the pilot samples** (`data/train/llm_samples.jsonl` = the 201 accepted; the ranker before this is kept as `ranker_before_llm.pkl`). Two tests: (1) leave one pilot document out (every row of that document removed, old and new), test on its LLM samples (177 with explicit targets, n=62/62/53): hybrid recall 0.78 / precision 0.72 / first-sentence 0.79; learned trained on the old data only 0.73 / 0.77 / 0.79; learned trained on old + the LLM samples of the OTHER two documents 0.74 / 0.79 / 0.82: the LLM samples help a little (+3 first-sentence, +2 precision; within noise at this size), recall stays below hybrid. (2) Retrained on everything (1,039 requests, cutoff 0.5 by cross-validation), my 36 held-out prompts: learned recall 0.60 / precision 0.68 / first sentence 24 of 36, against hybrid 0.74 / 0.75 / 28 (hybrid read 29 earlier: one prompt flips between runs on near-ties); it did not improve on the single-target-only ranker (27/36, 0.59, 0.72). So on LLM-style requests the learned ranker is competitive with hybrid (better precision and first sentence, lower recall), and on my terse prompts it is still worse. A likely reason, consistent with the numbers but not proven: register. The pilot requests have a median of 13 words and only 12% are 8 words or fewer; my prompts have a median of 8 (52% at most 8 words). The brief now asks for at least half of the requests to be 8 words or fewer. Decision: `hybrid` stays the default, `learned` stays opt-in.

## Explaining the search and diagnosing its errors (`explain.py`, `diagnose_samples.py`)
The search is an inventory of the document's entities, frames and concepts (names, frame lemmas, concept lemmas, numbers, dates, facts) with the prompt's words matched against it (exact, then embedding similarity) and linked to graph nodes and sentences; hybrid adds one opaque term (whole-prompt similarity). To make every decision inspectable, `router.retrieval_trace()` returns the decision WITH its explanation and `score_sentences()` is computed from it (so the explanation cannot drift from the decision):
- `venv/bin/python graph_editing/explain.py "JWHO don't provide abortions" --doc d0036` prints (1) what each prompt word was grounded to (item, how it matched, similarity, old/new role) and the NEW words; (2) every candidate sentence with its score split into the contribution of each matched item (kind weight x similarity x rarity), the similarity term, and the rule that kept or dropped it (`final 77% of best >= 75%`); (3) **counterfactuals**: remove one piece of evidence and re-decide, listing which sentences it was decisive for. Example: the wrong sentence `s012` was kept at 77% on the entity word plus the top similarity, and removing either flips it.
- `venv/bin/python graph_editing/diagnose_samples.py` classifies every missed target and every extra sentence against the writing-LLM samples by cause. First run (177 samples, sets identical in 85): misses 38% no evidence reached the sentence, 27% graph evidence just under the cutoff, 18% words/similarity only, 17% weaker graph evidence; extras 54% frame/fact/concept evidence, 27% carried by whole-prompt similarity alone, 19% entity only.

What the diagnosis found and I fixed (all general fixes, no thresholds tuned): (1) **an evaluation flaw**: my per-category evaluation and the diagnosis called the retrieval directly and skipped the position rules, so "positional" looked like recall 0.39; through the real target selection it is 1.00 (`eval_llm_samples.py` and `diagnose_samples.py` now use `route_targets`); (2) acronyms: "P&G" now grounds to "Procter & Gamble" and "JWHO" to its long name (initials of multi-word names, only for upper-case prompt words); (3) hyphenated words also index their parts ("neo-fascist" finds "fascist"); (4) the part-of-speech check was meant for EXACT lemma matches ("measures" noun vs `measure` verb) but also rejected semantic ones ("investigations" ~ `investigate`): now exact only; (5) ordinals up to "twentieth" and "20th". Result on the LLM samples (hybrid, recall / precision / best sentence is a target): 0.82 / 0.71 / 0.80 -> **0.88 / 0.79 / 0.88**; sets identical to the LLM's in 104 of 177 (was 85); misses 60 -> 45, extras 151 -> 114. My 36 prompts: unchanged (28/36 first correct, recall 0.74, precision 0.76). Caveat: I diagnosed and fixed on the same 177 samples (general linguistic fixes, but this is not a held-out confirmation), and the LLM's targets are judgment. Selection rules do NOT help: cutting at the largest score gap, a minimum grounded share, or any ratio from 0.6 to 0.9 all give F1 0.71-0.73 on the LLM samples and 0.56-0.62 on mine (a flat recall/precision curve), so the remaining errors are about the evidence, not the threshold. Remaining causes: sentences with real graph evidence that the LLM does not consider affected (59% of extras; e.g. a rename should only touch the bare surname), targets just under the cutoff, paraphrases ("never expanded" ~ "one-man project"), and relational descriptions ("the short line right after he fills the car"). Next candidates: mention-level alignment (node -> the exact words in the sentence, to tell "Julius" from "Albin Julius"), relative-position cues, and a learned view of which evidence is essential.

## The data problem (important)
Document-level links exist only in the gold annotation (7 documents of `documents_gold.jsonl`, 249 sentences). None of our 20 export documents has them: the router then returns no `linked` targets and says so, so a deletion or negation cannot yet list the sentences that depend on it. The next real step for that is a **link predictor** (coref / temporal / modal between sentence graphs), LLM-annotated and labelled silver as in `CLAUDE.md`.

## What was and was not verified
- **Tool selection** (`eval_tools.py`, full router, 40 held-out prompts): top-1 **33/40 = 0.82** (34/40 with lexical retrieval), a correct tool among the top 3: 39/40. Caveats: n is tiny (+-0.08 is noise, so 33 vs 34 is nothing); I wrote the example library and 38 of 40 prompts, so styles overlap and the number flatters the classifier; several prompts accept 2-4 tools; the classifier choice, C and the confidence constants were read off this same set. Three confident answers were wrong (e.g. "hey can u drop the bit about hand washing" -> `clarify`).
- **Sentence mapping** (same 40 prompts, 36 with expected sentences; **the labels are mine**, read from the two documents; six "whole document" labels are debatable). Single-mode runs, `--retrieval ...`:

  | retrieval | recall | precision | best-ranked target is expected | specific-set prompts only (29): recall / precision / best-ranked |
  |---|---|---|---|---|
  | lexical (word matching, baseline) | 0.75 | 0.73 | 27/36 | 0.79 / 0.70 / 21 |
  | grounded (entities, frames, dates, facts, old/new) | 0.78 | 0.80 | 30/36 | 0.83 / 0.79 / 24 |
  | hybrid (grounded + prompt-sentence similarity, default) | 0.78 | 0.78 | 30/36 | 0.83 / 0.77 / 24 |

  Honest reading: the ranking is good (the best-ranked sentence is an expected one for 30 of 36), the improvement over word matching is real but **modest** and within noise at n=36 (grounding + facts + dates added about 5 points of precision and 3 of "best first" over the first grounding version, and fixed the individual cases below). Hand-checked fixes: "JWHO don't provide abortions" -> `s006` first (was lost behind sentences that merely contain the words); "2022 should be 2021" -> only the 2022 sentences; "use 'infect' instead of 'affect'" -> only the introduction; "replace Mississippi with Alabama" and "remove everything about the Supreme Court" -> every mention including the ones under a longer/different name. Remaining misses: **coreference** ("The clinic closed in 2023": the clinic IS the JWHO, the graph says `organization JWHO`, no document-level coref exists yet), ties among many sentences about the same entity broken by a descriptor the graph does not hold ("what the JWHO acronym stands for" -> 11 sentences, expected the "abbreviated JWHO" one), and labels that are really whole-document. The cutoff keeps everything within 75% of the best, so precision is limited when scores are close; the ranking itself is more reliable than the cutoff (top-1 is what a single-target tool needs).
  Run-to-run: results are identical across hash seeds when one mode runs alone, but inside a multi-mode run (`--retrieval all`) tool top-1 can read 33 instead of 34: a few prompts have near-tied tool probabilities that tiny floating-point differences decide.
- **Graph operations**: 11,565 operations (every applicable node of all 480 sentences, for 7 of the 11 executable tools) give valid graphs and the simple invariants hold. This verifies well-formed PENMAN, **not** a good UMR graph (the structure gate `check.py` is not wired in).
- **Retrieval on generated prompts** (56 prompts "Replace <name> with Foo", truth = scan of the same graphs for that exact name): recall 1.000, precision 0.915 (the extra sentences are mentions under a longer or partial name, e.g. `Jackson Mississippi`, which the strict truth does not count). Close to circular: it shows the index loses no mention (it found two real bugs: "Dr." punctuation, and "Mississippi's"), not that vague prompts work.
- The LLM stages were run for real with `qwen2.5:1.5b` and `qwen2.5` (7B) through Ollama: see "LLM stages" (worse than no model).
- Not tested: documents with links beyond a gold regression check, prompts with several requests, long documents, other languages.

## Plan (one step at a time, each measured before the next)
1. **A better evaluation set**: 100+ prompts YOU would type (paraphrases, vague references, compound requests), with acceptable tools and the sentences YOU consider affected (the current labels are mine); then the same numbers for the LLM-in-the-loop path (`eval_tools.py --llm qwen2.5:3b`).
2. **Planner** (small LLM): fill each tool's parameters from the prompt, validated by `graph_ops`; closed choices over the candidate sites. The old/new values are already read from the syntax (`Grounding.role`), the planner only has to use them.
3. **`assert_claim`**: parse the claim into a small graph, compare with the target sentence graphs, choose the primitive (negate / replace / add) from the graph difference.
4. **Wire the structure gate** (`check.py`) after every operation; frame-role compatibility from PropBank for `change_frame`.
5. **Regeneration** (graph -> text) for touched sentences only with the local small model (LoRA later, separate experiment); insertion: new graph anchored to existing entities; deletion: repair or flag sentences that referred to it.
6. **Re-parse check**: Smatch between the edited graph and the re-parsed new text; calibrate on unedited sentences first (the floor is the parser's own score against gold).
7. **Merge and iterate**: document state with history, stale-link report, undo. Link predictor for documents without annotation.
8. **The experiment that matters** (root README): the same small model with graph-routed edits vs a plain full-text rewrite, same prompts, measuring collateral change (sentences kept verbatim, facts preserved) and edit success; include a text-only router as ablation (the old demo did not isolate the graph).

## Open questions for the user
- Do you want the fine-tuning route for the light model (data generated from the graphs)?
- Prompts for the evaluation set: can you write or paste 50+ real ones?
