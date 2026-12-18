# 06 (final run): our v3, all 200 documents, 15 epochs, new 70/10/20 split (2026-12-16)

Same recipe as the 2,712-sentence arms (Qwen3-1.7B + LoRA r32 alpha 64, dropout 0.05, lr 2e-4, batch 4 x accum 2, warmup 0.05, wd 0.01, seed 0, best epoch by dev Smatch, greedy decoding) except: all documents of `dataset/data/v3/reviewed` (200 documents, 4,362 sentences), 15 epochs (`--epochs 15 --max-hours 10`), and a new split by document.

Split (`splits.json`, made by `make_splits.py`, seed 0): 140 train / 20 dev / 40 test documents = 3,059 / 435 / 868 sentences (70.1 / 10.0 / 19.9 %). A whole document is always in one split. Documents are assigned by a swap search that balances, per split, the share of: sentences, tokens, long sentences (>= 30 words), the five domains (news, stories, encyclopedia, how-to, science), the provenance sets, and the anchors TGF reads (sentences with a negation, a name, a digit in the text, a speech event). All of these are within about 1 point of the target (dev, 20 documents, is the least stable). This split REPLACES the old v2 split (173/9/18 documents): the 8 frozen-test documents of `frozen_40_v0` are not forced into the test. The frozen files are untouched.

Checks: 0 gate failures over the 4,362 graphs (`check_v2`); 0 text or document overlaps with the release test and the release dev; 1 of the 868 test sentences has the same normalised text as a train sentence (not removed); 2 `check-00` in train, 0 in dev and test. The inventory of the run is the release inventory + the 10 `check`/`rend` rolesets (only in that run's copy; `umr_curated/` untouched).

Because the test documents are new, the older arms (v2 adapter, R-big, R-clean, Our_UMR_v2_2712, Our_UMR_v3_2712) cannot be compared on it without caution: several of the new test documents were in THEIR train. Their numbers stay on the old T-ours.

Kaggle (private): dataset `umr-our-v3-all`, kernel `our-v3-all-15ep-sentence-train` (version 1). The notebook also parses the release test (61) with the best adapter. Notebook copy: `our-v3-all-15ep-sentence-train.ipynb`.

## Variant actually launched: 919 documents, 8 epochs (2026-12-16)
The 200-document / 15-epoch kernel above was cancelled in Kaggle (status CANCEL_ACKNOWLEDGED) before it produced results. The run launched instead is `our-v3-919-8ep-sentence-train` (dataset `umr-our-v3-919`, notebook copy in this folder):
- Train = the 140 gold train documents of `splits.json` (3,059 sentences) + 15,987 model-output sentences of the 719 expansion documents (`dataset/data/v3/expansion/model_output`, NOT reviewed, produced by the v2 adapter). Only sentences with a valid graph and no `gate_v2` issue (16,006 of 16,010); 19 more were dropped because their normalised text is in the dev, the test or the release test/dev. 19,046 train sentences in all, 859 documents.
- Dev (20 docs, 435 sentences) and test (40 docs, 868 sentences) are the same GOLD documents as above; model output is never used to evaluate.
- 8 epochs instead of 15: with 7 times more sentences an epoch takes about 75 minutes (estimate from the 2,712-sentence runs, not measured), so 15 epochs (~19 h) do not fit in one Kaggle session; 8 is about 10 h (`--max-hours 10`).
- Caveat for reading the result: 84% of the train is the parser's own earlier output (self-training), so a gain on gold dev/test measures what that adds, and the silver labels carry the v2 adapter's errors. Compare it with a gold-only run on the same split to isolate it.
