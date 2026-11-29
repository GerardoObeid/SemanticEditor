# serving: the models the platform runs (local, this Mac)

Production side, separate from `training/` (which only trains). Models are named in `models.json` (paths relative to the project root): to use a better parser, change `parser.adapter` / `parser.label` there, nothing else.

| piece | what |
|---|---|
| `models.json` | the slots: `parser` (Qwen3-1.7B + the LoRA adapter chosen 2026-11-28) and `editor` (null: no editing model exists yet) |
| `parser/app.py` | FastAPI service, one worker, model loaded once (about 3-4 GB). `GET /health`, `POST /parse` |
| `parser/engine.py` | loads the model and parses. Decoding is the trainer's constrained decoder (`training/qwen/train_qwen_lora.py`), imported read-only, so the service decodes like the evaluation. Greedy, one retry with 5 beams for a sentence with no valid graph. Full output vocabulary |
| `parser/graph_shape.py` | PENMAN -> the platform contract: nodes `{id,label,kind,meta}`, edges `{from,to,role}`; attributes (:aspect, :modal-strength...) go in `meta` |
| `editor/app.py` | FastAPI service, port 8102: `POST /locate {prompt, sentences:[{text,penman}]}` -> which tool the request needs, the relevant sentences (`targets`, with the matched node variables) and the nodes where the tool can act (`sites`). It is the router of `graph_editing/router.py` (rules + bge-base embeddings, no LLM); nothing is edited |
| `run_editor.sh` | starts it on 127.0.0.1:8102 (`EDITOR_PORT`) |
| `run_parser.sh` | starts it on 127.0.0.1:8101 (`PARSER_PORT` to change) |

Run: `serving/run_parser.sh`, then `curl -s localhost:8101/health`. Platform: `GRAPH_PARSER_MODE=http GRAPH_PARSER_URL=http://127.0.0.1:8101`.

`POST /parse {text, sentences[]}` -> `{results: [{index, penman, nodes, edges, valid, gate_issues, tokens, align, parser, seconds_per_sentence}]}`. If `sentences` is empty the text is split in sentences. An invalid sentence comes back with `valid=false`, `penman=""`, no nodes: do not show it as parsed.

Checked 2026-11-29 (2 sentences): the first sentence is identical to the batch parse; about 6 s per sentence on MPS after a 13 s first call (not a benchmark).

## Limits (not hidden)
- `gate_issues` is `check.py` on the RAW model output (structure only; not the say-01 rule, not the meaning). The dataset pipeline also applies `conform.py` rules (for example an unknown sense becomes `lemma-00`), which the service does NOT apply yet, so it can report `frame_unknown`. Decide whether the service applies them.
- Ids in nodes/edges are PENMAN variables of ONE sentence: they restart at `a` in every sentence.
- One request at a time (lock), no batching across clients, no auth: local use only (bound to 127.0.0.1).
- The service imports code from `training/qwen` and `training/lora` and `datasetGeneration/pipeline/5_standardize`; changing those can break it. When the models are final, vendor that code here.
- The adapter will change after the retraining planned in `docs`; only `models.json` should need an edit.

## Editor locator (2026-11-29): what it does and does not do
- Checked on the parsed document d0011 (26 sentences): "Change Baltimore to Chicago everywhere" -> `change_name`, sentences 0 and 15; "Remove the sentence about the Orioles game" -> `delete_sentence`, sentence 0 with nodes `m`, `l`; about 1-4 s per request (the first one loads the embeddings).
- Node variables (`targets[].nodes`) are filled only when the prompt grounds in an entity or concept of the graph. A name found only as text (Baltimore above) gives the sentence with an empty `nodes` list.
- It is a locator, not an editor: no text or graph is changed, no text is regenerated.
- No document-level links exist yet (coreference, temporal, modal), so no sentence is added as `linked`; only `direct` and `anchor` targets appear. This will improve when the document annotation exists.
- Paragraphs are not modelled: "the second paragraph" was answered with sentence index 1. Confidence is a score, not a probability.
- The router was measured by `graph_editing/` on its own held-out prompts (see its README), not on the new parser's graphs, so its accuracy on those is not known.
