# graph_editing: edit a document through its UMR graphs

This is our prototype of the editing layer of the project. Given one of our documents (the final UMR graph of
each sentence, its document-level links and its word alignments) and a user prompt, we decide **which edit tool the prompt calls for** and **which sentences and nodes the
tool acts on**. We can also run the node-level tools on a graph (`graph/graph_ops.py`) and patch the
text of a sentence at the words aligned to the edited node (`graph/span_edit.py`). Models: the small local embedding model (bge-base), spaCy (syntax), GLiNER (entity spans) and one very small local
language model (Qwen3-1.7B, `writer.py`) that writes only the few words of an edit; the project's sentence parser is
used only to insert or re-read sentences, never in the interactive path.

## Editing pipeline

```
prompt ──► split into requests (spaCy syntax: coordinated verbs, sentence ends)
              │            one request each, the rest of the steps run per request
              ▼
          router: tool (classifier on bge embeddings) + sentences + nodes (graph retrieval, GLiNER, links)
              │
              ├─ a command (rename / number / negate / remove / replace) ──► the tool's planner
              │        graph_ops edits the graph ─► the aligned words are patched (rule, or the small model for a negation)
              │
              └─ a statement, or "add that <clause>" (spaCy: declarative, or a "that" clause) ──► addition.py
                       the small model writes the fact as one sentence
                       ├─ it names an entity of the document ─► kind "extend": the entity's sentence gets the words
                       └─ otherwise ─► kind "insert": a new sentence after the closest sentence in meaning
              ▼
          preview: graph_diff + text_patches + impact through the document links      (nothing is changed)
              ▼
          Apply (the platform keeps the state): /apply (edits and extend) or /insert (new sentence);
          changed texts come back in `reparse` and are parsed again; several inserts follow `insert_order`
```


What runs for one prompt on one document (graphs, alignments, document-level links), and what is built:

| step | what happens | status |
|---|---|---|
| 1 locate | the router picks the tool, the sentences and the nodes; the links add the sentences that only refer to the entity | built |
| 2 plan | the old and new value are read from the prompt (spaCy syntax, GLiNER entity spans); for a negation, the matched event | names, numbers and negation; other tools need explicit `operations` |
| 3 graph | `graph_ops` makes the edited graph and validates it | built, 11 tools |
| 4 text | name and number: the words aligned to the node are replaced (rule). Negation: a very small local model (Qwen3, 0.6B or 1.7B) writes the new words of the event only (its verb and the two words before it); the rest of the sentence is copied. Removing a detail: the words aligned to the removed nodes are deleted (rule). | built; tense and other tools not wired |
| 5 impact | the links give what else the edit touches: the other mentions in the coreference chain, the same event, the temporal order (also what a removal breaks), the events whose modality depends on the changed one, the modal link that must follow a negation | built (`impact.py`) |
| 6 verify | fast: spaCy checks the negation in milliseconds (`verified`). Strict: the sentence parser reads the new text back (seconds, not in the interactive path) | built |
| 0 split | a prompt with several requests is split by syntax (`tool_select.split_clauses`): sentence ends, "and then/also", and a verb coordinated to another verb that has its own subject or is a command ("He opened and closed it" is not split) | built; a clause whose parse is wrong is not split |
| 7 new content | a statement or an "add that ..." request is previewed by `addition.py`. The small model writes the fact as one sentence. If the request names an entity the document has, the fact is added to that entity's sentence (`extend`: the model may only insert words, every original word must stay, and the inserted words must not repeat a content word of the sentence); otherwise it is a new sentence after the closest sentence in meaning (`insert`, or the sentence the request names by position, "at the end"). Nothing is parsed in the preview: `/insert` or the re-parse of `/apply` makes the graph | built; the place is a choice when two sentences are close (`ambiguous`, `candidates`) |
| 8 commit | merge, history, undo | not built |

Editing the graph directly is the same path from step 3: send `operations` and the edited graph and text come back
(`remove_subgraph` and `set_polarity` have text; the others graph only).

**Speed** (the service, a 30-sentence document on the Mac, models loaded at start, which takes about 10 s):
0.1 to 0.2 s for a name or number change on a document it has seen, 1.3 s the first time a document arrives
(the embeddings of its sentences are computed once and kept), about 0.9 s for a negation (the small model is
called once per matched event). Reading the new text back with the sentence parser takes seconds per sentence, so it
is left out of the interactive path.

