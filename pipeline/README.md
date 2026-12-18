# pipeline/: raw text -> the three UMR layers

It is one in-process function that calls both models (with their adapters) and the rule-based aligner. The web page uses it (through `serving/`).

```
text -> split sentences -> sentence parser (Qwen3-1.7B + LoRA)  -> PENMAN graph per sentence (gate-checked)
     -> unique variables s<k><letter> -> rule-based aligner     -> node -> word span
     -> document-level model (Qwen3-1.7B + LoRA, window 6 / entity window 8) -> link lines
     -> clean + validate -> UMR text (graphs, alignments, modal / temporal / coref / same_event / relation links)
```

| file | what |
|---|---|
| `document.py` | `Pipeline().parse_document(text) -> {sentences, annotation, problems, left_out, umr_txt, seconds}`; one request at a time (lock); the document-level model loads on first use |
| `sentence_stage.py` | stage 1; decoding is the trainer's constrained decoder (`training/sentence_parser/decoding.py`), greedy, one retry with beams for a sentence without a valid graph |
| `doc_model.py` | stage 3; output limited to the tokens of the training answers plus the document's own (`models/doclevel/keep_tokens.json`) |
| `align_head.py` | alignments from a small head that reads the parser's own hidden states (`models/alignment_head/`); the rule-based aligner stays as fallback (remove `parser.align_head` from `serving/models.json` to use it again) |
| `sentences.py` | sentence splitting (nltk if available, else a rule) and the word tokeniser the parser was trained with |
| `run.py` | command line (`--no-doclevel`: graphs and alignments only; `document.umr.txt` is still written, without document-level links) |

The document-level model shares the parser's base model (its adapter is added as "doclevel" and switched on during that stage; one copy of the weights in memory, prompts decoded in batches). We read models and settings from `serving/models.json` (slots `parser` and `doclevel`); we change a path there, not in code.

```
venv/bin/python -B -m pipeline.run --text article.txt --out OUT [--max-sents N] [--no-doclevel]
```
It writes `OUT/document.umr.txt` (layout of the public UMR files) and `OUT/result.json`. To run it as a service, use `serving/run_parser.sh`, then `POST /parse_document {text}` (see `serving/README.md`).

We reuse (not copy): `dataset/code/doclevel/{build_doc_training,doc_view,export_umr}.py`, `pipeline/aligner.py`, `dataset/code/gate/check.py`.

## What was checked, and what was not
- We ran it end to end on 2026-12-08 on a 3-sentence text on the Mac (MPS, fp32): both adapters loaded, 3 graphs, 5 temporal, 6 modal and 1 coref link, 0 validator problems, 84.8 s including loading the models. That shows the stages connect; it is not a quality measure.
- The output is a PREDICTION. The graphs of that run contain visible errors (for example "founded by Pierre Omidyar" came out with `found-00` and `:cause` for the founder). The document-level links come from a model trained on SILVER labels (see `models/README.md`).
- We have not measured speed on a GPU, memory with both models loaded in the service, or behaviour on long documents (max 60 sentences per service call).

