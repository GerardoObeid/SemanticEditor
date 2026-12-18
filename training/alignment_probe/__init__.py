"""Alignment probe (pilot): a small pointer head trained on the frozen hidden states of the sentence
parser (Qwen3-1.7B + the v2 adapter) to say which words of the sentence each graph node comes from.
Nothing of the parser is changed or trained. Run from `training/`:
    python -m alignment_probe.extract --out DIR      (hidden states, once)
    python -m alignment_probe.train --features DIR   (the head, minutes)"""
