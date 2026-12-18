"""Puts the project code on sys.path (the dataset tools and the trainers are plain scripts, not
packages)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (
    ROOT / "training",  # umr_training, sentence_parser, doclevel
    ROOT / "pipeline",  # aligner.py
    ROOT / "dataset" / "code" / "gate",
    ROOT / "dataset" / "code" / "doclevel",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

# the v2 document exporter (export_doc_umr.py): appended, so its other scripts never shadow the above
_v2 = str(ROOT / "dataset" / "code" / "v2")
if _v2 not in sys.path:
    sys.path.append(_v2)
