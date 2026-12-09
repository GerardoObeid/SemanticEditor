"""The parser engine of the service: the sentence parser of `pipeline/` (loaded ONCE), with the
model settings read from serving/models.json (slot `parser`).
Kept as a thin wrapper so the app keeps its names (ParserEngine, ROOT, CONFIG). Decoding is the
trainer's constrained decoder, as in the evaluation. Not thread-safe by itself: the app holds a
lock.
"""

import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from pipeline.sentence_stage import SentenceParser
from pipeline.sentences import words  # same tokeniser as the aligner and the dataset

CONFIG = Path(os.environ.get("SERVING_MODELS", ROOT / "serving" / "models.json"))


class ParserEngine(SentenceParser):
    def __init__(self):
        super().__init__(json.load(open(CONFIG))["parser"])