## Layout
```
graph_editing/
  graph/      dataset.py (our documents: graphs + links + alignments, the default source), diff.py (what an edit
              changed in the graph), text_patch.py (an edit of the text as patches over its words), doc_graph.py
              (document, sentences, links, other loaders), alignment.py (the project's aligner),
              graph_ops.py (edit tools on a PENMAN string), span_edit.py (edit the text at an aligned span)
  routing/    tools.py (the registry below), router.py (prompt -> EditPlan), index.py and ground.py
              (find the sentences the prompt is about), tool_select.py (tool classifier), entities.py (GLiNER
              entity spans of the prompt), schema.py
  preview.py  the read-only preview of an edit (router + graph change + text change + impact)
  impact.py   what else an edit touches, through the document-level links
  apply.py    making the change: the new state of the document (stateless), and inserting a sentence
  execute.py  the text of an edit: the small model rewrites the event's words, or the aligned words are deleted
  writer.py   the small local language model (Qwen3 from the local cache)
  insert.py   adding a sentence: parse it, new variables, alignment, links
  addition.py new content: the small model writes the fact; extend an entity's sentence or insert a new sentence
  intent.py   the prompt read from its own graph (optional `prompt_graph` field): old and new content of a replace or remove,
              and the statements that disagree with the document (accuracy 0.30 to 0.35 on 40 generated prompts: a suggestion only)
  verify.py   checking an edit: spaCy (fast) or the sentence parser (strict)
  cli/        suggest.py, explain.py, eval_tools.py, eval_edit_args.py, eval_execute.py, eval_verify.py, eval_intent.py,
              eval_classifier.py, calibrate.py, make_tool_exemplars.py, preview.py; action taxonomy work: make_action_dataset.py,
              make_multistep_dataset.py, map_actions.py, train_actions.py, eval_split.py
  data/       tool_exemplars.jsonl (hand-written), generated_exemplars.jsonl / generated_heldout.jsonl (from our graphs; the
              router reads them at run time), calibration.json (read at run time), eval_prompts.jsonl (40 held-out prompts),
              actions.json (hand-written taxonomy of 23 edit actions), multistep_dataset.jsonl (generated multi-request prompts,
              small); action_dataset.jsonl, action_map.html and action_suspects.jsonl are generated and NOT in git (below)
  prompts/    router.md (prompt of the optional LLM step)
  tests/      test_example_doc.py, test_router.py, test_preview.py, test_impact.py, test_execute.py, test_insert.py,
              test_apply.py, test_diff.py, test_service.py, test_intent.py, test_addition.py (also calibration), fixtures/d0185.txt,
              fixtures/eurecom_demo.json
```

## Run (from the repository root)
```
venv/bin/python -m graph_editing.cli.suggest "Replace Mousepox with smallpox everywhere" --doc d0025
venv/bin/python -m graph_editing.cli.suggest "Change the caterpillar into a butterfly" --doc d0185
venv/bin/python -m graph_editing.cli.preview "Replace Mousepox with smallpox" --doc d0025   # before/after, nothing applied
venv/bin/python -m graph_editing.cli.suggest --list           # the 200 documents, with their number of links
venv/bin/python -m graph_editing.cli.explain "JWHO don't provide abortions" --doc d0036   # why these sentences
venv/bin/python -m graph_editing.cli.eval_edit_args --per-doc 4                            # old/new value reading, exact truth (about 5 min)
venv/bin/python -m graph_editing.cli.eval_tools --retrieval hybrid                         # the 40 held-out prompts
venv/bin/python -m graph_editing.routing.tools                # prints the tool tables
```
For each request we print the tool (with alternatives and confidence), what the prompt is about in the
graph, the affected sentences with the evidence, the nodes where the tool can act, and the sentences
to keep verbatim. Install: `pip install -r graph_editing/requirements.txt` and
`python -m spacy download en_core_web_sm`; the embedding model `BAAI/bge-base-en-v1.5` must be in the
local Hugging Face cache (we run the code offline).

