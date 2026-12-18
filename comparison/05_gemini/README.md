# 05 Gemini with each guideline text (built 2026-12-11; NO call has been made)

Question: can a big general LLM produce the graphs without training, and does it need our guidelines? Variable: guideline text and
shots. Everything else (test sentences, scorer, shots from the train split only, bge-base retrieval, 5 shots, temperature 0) is fixed.

| cell | guideline in prompt | 5 shots from |
|---|---|---|
| `ours-5` | G-ours | our train (hybrid: carries our data) |
| `official-5` | G-official (UMR 0.9) | release train, gold tier only |
| `noguide-5` | none | our train (control) |

Compared with the stored v2 adapter parse (and later a release-gold-trained model, not trained yet). Scoring: `00_common/scorer.py`
(Smatch plain and role-agnostic) and TGF-core on the same sentences. Document-level bootstrap for differences.

## Order
1. Pilot on ~20 dev sentences to freeze the prompt (template hash printed by `run.py`); no test call before that.
2. T-ours: `ours-5`, `noguide-5`. 3. T-release: `official-5`, then crossed cells (`ours-5` on T-release, `official-5` on T-ours).

## Pre-registered reading (written before any call)
- Our guidelines help if `ours-5` beats `noguide-5` on Smatch with a document-bootstrap interval above 0.
- Our model beats the big LLM with guidelines if v2 adapter minus `ours-5` is above 0 (interval); otherwise the claim is "comparable".
- Guidelines transfer to the release's conventions if `official-5` beats `ours-5` on T-release.
- Report model name, date, template hash and cost; single run; Gemini output varies with model version. Parse failures count as empty graphs (Smatch 0).

## Safety
Dry run is the default. A real run needs `--go --cap --model --price-in --price-out --key-env` (the NAME of the variable; the value is never printed or
stored). It refuses if the projected cost is above the cap, stops when spent reaches it, and caches every call (`calls_<model>.jsonl`, rerun resumes).
The HTTP call code is written but NOT yet exercised. Token counts in the dry run are an estimate (4 characters per token).

## Dry-run sizes (estimates, 2026-12-11)
See STATUS.md. The official guideline is ~92k tokens per call: only run it with context caching or on T-release (61 sentences) first.

## Update 2026-12-11: free tier, 60 sentences per test set
- Test sets are cut to 60 sentences each (`--n 60`): seeded, spread over ALL documents (one sentence per document in turns), so the document
  bootstrap still has 18 (T-ours) and 30 (T-release) documents. Intervals will be wide: 60 sentences is a small sample, differences of a few points are noise.
- Free-tier mode: `--go --free --max-calls N --model M --key-env VAR` (no dollars). `--pause` seconds between calls (default 6) and a retry
  with waiting on HTTP 429. The free quota (requests per minute and per day, tokens per minute) was not checked; if it stops the run, rerunning resumes from the cache.
- The official-guideline cell is ~92k tokens per call (~5.5M for 60 sentences): it may exceed a free per-minute or per-day token limit. Run it last.

## Update 2026-12-11 (evening): what the free key allows, and the batched plan
- Models: Pro tier has free limit 0; `gemini-3.7/3.8-flash` answered 503; `gemini-3.6-flash` works but its free quota is **20 requests per day**, and
  `gemini-3.5-flash` draws on the same quota (the error named 3.6). 17 requests were spent on a 17-sentence dev pilot (Smatch 0.691, 3 unreadable graphs; not a result).
- Batched mode (`--batch 10`): 10 sentences per request, answers split on `=== k ===` markers (`prompt.split_batch`); shots for a batch are the union of the nearest 2 of each
  sentence (cap 20). 60 sentences = 6 requests per cell; the official guideline is sent once per batch (~95k tokens, ~0.57M per cell). `score.py` reads both record types.
  The batched prompt differs from the per-sentence one, so the 17-sentence pilot and the batched runs are not the same condition.
- Plan once the quota resets (all cells on the SAME model): 1 request pilot on 10 dev sentences (check the format splits), then T-ours: `ours-5` (6), `noguide-5` (6), `official-5` (6);
  T-release: `official-5` (6), `ours-5` (6). 31 requests = two days at 20 a day. Our model on T-release is not parsed yet (needs the parser session's setup).
