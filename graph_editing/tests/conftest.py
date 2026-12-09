"""Test setup: puts the repository root on the import path so the tests can `import graph_editing`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