By default the commands read our final dataset (v2): the sentences of `dataset/data/v2/sentences.jsonl`,
the links of `dataset/data/v2/documents.jsonl` and the alignments computed by the rule-based aligner
(`pipeline/aligner.py`). The links are silver (model annotations that nobody has reviewed). The
embedding cache `graph_editing/.cache/` is generated on the first run and we do not version it.

## Preview (read-only)
`preview.py` answers "what would this prompt change?" on one of our documents without changing it:
the router (tool, sentences, nodes, the sentences reached through the document links), and for a
**name** change ("Replace Mousepox with smallpox"), a **number** change ("change 16 to 18") or a
**negation** ("Say that the caterpillar did not decide to explore") the edited graph and the edited text
of every affected sentence next to the originals, and for every edit the `impact` found through the
document links. The text is patched only at the words the sentence's alignment gives to the node (for a
negation, the event's verb and the two words before it), and is `null` when those words cannot be found
with certainty or the small model's reply does not negate. A negation also carries `verified`: the fast
spaCy check of the new text. For any other tool the preview lists the sites and says `needs_arguments`
(the planner that chooses the arguments is not built); the caller can send explicit `operations`:
`remove_subgraph` and `set_polarity` come back with text, the others with the graph only.
`"applied"` is always `false`. The service writes negations with the model named in the environment
variable `EDITOR_WRITER` (default `Qwen/Qwen3-1.7B`; empty switches it off: no text for negations).

It is served by `serving/editor/app.py` as `POST /preview` (port 8102):
```
request   {prompt, sentences: [{text, penman, id?, alignment?: {var: [first, last]}}],
           analysis?: {temporal, modal, coref, same_event | sameEvent},      # the document-level links
           operations?: [{tool, index, node, args}]}
response  {prompt, doc_id, applied: false, has_links, notes,
           edits: [{tool, request, alternatives, grounded, novel, notes,
                    confidence,          # calibrated probability of the tool; null when `decided_by` is not the classifier
                    grounding,           # strong | weak | none: how firmly sentences are tied to the prompt
                    decided_by,          # "classifier", or the form of the request / the prompt graph when the preview changed the tool
                    router_tool, router_confidence,   # what the classifier chose and its probability (the tool may differ)
                    targets: [{index, role: direct|linked|anchor, score, reasons, nodes}],
                    sites: [{index, var, concept}], preserve: [index],
                    preview_status: ready | no_match | needs_arguments, preview_note,
                    impact: {items: [{index, sid, var, concept, relation: coref|same_event|temporal|modal,
                                      severity: update|check|dangling|broken|context, indirect, why, via}],
                             link_updates: [{link, suggestion}], sentences: {index: [severity]}},
                    previews: [{kind?: insert | extend,                          # absent for an edit of the graph
                                index, sid, var, concept, verified,
                                before: {graph, text}, after: {graph, text | null},
                                text_patch: {span: [first, last], old} | null,
                                report: {ok, notes}}]}],
           operation_previews: [{operation, index, sid, before, after: {graph, text: null}, report}]}
```
Two kinds of preview item are not an edit of the graph. `kind: "extend"`: the sentence `index` gets the new words
(`before.text`, `after.text`, `text_patches`; `op: {tool: "extend_sentence"}`; the graph is `null`, parse it again after
`/apply`, which lists the sentence in `reparse`). `kind: "insert"`: a new sentence (`after.text`) goes after sentence
`op.after` (`candidates`: the three closest sentences, `ambiguous`, `placed_by`: the request names the position, the
sentence the request is about (the router grounded it on a concept or entity), or meaning; `already_in_document`: the 0-based index of
a sentence that already has every content word of the fact, and then `preview_status` is `needs_choice`); apply it with `POST /insert`. The response also has `insert_order`, `[[edit, preview], ...]`: the order in which
several insertions must be applied so that no position moves under another. A prompt with several requests gives one edit
per request.

Variables must be unique across the document (`s2c`, `s3p`, ...), because the links name nodes by variable.

