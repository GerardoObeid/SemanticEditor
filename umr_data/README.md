# umr_data: the English UMR release (not uploaded)

`data/` holds the English files of the public UMR release (`https://github.com/umr4nlp/umr-data`, licence CC BY-SA 4.0) and `processed_splits/` (the same sentences as JSON). The data is git-ignored: this folder keeps only the scripts that fetch and prepare it.

Get it again: `python download_dataset.py` (clones the release and writes `data/english/*.umr` and `dataset_manifest.json`), then `python prepare_data.py`.

## What it was used for in this project
1. **The first model.** `umr_curated/` (clean sentences and graphs derived from this release, 1,789 train / 62 dev / 61 test) trained the BART-large baseline: dev Smatch 0.506, test 0.467 (see `docs/BASELINE_ANALYSIS.md`).
2. **The initial annotation of our documents.** That baseline parsed the candidate texts of our own corpus; its graphs were the starting point that the rules, the judge models and the structure gate then repaired (`dataset/README.md`). Our final graphs are no longer the release's, and our conventions differ from it in documented places (`dataset/guidelines/OUR_GUIDELINES.md`).
3. **The alignments.** The rule-based aligner (`pipeline/aligner.py`) was calibrated and scored against the release's human word alignments (node-level F1 0.79; its `evaluate()` in `pipeline/aligner.py` needs this data).
4. **Evidence for the guidelines.** `dataset/guidelines/evidence.py` counts conventions in these files.
