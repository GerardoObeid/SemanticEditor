# 00_common: ground shared by every experiment

- **Question.** None: this folder fixes what must be identical everywhere, so a difference between two experiments can only come from the variable of that experiment.
- **Fixed things.** Seed 0; the test sets (T-ours 311 sentences / 18 documents, T-release 61 / 30); the scorer (`training/umr_training/metrics.py`, owned by the parser session, wrapped once in `scorer.py`); paired bootstrap over documents (`bootstrap.py`); the two guideline texts (`guidelines.py`, with sha256 and word counts).
- **Files.** `config.py` (constants, `results_dir()`), `sets.py` (every set, read in one place), `leakage.py` (normalised-text overlap of each test set with each train/dev pool; exit 1 on any overlap), `scorer.py`, `bootstrap.py`, `guidelines.py`, `mapping.py` (release -> our conventions: only `:wiki` and `:possessor` are converted; the rest is listed in its docstring as a convention gap), `test_common.py`.
- **Commands.** `venv/bin/python comparison/00_common/leakage.py`; `venv/bin/python -m pytest -q comparison/00_common`.
- **Output.** `comparison/results/<date>/00_common/leakage.json`.
- **Code layout.** Folder names start with a digit, so nothing here is imported as a package: every script puts `comparison/00_common` on `sys.path` and imports plain module names.
- **Reproduction check** (`reproduce.py`): the v2 adapter's stored parse of T-ours (copied from the Kaggle run into `results/<date>/00_common/inputs/`) scored by `scorer.py` gives plain Smatch 0.8016 = the run's own number (role-agnostic 0.8089 with the fixed scorer).