## Apply and insert (the change itself)
Preview says what would change; **apply** makes it. The service is stateless: `POST /apply` computes the NEW
state of the document and the caller (the platform) saves it in one transaction and keeps the old version for
an undo. Nothing is stored by the service.
```
request   {sentences: [{text, penman, id?, alignment?}], analysis?,
           accepted: [{index, op: {tool, node, args}, text_patches: [{span, old, new}]}],   # taken from a preview
           version?, document_hash?}                                                          # version is echoed
response  {applied: true, version, document_hash,                       # hash of the document as it is now
           sentences: [{index, id, text, penman, words, alignment, changed}],               # ALL sentences
           analysis,                                                    # links naming removed nodes dropped, modal strength of negated events flipped; every other key kept
           changes: [{index, var, tool, summary}],                      # for the log / undo
           review: [impact items to check], warnings: [...], reparse: [index]}
```
The `op` and `text_patches` of an accepted preview are sent back as previewed: the graph operation is run again
(it is deterministic) and the text is patched with the words the preview showed, so the small model is not asked
again and the user gets what they saw. Several accepted changes in one sentence are applied together (the text
patches are applied from the end backwards). The alignment of a sentence whose text changed is recomputed, and
`reparse` lists those sentences so the caller can parse them again with its own parser. The preview carries
`document_hash`; if `/apply` is given it and the document differs, the answer is 409.

`POST /insert {sentences, analysis?, after, text, graph, id?, version?, document_hash?}` adds a sentence the user
wrote: the caller's parser makes `graph` from `text`, the service gives it variables that are new in the document, an
alignment, and the links it can settle (the modal strength from the graph, a same-entity link for a name that an
earlier sentence has). The temporal links and the pronouns of the new sentence are left for the document-level
analysis. The answer has the shape of `/apply` plus `new_index`.

To draw the edit on the graph, every preview item has `graph_diff`: `removed_nodes`, `added_nodes`, `changed`
(`{var, what: name | concept | role | :attribute, from, to}`) and `removed_edges` / `added_edges`, all by variable.
The selection is `edits[].targets[]` (`role` direct, linked or anchor, with the matched `nodes`), `sites`, and the
`impact` items (relation, severity, `via`); the words to highlight are the alignment of those nodes and
`text_patches`.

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
runs on all 200 documents of the dataset (4,362 sentences): registry and README in sync, every graph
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
- **Tool selection**: 32/40 first choice, 37/40 within the top 3, on 40 held-out prompts
  (`cli/eval_tools.py`, hybrid retrieval, classifier with the generated phrasings). Before the generated
  phrasings were added it was 34/40 and 39/40; two prompts is inside the noise, and the new classifier covers
  the add-content tools that the old one covered badly. Confidence below 0.5: 9 prompts, 4 right; 0.5 or
  above: 31 prompts, 28 right. The project's assistant wrote the prompts and all labels
  (2 of the 40 come from the user), so the number is indicative only; with n = 40, 1-2 prompts are noise.
- **Sentence retrieval** on the 36 prompts with expected sentences, on our final dataset (v2) with
  links: recall 0.84, precision 0.71, the best-ranked sentence is an expected one in 30 of 36. The
  precision is held down because the router also returns the sentences reached through coreference
  links, which the labels do not list. The labels were written on an older export of the first 20
  documents; the sentences were renumbered in v2, so the labels are mapped through each sentence's
  `source_id`, and the references to sentences that no longer exist are ignored.
- **Reading the old and new value** (`cli/eval_edit_args.py`): 636 rename and 117 number-change prompts
  generated from all 200 documents, with exact truth (the old value is a name or number a node really
  has, the new one is made up, the nodes to change are every node that carries the old value). Number
  changes: nodes found 0.98, all correct. Renames: with spaCy only the editor reads the arguments in
  36% of the prompts (nodes found 0.36); with the GLiNER entity spans as a second reader 81%
  (nodes found 0.79, precision 0.98 in both). spaCy alone fails when a capitalised instruction verb
  ("Replace", "Swap") or a multi-word new name ("Marcus Lee") leaves several unknown words, and GLiNER
  does not. What is left: 11% of the rename prompts are sent to another tool (`change_concept`,
  `replace_subgraph`, `change_role`), which has no preview, and some short or unusual names
  ("U.S.", "Flo") are not read.
