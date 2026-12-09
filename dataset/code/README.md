# code: scripts by job

Run from the repository root with `venv/bin/python -B`. Scripts that call an LLM need keys in environment variables (we never put them in files) and default to a dry run.

## Runnable today (inputs are in the repository)
| script | job |
|---|---|
| `gate/check.py` | THE gate: `check(graph)` returns the list of rule violations. Run as a script it checks `guidelines/examples.jsonl` (E11, E12 are meant to show `umr_unknown`) |
| `doclevel/doc_view.py`, `validate_doc.py`, `export_umr.py`, `build_doc_training.py` | document layer on `data/v1` + `data/doclevel`. `build_doc_training.py` writes `trainsets/doclevel/` (or `--out DIR`); `export_umr.py d0185` prints a whole document in UMR layout |
| `doclevel/annotate_doc.py` | needs an LLM key (annotates a whole document) |
| `improve/frame_hints.py`, `llm_providers.py`, `judge.py`, `azure_judge.py`, `repair_loop.py`, `rules_check.py`, `conform.py`, `homogenise.py`, `check_ne_types.py` | library parts (import them; run as scripts, `conform.py` reads archived files and `rules_check.py` needs an argument) of the judge-and-repair flow and a rule check over `data/v1` (`check_ne_types.py` reports 377 flagged nodes). The LLM ones need keys |
| `../guidelines/evidence.py` | recomputes the numbers of `SOURCES.md` from `umr_data/` |
| `../corpus/fetch_texts.py` | downloads texts (needs network) |

## Historical: document how the dataset was built, need archived inputs, do not re-run
- all of `history/` (earlier stages: growth batches, consensus, exports, notebooks, phase 1);
- all of `parse/` (`generate_graphs.py`, `filter_noise.py`, `renumber_corpus.py`, `add_modal.py`: need `data/parse_v2` and old `results/` datasets);
- in `improve/`: `audit_long.py`, `verify_fix.py`, `conciliate.py`, `consult_findings.py`, `ask_second.py`, `agent_tools.py`, `build_ledger.py`, `build_ours_gold.py`, `apply_unknown.py`, `suggest_unknown.py`, `unknown_worksheet.py`, `fix_polar_unknown.py`, `drop_bare_placeholders.py`, `finalize_new20.py`, `manual_fixes.py`, `gate_repair_glm.py`, `strip_name_spaces.py` (they read the archived `data/work`, `data/new_docs/judge`, `data/v1/{audit,fix,review}`; the edits they made are already in `data/v1`);
- `gate/standardize.py`, `gate/canonicalize.py`, `gate/validate.py` and `../guidelines/audit.py` (read archived `_archive/` or `data/work` or `runs/main`);
- `../corpus/build_corpus.py` and `make_corpus.sh` (the corpus was renumbered; rebuilding would bring back the old ids).

Their docstrings still name the old paths; we left them as the record of where the scripts read and wrote.
Data flow that produced `data/v1`: `frozen_40_v0` and the parsed `new_docs` -> audit -> verify -> fix / manual / agent repairs -> `v1/` -> `clean_docs.jsonl`.

## improve/: the judge-and-repair flow
With these scripts we took the parser's graphs for new documents through rules, the gate, an LLM judge and repair, and hand fixes, and that produced `data/v1`. Most of them need the archived work folders (`data/work`, `data/new_docs/judge`, `data/v1/{audit,fix,review}`) and cannot be re-run here; the lists above say which ones still run.

What is in this folder:
- Reusable parts (run today): `frame_hints.py` (PropBank candidates for a verb, needs `propbank/`), `llm_providers.py` (Gemini / school server / Azure clients; keys from environment only), `judge.py`, `azure_judge.py`, `repair_loop.py` (judge, repair, gate loop), `conform.py` (rule conversions), `rules_check.py` and `check_ne_types.py` (detectors).
- The flow, in the order we used it: `conform.py` rules -> gate (`../gate/check.py`) -> judge and repair (`repair_loop.py`) -> `audit_long.py` (find problems in whole documents) -> `verify_fix.py` (confirm, then fix) -> `conciliate.py` / `consult_findings.py` / `agent_tools.py` (second opinions, agent fixes) -> `apply_unknown.py` and related (`umr-unknown` placeholders replaced) -> `manual_fixes.py`. The result is `data/v1/*/` and `data/v1/clean_docs.jsonl`.

LLM calls default to a dry run (`--live` and `UMR_LLM_LIVE=1` are needed to send anything). We ask for a cost cap before any paid call. The measurements we made during this flow (Smatch of judged graphs against reviewed ones) were tied to the removed test outputs, so we do not repeat them here.
