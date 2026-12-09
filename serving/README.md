# serving: the models the platform runs (local, this Mac)

This is the production side, separate from `training/` (which only trains). We name the models in `models.json` (paths relative to the project root): to use a better parser, we change `parser.adapter` / `parser.label` there, nothing else.

| piece | what |
|---|---|
| `models.json` | the slots: `parser` (Qwen3-1.7B + the sentence adapter of 2026-12-05, `models/sentence_parser/adapter`), `doclevel` (Qwen3-1.7B + `models/doclevel/adapter`) and `editor` (no editing model exists yet). `pipeline/` reads the same file |
| `parser/app.py` | FastAPI service, one worker, model loaded once (about 3-4 GB; the document-level model loads on the first `/parse_document` call). `GET /health`, `POST /parse`, `POST /parse_document` |
| `parser/engine.py` | thin wrapper over `pipeline/sentence_stage.py`: loads the model and parses. Decoding is the trainer's constrained decoder (`training/sentence_parser/decoding.py`), imported read-only, so the service decodes like the evaluation. Greedy, one retry with 5 beams for a sentence with no valid graph. Full output vocabulary |
| `parser/graph_shape.py` | PENMAN -> the platform contract: nodes `{id,label,kind,meta}`, edges `{from,to,role}`; attributes (:aspect, :modal-strength...) go in `meta` |
| `editor/app.py` | FastAPI service, port 8102: `POST /locate {prompt, sentences:[{text,penman}]}` -> which tool the request needs, the relevant sentences (`targets`, with the matched node variables) and the nodes where the tool can act (`sites`). It is the router of `graph_editing/routing/router.py` (rules + bge-base embeddings, no LLM); nothing is edited. `POST /preview {prompt, sentences:[{text,penman,id?,alignment?}], analysis?, operations?}` is a read-only edit preview (`graph_editing/preview.py`): the router's answer plus, for a name or number change, the edited graph and text of each affected sentence next to the original, using the document-level links and alignments sent in the request; it never saves or applies anything (`"applied": false`) |
| `run_editor.sh` | starts it on 127.0.0.1:8102 (`EDITOR_PORT`) |
| `run_parser.sh` | starts it on 127.0.0.1:8101 (`PARSER_PORT` to change) |

To run it, start `serving/run_parser.sh`, then `curl -s localhost:8101/health`. For the platform, use `GRAPH_PARSER_MODE=http GRAPH_PARSER_URL=http://127.0.0.1:8101`.

`POST /parse_document {text | sentences[], doc_id, doclevel}` -> `{sentences: [{n, text, penman, nodes, edges, valid, gate_issues, words, alignment}], annotation: {temporal, modal, coref, same_event, relations}, problems, left_out, umr_txt, seconds}`: the three UMR layers of a whole document (max 60 sentences; the document-level links are a prediction from a model trained on silver labels). It calls `pipeline.Pipeline().parse_document` (see `pipeline/README.md`); `doclevel: false` returns only graphs and alignments. We checked on 2026-12-09 on the Mac (MPS): the service started, `/health` answered ready, and a 3-sentence text returned 3 valid graphs with 6-7 alignments each, 3 temporal, 4 modal and 1 coref link, 0 validator problems, in 48 s including the first load of the document-level model (not a benchmark).

`POST /parse {text, sentences[]}` -> `{results: [{index, penman, nodes, edges, valid, gate_issues, tokens, align, parser, seconds_per_sentence}]}`. If `sentences` is empty the text is split in sentences. An invalid sentence comes back with `valid=false`, `penman=""`, no nodes: do not show it as parsed.

We checked on 2026-11-29 (2 sentences): the first sentence is identical to the batch parse; about 6 s per sentence on MPS after a 13 s first call (not a benchmark).

## Limits (not hidden)
- `gate_issues` is `check.py` on the RAW model output (structure only; not the say-01 rule, not the meaning). The dataset pipeline also applies `conform.py` rules (for example an unknown sense becomes `lemma-00`), which the service does NOT apply yet, so it can report `frame_unknown`. We still have to decide whether the service applies them.
- Ids in nodes/edges are PENMAN variables of ONE sentence: they restart at `a` in every sentence.
- One request at a time (lock), no batching across clients, no auth: local use only (bound to 127.0.0.1).
- The service imports code from `pipeline/`, which imports `training/sentence_parser`, `training/umr_training`, `dataset/code/gate` and `dataset/code/doclevel`; changing those can break it.
- A new adapter only needs an edit in `models.json`.

## Editor locator (2026-11-29): what it does and does not do
- We checked it on the parsed document d0011 (26 sentences): "Change Baltimore to Chicago everywhere" -> `change_name`, sentences 0 and 15; "Remove the sentence about the Orioles game" -> `delete_sentence`, sentence 0 with nodes `m`, `l`; about 1-4 s per request (the first one loads the embeddings).
- Node variables (`targets[].nodes`) are filled only when the prompt grounds in an entity or concept of the graph. A name found only as text (Baltimore above) gives the sentence with an empty `nodes` list.
- It is a locator, not an editor: no text or graph is changed, no text is regenerated.
- The locator does not use document-level links yet, so no sentence is added as `linked`; only `direct` and `anchor` targets appear (the document-level model now exists: `/parse_document`).
- We do not model paragraphs: "the second paragraph" was answered with sentence index 1. Confidence is a score, not a probability.
- `graph_editing/` measured the router on its own held-out prompts (see its README), not on the new parser's graphs, so we do not know its accuracy on those.