- **Executing a negation with a very small model** (`cli/eval_execute.py`, `cli/eval_verify.py`;
  60 events of our documents, a verb made negative): Qwen3-1.7B writes only the event's words and proposes an
  edit in 92% of the events; in all 55 proposals the rest of the sentence is untouched, and the fast spaCy check
  sees the negation in 82% of all events (the check finds 50% of the negations our annotation already has and has
  no false positive on unedited sentences, so it undercounts). Qwen3-0.6B: 92% proposed, 75% seen. A first
  version that only listed finite verbs as examples was read back by the sentence parser in 37% of 30 edits
  (the parser finds 78% of annotated negations and 0% in unedited sentences), against 0% when the same model rewrote
  the whole sentence; the fixes were examples chosen by the form of the verb (finite, infinitive, gerund,
  imperative) and refusing a reply without a negation (a small model sometimes answers with an antonym:
  "Inhale"). The parser read-back was not repeated after those fixes. Rewriting the whole sentence with the
  same model changes other words in 18 to 43% of the cases and shows the edit far less often.
  The check is by words, not meaning: it does not tell that the new sentence is natural.
- **Removing a detail** deletes the words aligned to the removed nodes. The words of a phrase that no node is
  aligned to stay ("living in his" after removing "big green house"), so the sentence can need a repair pass.
  Tense changes (`future`, `past`) exist in `execute.py` but are not wired into the preview.
- **Graph operations**: every applicable node of the 4,362 sentences (109,486 operations), for each
  executable tool, gives a valid PENMAN graph (`test_graph_ops_on_every_real_sentence`). This checks
  well-formedness, not that the graph is a good UMR graph: the structure gate
  (`dataset/code/gate/check.py`) is not wired in.
- **LLM stages** (a closed yes/no filter and a tool choice through Ollama) exist but we leave them off by
  default: with qwen2.5 1.5b and 7b they measured no better than retrieval alone.
- **Document links** are silver (model annotations that nobody has reviewed). All 37,943 links of v2
  point to nodes the graphs have; a link that did not would be dropped by the loader and kept in
  `DocGraph.dropped_links`. Gold links exist only in the 7 documents of the UMR release, which
  `DocGraph.load_gold` loads. The release data is **not in the repository**: `load_gold` raises a
  `FileNotFoundError` that points to `umr_data/README.md` (how to download it) when
  `umr_curated/data/documents_gold.jsonl` is missing, and the test that reads it is skipped.
- **Preview**: only name and number changes get an edited text; the other tools get no preview unless
  explicit `operations` are sent (graph only). The old and new values are read from the prompt by
  syntax (spaCy) and, for names, by the entity spans of GLiNER (`routing/entities.py`, optional: without
  the `gliner` package or its cached model the editor works with spaCy only), so unusual phrasings can
  come back as `needs_arguments`.
- **Not built**: the planner for most tools (fill the tool's arguments), text for most tools, merge and history. The decisive experiment of the project (the same small model with
  graph-routed edits against a plain full-text rewrite, measuring collateral change) was run only for
  negation, on 60 events and with a words-based check; it has not been run for other edits, other models, or with
  people judging the result.
- **Adding content** (`addition.py`, `routing/tool_select.py`): see "The classifier and the generated phrasings" below. Tried on a few
  prompts by hand, not measured as a whole: a statement is written as a sentence and placed by embeddings; with two close
  sentences the place is a coin flip (the preview says `ambiguous`); "continuing with my weekend" did not move a sentence
  to the weekend sentence; the extension of a sentence is rejected (and a new sentence proposed) when the small model repeats
  the fact. A statement about something the document already says ("the professor was absent") is added as a new
  sentence: it is not read as a contradiction yet.
- We never tested: long documents, other languages, several requests of different kinds measured on a set (only by hand on
  the example documents).

## The classifier and the generated phrasings
The tool classifier is a logistic regression on bge embeddings of 213 hand-written phrasings (10 per tool, almost all
commands). It did not know a statement ("And in Italy I'm going to the Dolomites") or the difference between a missing
**detail** (`add_subgraph`) and a missing **sentence** (`insert_sentence`). `cli/make_tool_exemplars.py` makes training
phrasings from our own graphs, with exact truth, and no model is retrained:
- detail: a real sentence, one modifier with aligned words (a time, place, manner, reason, condition, duration, instrument,
  accompanier, beneficiary, source, goal, concession or frequency) is removed; the small writer (Qwen3-1.7B) writes what a user
  would type to put it back, in four styles (a command, a casual remark, "Can you ...", "And/Also ...");
