"""Constants shared by every experiment of comparison/. Change a value here, never inside an experiment."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = 0                                  # single-seed rule (CLAUDE.md)
SEVERITIES = (0.05, 0.10, 0.25, 0.50)     # share of eligible sentences perturbed (experiment 01)
BOOTSTRAP_DRAWS = 2000                    # paired bootstrap over DOCUMENTS
RUN_DATE = os.environ.get("COMPARISON_DATE", "2026-12-10")
RESULTS = ROOT / "comparison" / "results" / RUN_DATE

# Frozen TGF weights (pooled over release gold, v1 and v2, evaluation/tgf/results/full.json)
FROZEN_WEIGHTS_FILE = ROOT / "evaluation/tgf/results/full.json"


def results_dir(experiment):
    """comparison/results/<date>/<experiment>/ (created); the only place an experiment writes to."""
    path = RESULTS / experiment
    path.mkdir(parents=True, exist_ok=True)
    return path
