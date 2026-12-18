"""Joint parser (experiment): the sentence parser (Qwen3 + LoRA) trained with a second loss, the
alignment head (alignment_probe.span.SpanHead) reading the hidden states of layer 16. Same data,
recipe and trainer as sentence_parser (not changed); the head and the LoRA weights learn together.

Run from `training/`: `python -m joint_parser.train --help`."""

import os

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
