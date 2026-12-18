"""Window parser (pilot): Qwen3 + LoRA that writes the UMR graphs of several consecutive sentences of
one document in a single answer. It reuses the library and the trainer of `sentence_parser` without
changing them.

Run from the `training/` folder: `python -m window_parser.train --help`."""

import os

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
