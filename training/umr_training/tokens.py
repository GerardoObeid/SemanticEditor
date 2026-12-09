"""Reduced output vocabulary: the output layer only scores the tokens a task uses (about 11,000 of
Qwen's 151,000), so the logits of a long example are small. While generating, only those tokens (plus
the tokens of the text being processed, so any name can still be copied) may be written."""

import torch
from transformers import LogitsProcessor


def keep_set(tokenizer, prompts, completions):
    """token ids of every prompt and completion, plus the end-of-text token"""
    keep = {tokenizer.eos_token_id}
    for text in list(prompts) + list(completions):
        keep |= set(tokenizer(text, add_special_tokens=False)["input_ids"])
    return keep


class AllowedTokens(LogitsProcessor):
    """Set the score of every token that is not allowed to -inf."""

    def __init__(self, allowed_ids, vocab_size):
        self.mask = torch.zeros(vocab_size, dtype=torch.bool)
        self.mask[torch.tensor(sorted(allowed_ids))] = True

    def __call__(self, input_ids, scores):
        return scores.masked_fill(~self.mask.to(scores.device), float("-inf"))
