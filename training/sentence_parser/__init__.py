"""Sentence parser: Qwen3 + LoRA that writes the UMR graph (PENMAN) of one sentence.

Run the modules from the `training/` folder: `python -m sentence_parser.train --help`."""

import os

# Less memory fragmentation on long runs (read when CUDA starts; harmless without a GPU).
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
