# graph_editing: edit a document through its UMR graphs

This is our prototype of the editing layer of the project. Given one of our documents (the final UMR graph of
each sentence, its document-level links and its word alignments) and a user prompt, we decide **which edit tool the prompt calls for** and **which sentences and nodes the
tool acts on**. We can also run the node-level tools on a graph (`graph/graph_ops.py`) and patch the
text of a sentence at the words aligned to the edited node (`graph/span_edit.py`). We call no
language model unless asked to; the only models we use are the small local embedding model (bge-base) and spaCy.

## Layout
```
graph_editing/
  graph/      dataset.py (our documents: graphs + links + alignments, the default source), doc_graph.py
              (document, sentences, links, other loaders), alignment.py (the project's aligner),
              graph_ops.py (edit tools on a PENMAN string), span_edit.py (edit the text at an aligned span)
  routing/    tools.py (the registry below), router.py (prompt -> EditPlan), index.py and ground.py
              (find the sentences the prompt is about), tool_select.py (tool classifier), schema.py
  preview.py  the read-only preview of an edit (router + graph change + text change)
  cli/        suggest.py, explain.py, eval_tools.py, preview.py
  data/       tool_exemplars.jsonl, eval_prompts.jsonl (40 held-out prompts)
  prompts/    router.md (prompt of the optional LLM step)
  tests/      test_example_doc.py, test_router.py, fixtures/d0185.txt
```

## Run (from the repository root)
```
venv/bin/python -m graph_editing.cli.suggest "Replace Mousepox with smallpox everywhere" --doc d0025
venv/bin/python -m graph_editing.cli.suggest "Change the caterpillar into a butterfly" --doc d0185
venv/bin/python -m graph_editing.cli.preview "Replace Mousepox with smallpox" --doc d0025   # before/after, nothing applied
venv/bin/python -m graph_editing.cli.suggest --list           # the 99 documents, with their number of links
venv/bin/python -m graph_editing.cli.explain "JWHO don't provide abortions" --doc d0036   # why these sentences
venv/bin/python -m graph_editing.cli.eval_tools --retrieval hybrid                         # the 40 held-out prompts
venv/bin/python -m graph_editing.routing.tools                # prints the tool tables
```
For each request we print the tool (with alternatives and confidence), what the prompt is about in the
graph, the affected sentences with the evidence, the nodes where the tool can act, and the sentences
to keep verbatim. Install: `pip install -r graph_editing/requirements.txt` and
`python -m spacy download en_core_web_sm`; the embedding model `BAAI/bge-base-en-v1.5` must be in the
local Hugging Face cache (we run the code offline).

By default the commands read our final dataset: the sentences of `dataset/data/v1/clean_docs.jsonl`,
the links of `dataset/data/doclevel/<doc>.json` and the alignments computed by the rule-based aligner
(`pipeline/aligner.py`). The links are silver (model annotations that nobody has reviewed). The
embedding cache `graph_editing/.cache/` is generated on the first run and we do not version it.

## Preview (read-only)
`preview.py` answers "what would this prompt change?" on one of our documents without changing it:
the router (tool, sentences, nodes, the sentences reached through the document links), and for a
**name** change ("Replace Mousepox with smallpox") or a **number** change ("change 16 to 18") the edited
graph and the edited text of every affected sentence next to the originals. The text is patched only
at the words the sentence's alignment gives to the node, and is `null` when those words cannot be
found with certainty. For any other tool the preview lists the sites and says `needs_arguments`
(the planner that chooses the arguments is not built); the caller can send explicit `operations` to
preview a graph change. `"applied"` is always `false`.

It is served by `serving/editor/app.py` as `POST /preview` (port 8102):
```
request   {prompt, sentences: [{text, penman, id?, alignment?: {var: [first, last]}}],
           analysis?: {temporal, modal, coref, same_event | sameEvent},      # the document-level links
           operations?: [{tool, index, node, args}]}
response  {prompt, doc_id, applied: false, has_links, notes,
           edits: [{tool, confidence, request, alternatives, grounded, novel, notes,
                    targets: [{index, role: direct|linked|anchor, score, reasons, nodes}],
                    sites: [{index, var, concept}], preserve: [index],
                    preview_status: ready | no_match | needs_arguments, preview_note,
                    previews: [{index, sid, var, concept,
                                before: {graph, text}, after: {graph, text | null},
                                text_patch: {span: [first, last], old} | null,
                                report: {ok, notes}}]}],
           operation_previews: [{operation, index, sid, before, after: {graph, text: null}, report}]}
```
Variables must be unique across the document (`s2c`, `s3p`, ...), because the links name nodes by variable.

## Tests
```
venv/bin/python -m pytest graph_editing/tests                      # all (about 1 min, loads the embedding model)
venv/bin/python -m pytest graph_editing/tests/test_example_doc.py  # one complete document, 2 s, no model
venv/bin/python -m pytest graph_editing/tests/test_preview.py      # the preview on documents with links and alignments
```
`tests/fixtures/d0185.txt` is one complete document (14 sentences) with sentence graphs, word
alignments and document-level links, in the layout written by `dataset/code/doclevel/export_umr.py`.
It is **silver**: the graphs pass the structure gate but nobody has reviewed them, and the links are model
annotations. `test_example_doc.py` checks that the dataset loader returns exactly this document (same
graphs, alignments and links); that a node edit changes one sentence and keeps every link valid; that
the router reaches the other sentences through the coreference link (and does not without it); and
that a text edit changes only the words the sentence's alignment gives to the node. `test_router.py`
runs on all 99 documents of the dataset (2,271 sentences): registry and README in sync, every graph
operation on every sentence gives a valid graph, every document has links that point at existing
nodes, retrieval, grounding, and the held-out prompts.

