"""Document-level links: LoRA fine-tuning of a Qwen model to write the links of one sentence.

Modules: data (read, encode, batch, score), model (load, LoRA, reduced-vocabulary loss), decode
(greedy decoding over the kept tokens, evaluation), train (the command line)."""
