"""The project's rule-based word aligner (pipeline/aligner.py), imported by path.

`align(graph, text)` returns {variable: (first word, last word)}, 1-based over text.split(), with
(0, 0) for a node that has no word.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))

import aligner  # noqa: E402


def align(graph, text):
    return aligner.align(graph, text)