## Tools
`routing/tools.py` is the registry. "executable" = implemented in `graph/graph_ops.py`; "composite" =
expands into other tools; "planned" = recognised by the router, not implemented.

| tool | level | what it does | status |
|---|---|---|---|
| `add_subgraph` | node | Attach new content (a modifier, detail, argument or clause) under an existing node. | executable |
| `remove_subgraph` | node | Delete a part of a sentence: a node with everything hanging below it. | executable |
| `replace_subgraph` | node | Replace a whole part of a sentence (a node and its subtree) by different content, keeping its role. | executable |
| `change_frame` | node | Change the event/relation of a node (the verb or predicate, e.g. kill -> murder) keeping its participants. | executable |
| `change_concept` | node | Change what a thing is (a noun concept), e.g. dog -> cat, disease -> illness. | executable |
| `change_name` | node | Rename a named entity (person, place, organisation). | executable |
| `set_quantity` | node | Change a number, amount, date or measure. | executable |
| `set_polarity` | node | Negate an event or state, or make a negated one affirmative. | executable |
| `set_aspect` | node | Change when/how an event happens: past or future, completed, ongoing, habitual, state. | executable |
| `set_modality` | node | Change how certain the text is about an event: fact, probable, possible, hedged, denied. | planned |
| `set_person_number` | node | Change grammatical person or number of a participant: I/you/he/they, singular/plural. | executable |
| `change_role` | node | Change which role a participant plays (who does what to whom), including swapping subject and object or active/passive. | executable |
| `restyle_text` | sentence | Change tone, register or wording (formal, casual, friendly, simpler, polished) WITHOUT changing the meaning. | planned |
| `reframe_focus` | sentence | Change emphasis: what is stressed, comes first, or stands out, WITHOUT changing the facts. | planned |
| `split_sentence` | sentence | Break one long sentence into two or more. | planned |
| `insert_sentence` | document | Write a new sentence at a given place in the document. | planned |
| `delete_sentence` | document | Remove a whole sentence from the document. | planned |
| `merge_sentences` | document | Join two or more sentences into one. | planned |
| `reorder_sentences` | document | Move sentences or parts of the text to a different position. | planned |
| `resize_document` | document | Make the whole text shorter (summarise) or longer (elaborate). | composite |
| `assert_claim` | document | The user states what should be true; find the sentences that say otherwise or nothing and bring them in line. | composite |
| `clarify` | document | No identifiable change: ask the user what they want. | planned |

## What we measured, and the limits
- **Tool selection**: 34/40 first choice, 39/40 within the top 3, on 40 held-out prompts
  (`cli/eval_tools.py`, hybrid retrieval). The project's assistant wrote the prompts and all labels
  (2 of the 40 come from the user), so the number is indicative only; with n = 40, 1-2 prompts are noise.
- **Sentence retrieval** on the 36 prompts with expected sentences, on our final dataset with links:
  recall 0.78, precision 0.65, the best-ranked sentence is an expected one in 27 of 36. Precision is
  lower than on the graphs-only export used before (recall 0.74, precision 0.76) because our router now
  also returns the sentences reached through coreference links, which the labels do not list. We
  wrote the labels on that older export; 2 of their 60 sentence references point to sentences the
  final dataset no longer has (they are ignored), and we reworded some sentences when we cleaned the dataset.
- **Graph operations**: every applicable node of the 2,271 sentences (56,693 operations), for each
  executable tool, gives a valid PENMAN graph (`test_graph_ops_on_every_real_sentence`). This checks
  well-formedness, not that the graph is a good UMR graph: the structure gate
  (`dataset/code/gate/check.py`) is not wired in. Running it on the final graphs found one bug, which we fixed: `set_attribute` treated `:polarity` as an attribute even when it is a relation to a node
  (3 graphs, "couldn't help but feel...").
- **LLM stages** (a closed yes/no filter and a tool choice through Ollama) exist but we leave them off by
  default: with qwen2.5 1.5b and 7b they measured no better than retrieval alone.
- **Document links** are silver. 2 of the 18,842 links name a node that the final graphs no longer have
  (d0053, d0070: the graph was edited after the annotation); our loader drops them and keeps them in
  `DocGraph.dropped_links`. Gold links exist only in the 7 documents of the UMR release, which
  `DocGraph.load_gold` loads. The release data is **not in the repository**: `load_gold` raises a
  `FileNotFoundError` that points to `umr_data/README.md` (how to download it) when
  `umr_curated/data/documents_gold.jsonl` is missing, and the test that reads it is skipped.
- **Preview**: only name and number changes get an edited text; the other tools get no preview unless
  explicit `operations` are sent (graph only). The old and new values are read from the prompt by
  syntax, so unusual phrasings can come back as `needs_arguments`.
- **Not built**: the planner (fill the tool's arguments), text regeneration beyond the span patch,
  re-parse and Smatch check, merge and history. We have not run the decisive experiment of the project (the same small
  model with graph-routed edits against a plain full-text rewrite, measuring collateral change).
- We never tested: several requests in one prompt, long documents, other languages.