- sentence: a real sentence, as it is (a plain statement) or asked for in the same four styles;
- filters: the phrasing must contain the missing detail and must not repeat the sentence (details), or keep what the sentence says;
- documents are split by hash into `generated_exemplars.jsonl` (440 phrasings) and `generated_heldout.jsonl` (180); the documents
  of `eval_prompts.jsonl` are always held out. The classifier uses 30 per tool (more pulled the real prompts to these two tools)
  and equal weight per tool.

| measure (top-1 / top-3) | before | after |
|---|---|---|
| generated phrasings of unseen documents (180) | 0.11 / 0.25 | 0.78 / 0.99 |
| 8 prompts written by hand for this check | 0.38 / 0.63 | 0.88 / 1.0 |
| the 40 held-out prompts of `eval_prompts.jsonl` (classifier alone) | 0.80 / 0.975 | 0.775 / 0.925 |

How far this generalises: the 180 are made by the same small model and style list as the training phrasings, so that number is
the easy one. Leaving one style out of the training (`cli/eval_classifier.py --leave-style-out`): exact tool 0.80 without
"command" phrasings, 0.74 without "And/Also", 0.70 without the casual remark and **0.49 without "Can you / Please"**, so a
phrasing unlike the generated ones is often mislabelled. The 40 real prompts lose 2 of 40 in top-3, within the noise of n = 40.
The phrasings are written by a 1.7B model and were read only by sample. The 8 hand prompts are too few to conclude. A set of
real prompts written by people for these two tools is what is missing. The raw probability was flat
(for a statement the best tool got 0.2 to 0.3) and was combined with the strength of the grounding, so the "confidence" of an edit
meant neither thing: a firmly grounded edit showed 100% with a doubtful tool, and a correct tool with a small margin showed 5%.

### Confidence
`edit.confidence` is now the calibrated probability that the chosen tool is the right one, and `edit.grounding`
(`strong` | `weak` | `none`) says apart how firmly sentences were tied to the prompt (a name, number, concept, entity, frame or
position of the prompt was found). One temperature (`data/calibration.json`, T = 0.35: the raw probabilities were underconfident) rescales the
classifier's probabilities, fitted by `cli/calibrate.py` on the 180 generated held-out phrasings and the 40 held-out prompts
(220 prompts the classifier did not train on). Expected calibration error 0.404 -> 0.055 (0.048 fitting T on 4/5 of the
prompts and scoring the other 1/5). Through the whole router on the 40 held-out prompts: below 0.5 there are 9 prompts and 4 are right;
from 0.5 up there are 31 and 28 are right. Limits: 180 of the 220 calibration prompts are phrasings made by the same small model,
easier than real prompts, so on real prompts the number is probably still a little high; a confident wrong tool exists ("stress that
it was the only clinic" gets `assert_claim` at 0.99 for `reframe_focus`); the alternatives list uses the same scale. The
"Other options" percentages therefore add up to 100% over all tools, not only the ones shown.
Run: `venv/bin/python -m graph_editing.cli.make_tool_exemplars` (about 10 minutes), `venv/bin/python -m graph_editing.cli.eval_classifier` (add `--leave-style-out` for the style test).

### Generated files that are not in git
The router does not need these at run time; they are the material of the action-taxonomy experiments and are rebuilt by scripts
(they are listed in `graph_editing/.gitignore`). An LLM writes the prompts, so a rebuild gives different text from the original
(same actions, same counts, not the same sentences); keep a copy of the original outside the repository if exact numbers matter.
- `data/action_dataset.jsonl` (about 6 MB, 5,320 labelled prompts over 23 actions): `venv/bin/python -m graph_editing.cli.make_action_dataset --live`
  (reads `EURECOM_LLM_KEY` from the environment; without `--live` it only prints what it would ask). Used by `train_actions.py`,
  `map_actions.py` and `eval_split.py`.
- `data/action_map.html` and `data/action_suspects.jsonl`: `venv/bin/python -m graph_editing.cli.map_actions` (a t-SNE map of the prompts
  and the prompts whose neighbours disagree with their label).
- the fine-tuned encoder (`graph_editing/.cache/action_encoder`, git-ignored): `venv/bin/python -m graph_editing.cli.train_actions`.

