# datasetGeneration: our own UMR sentence-graph dataset (state on 2026-11-29)

Goal: a few documents of OUR OWN with one absolutely consistent structure, to (a) train the parser (the BART-large baseline scored dev 0.506 / test 0.467 on the release; the chosen parser is now Qwen3-1.7B + LoRA, trained on our documents, see `documents/README.md`) and (b) later build the document layer and the editing experiments. This folder is the generation side: it makes the graphs. The documents the parser is trained on are in `documents/`. Everything here is **silver unless the user reviewed it (with Gemini's help)** (`tier: ours_reviewed`: structure guaranteed by a program, meaning accepted by the reviewer). The project rules are in `../CLAUDE.md` (they override this file).

## Layout
| path | what |
|---|---|
| `corpus/` | the source documents: `raw.jsonl` (490 documents, 20,843 sentences; ids `d0000`-`d0489`, renumbered on 2026-11-22, old ids in `id_map.json`), `removed.jsonl`, `summary.json`. Made by `build_corpus.py` from `texts/`, `texts_long/`, `texts_refetched/` |
| `runs/v2/` | the parse of the corpus with the baseline parser (`generate_graphs.py`): `ledger.jsonl` (the LAST record of a `sent_id` is the valid one), `excluded.jsonl` (795 sentences not to use, with the reason; made by `filter_noise.py`; 20,066 are kept), `ledger.before_redo.jsonl` (before the beam-10 redo: old ids) |
| `guidelines/` | `OUR_GUIDELINES.md` (draft v1.0, 38 departures from UMR 0.9, none signed off by annotators), `lexicons.json`, `examples.jsonl` (few-shot for the corrector), `spec.json` (OLD proposal, used by the canonicalizer), `GAP_ANALYSIS.md`, `registers/`, `sources/` |
| `pipeline/` | the code of the current flow. Start at `pipeline/README.md` and `pipeline/6_improve/README.md` |
| `fetch_texts.py`, `build_corpus.py`, `generate_graphs.py`, `renumber_corpus.py`, `filter_noise.py` | corpus and parse tools (docstrings have the commands). `renumber_corpus.py` was applied once |
| `datasetGeneration/` (nested) | a stray 3.5 MB `splits.jsonl` written by a mistyped command on 2026-11-22; safe to delete |

## The 60 new documents (2026-11-29)
They were parsed by the Qwen parser and then improved in two phases (rules, gate, GPT-5.4 mini judge for flagged sentences only, free fixes, hand fixes). Phase 1 (20 documents, 524 sentences) is finished and passes the gate; Phase 2 (40 documents, 894 sentences) was still running on 2026-11-29 (190 flagged sentences to judge, 84 done at 22:58). Frame changes made by the judge are not verified, and clean sentences were not judged. Details: `pipeline/6_improve/README.md` (last section). Modal strength is part of the sentence graph (amendment A-MODAL in `guidelines/OUR_GUIDELINES.md`; the old text saying otherwise was an error).

## The flow
```
runs/v2 (parser graph) -> filter_noise (drop fragments, no-graph, URLs, tags, >80 words)
  -> conform.py (deterministic rules) -> corrector gpt-4.1-mini (aspect, repairs)
  -> [review: build_ours_gold.py]   or   [no review: auto_consensus.py, K=3 GLM runs + agreement]
  -> graphs that pass the gate (checker + no say-01 wrapper without cue) -> training data
```

## What we measured (read the caveats)
- **Judge calibration on one gold document** (`english_umr-0005`, 28 sentences): the GLM judge flagged 27 of 28 gold graphs (mostly the `say-01` wrapper convention that this gold document uses in 82% of its sentences and our standard forbids), and detected the right kind of an injected error in 17 of 28 (61%; omissions 0 of 3, polarity 2 of 6). Gold itself is inconsistent about `say-01` roots: 18% of train, 10% of dev, 3% of test; the parser reproduces about 16%.
- **The judge is not deterministic**: the same 30 graphs judged twice (same model, prompt, temperature 0) changed verdict in 7, same error count in 21, overlap of the reported errors 0.30.
- **Review** (the user, with Gemini's help) of 123 sentences from 5 documents (`d0025 d0163 d0202 d0289 d0333`) -> `pipeline/6_improve/out/ours_gold/ours_gold.jsonl`. Deterministic consistency rules then changed 24 + 22 + 26 values (log in `consistency_changes.jsonl`).
- **Automatic polishing vs the reviewed graph** (Smatch micro F1, starting graph 0.707): one GLM judge+repair run 0.776; the medoid of 3 runs 0.778 (a difference of ~1 point is noise). **Agreement between the 3 runs predicts the final quality**: agreement >= 0.95 -> 0.850 (38 sentences), 0.85-0.95 -> 0.796 (47), < 0.85 -> 0.709 (38). The consensus improves EVERY band (start -> consensus: 0.817 -> 0.850, 0.724 -> 0.796, 0.606 -> 0.709): the low-agreement sentences are the hardest (they start lowest and end lowest), so agreement says where the result is least reliable, and a person is most useful on that third (~35% of the sentences). The judge reports 2.46 errors per sentence on the start graphs, 0.56 after repair, 0.29 on the reviewed graphs (the judge also approves its own repairs, so only the Smatch is an external measure).
- **Hard sentences** (the 38 reviewed ones with agreement < 0.85; start 0.605, original consensus 0.708): more iterations with the same GLM judge (5 runs, up to 4 rounds) 0.738; `gpt-4.1` as an independent acceptance judge 0.657 ($0.58). The best measured flow is the GLM loop with more iterations and a consensus; combining judges was not tested. Details, and the flow to run on new documents: `pipeline/6_improve/README.md`. The test code and outputs were removed on 2026-11-23; the README keeps the numbers.
- **A bug fixed on 2026-11-22**: `smatch.get_amr_match` keeps a global cache keyed by node mapping only; without clearing it per pair the scores drift upward (0.710 -> 0.761 for the same pairs). All numbers above are the corrected ones; `repair_loop.f1` clears it and is thread-locked.

## Decisions taken (with the user)
- Phasal verbs (begin, stop, continue) MAY be event nodes; the corrector never removes or adds one (C6, DEP-38).
- Abstract predicates (`-91/-92`, not coordinators) are events with `:aspect state` (A3, A5 step 3); `check.py` treats them so.
- `:refer-number singular` only on pronoun-derived nodes; plural common nouns get `plural`; an event noun with dynamic aspect gets `process` (a noun judged `state` stays `state`).
- A sense that is not in the PropBank index becomes `lemma-00`; no `say-01` wrapper without an overt speech cue; a title is not part of `:name`; `:accompanier` is spelled `:companion`.
- Models: `gpt-4.1-mini` (Azure) as corrector, `glm-5.3-flash` (school server) as judge and repairer. No `gpt-4.1` arbiter yet (proposed with a $6 cap, not approved).

## Not verified / open
- The judge is not calibrated enough to replace the person; an independent second judge (another model family) is only proposed.
- Retraining on this data has been done with the Qwen parser (`documents/README.md`). On the public release test the 20-document model scored 0.468 against 0.467 for the baseline, so the release numbers did not move. Whether our data helps on our own test documents is measured separately (0.717 on 170 sentences, `results/qwen17_modal_final/results/1.7B_modal/final_metrics.json`), and four of those eight test documents are not fully reviewed. Dev (62) and test (61) are too small to see 1-2 points.
- Plural detection is a POS heuristic (a few wrong cases, e.g. `aesthetic`); aspect of the same concept still varies by context (legitimate in part).
- Document layer (temporal, modal, coreference, DL7-DL10): not rebuilt; the pilot was deleted with the archive (2026-11-29).
- `pipeline/6_improve/out/auto_consensus/` holds 20 documents and 480 sentences (`consensus.jsonl`). Five of them are the reviewed documents above (123 sentences). The other 15 are not reviewed (357 sentences, `prepared.jsonl`). The 20 are the documents of `documents/current/` that are not batch 1 (checked by id). 464 of the 480 sentences are in `documents/current/data/`; the other 16 are not (cause not verified).
- Two keys were pasted in chat during this work: rotate them.
