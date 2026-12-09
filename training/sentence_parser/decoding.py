"""Constrained decoding: the text can only be a balanced PENMAN graph, only the output tokens of the
task (plus the tokens of the sentence itself) may be written, and among the beams the first one that
parses and uses only PropBank-allowed roles is chosen.

The main function is `generate(model, tok, examples, cfg, device, inv)`."""

import logging

import torch
from transformers import LogitsProcessor, LogitsProcessorList

from umr_training import devices, distributed
from umr_training.metrics import select

from .model import find_head, set_reduced

# penman warns "Missing target" for every generated graph with a relation without a target; the graph
# is still handled (repair), the warning only floods the log
logging.getLogger("penman").setLevel(logging.ERROR)

EXTRA_TOKEN_IDS = 1024  # the model's output layer is a little wider than the tokenizer


class Allow(LogitsProcessor):
    """Only the kept tokens plus the tokens of each row's own prompt (names to copy) can be written.

    base_mask: bool tensor over the vocabulary. prompts: one list of token ids per row of the
    batch (repeated for every beam of the same sentence)."""

    def __init__(self, base_mask, prompts, vocab_size, device):
        self.mask = base_mask[None, :vocab_size].repeat(len(prompts), 1).to(device)
        for row, ids in enumerate(prompts):
            self.mask[row, torch.tensor(ids, device=device).clamp(max=vocab_size - 1)] = True

    def __call__(self, input_ids, scores):
        return scores.masked_fill(~self.mask[:, : scores.size(1)], float("-inf"))


def bracket_tables(tok):
    """Per token id: net change of the parenthesis depth, lowest depth reached inside the token,
    and whether it contains "(". Built once per tokenizer (about 1 s of Python)."""
    size = len(tok) + EXTRA_TOKEN_IDS
    delta, low, opens = (torch.zeros(size, dtype=torch.long) for _ in range(3))
    special = set(tok.all_special_ids)
    for i in range(len(tok)):
        if i in special:
            continue
        depth = lowest = 0
        for ch in tok.decode([i]):
            if ch == "(":
                depth += 1
                opens[i] = 1
            elif ch == ")":
                depth -= 1
                lowest = min(lowest, depth)
        delta[i], low[i] = depth, lowest
    return delta, low, opens


class Balanced(LogitsProcessor):
    """The generated text can only be a balanced PENMAN graph: no end token before it closes, nothing
    but the end token after, and the depth never goes below zero."""

    _TABLES = {}  # per tokenizer and device

    def __init__(self, tok, prompt_len, device):
        self.prompt_len = prompt_len
        self.eos = tok.eos_token_id
        key = (id(tok), str(device))
        if key not in Balanced._TABLES:
            Balanced._TABLES[key] = tuple(t.to(device) for t in bracket_tables(tok))
        self.delta, self.low, self.opens = Balanced._TABLES[key]

    def __call__(self, input_ids, scores):
        generated = input_ids[:, self.prompt_len :]
        vocab = scores.size(1)
        if generated.size(1) == 0:
            scores[:, self.eos] = float("-inf")
            return scores
        depth = self.delta[generated].sum(1)
        opened = self.opens[generated].sum(1) > 0
        done = opened & (depth == 0)
        scores = scores.masked_fill(self.low[None, :vocab] < -depth[:, None], float("-inf"))
        only_end = torch.full_like(scores, float("-inf"))
        only_end[:, self.eos] = 0
        scores = torch.where(done[:, None], only_end, scores)
        scores[~done, self.eos] = float("-inf")
        return scores


def left_padded(batch, pad_id):
    """(ids, attention mask) of the prompts in `batch`, padded on the left (needed to generate)."""
    longest = max(len(e["prompt"]) for e in batch)
    ids = [[pad_id] * (longest - len(e["prompt"])) + e["prompt"] for e in batch]
    mask = [[0] * (longest - len(e["prompt"])) + [1] * len(e["prompt"]) for e in batch]
    return torch.tensor(ids), torch.tensor(mask), longest


def processors(tok, batch, longest, cfg, model, device):
    """The logits processors of one batch: allowed tokens (when the model has a reduced head),
    then balanced brackets."""
    chain = []
    head = find_head(model)
    if head is not None:
        prompts = [e["prompt"] for e in batch for _ in range(cfg.beams)]
        chain.append(Allow(head.allowed, prompts, model.config.vocab_size, device))
    chain.append(Balanced(tok, longest, device))
    return LogitsProcessorList(chain)


def decode_batch(model, tok, batch, cfg, device, amp):
    """Generated texts of one batch: cfg.beams strings per example, in order."""
    ids, mask, longest = left_padded(batch, tok.pad_token_id)
    chain = processors(tok, batch, longest, cfg, model, device)
    with devices.autocast(device, amp):
        out = model.generate(
            input_ids=ids.to(device),
            attention_mask=mask.to(device),
            max_new_tokens=cfg.max_new_tokens,
            do_sample=False,
            num_beams=cfg.beams,
            num_return_sequences=cfg.beams,
            eos_token_id=tok.eos_token_id,
            pad_token_id=tok.pad_token_id,
            logits_processor=chain,
            repetition_penalty=1.0,
        )
    return tok.batch_decode(out[:, longest:], skip_special_tokens=True)


@torch.no_grad()
def generate(model, tok, examples, cfg, device, inv, amp=None, label=""):
    """Parse every example with greedy decoding (or beam search when cfg.beams > 1).

    examples: dicts with "prompt" (token ids). cfg: any object with gen_batch, max_new_tokens and
    beams. inv: umr_training.graphs.Inventory. amp: None, "bf16" or "fp16" (autocast mode; None
    for fp32). label: when given, a progress line is printed after each batch.
    Returns (raw, constrained, texts), three lists in the order of `examples`:
      raw          the top beam if it is a strictly valid graph as generated, else None
      constrained  the first beam that parses (missing closing brackets are added) and uses only
                   PropBank-allowed roles; else the first parseable beam; else None
      texts        the generated text of the top beam"""
    model.eval()
    tok.padding_side = "left"
    set_reduced(model, False)
    try:
        return _generate(model, tok, examples, cfg, device, inv, amp, label)
    finally:
        set_reduced(model, True)


def _generate(model, tok, examples, cfg, device, inv, amp, label):
    raw, constrained, texts = ([None] * len(examples) for _ in range(3))
    order = sorted(range(len(examples)), key=lambda i: len(examples[i]["prompt"]))
    for start in range(0, len(order), cfg.gen_batch):
        idx = order[start : start + cfg.gen_batch]
        decoded = decode_batch(model, tok, [examples[i] for i in idx], cfg, device, amp)
        for j, i in enumerate(idx):
            beams = [d.strip() for d in decoded[j * cfg.beams : (j + 1) * cfg.beams]]
            texts[i] = decoded[j * cfg.beams]
            raw[i], constrained[i] = select(beams, inv)
        if label:
            done = min(start + cfg.gen_batch, len(order))
            print(f"[decode {label}] {done}/{len(order)} sentences", flush=True)
    return raw, constrained, texts


def generate_all(d, model, tok, examples, cfg, device, inv, amp=None, label=""):
    """Data parallel: every process decodes its share of the examples; the shares are gathered, so
    every process returns the full lists in the original order."""
    mine = distributed.shard(d, range(len(examples)), equal=False)
    part = generate(model, tok, [examples[i] for i in mine], cfg, device, inv, amp, label)
    parts = distributed.gather_objects(d, (mine, *part))
    raw, constrained, texts = ([None] * len(examples) for _ in range(3))
    for idx, r, c, t in parts:
        for k, i in enumerate(idx):
            raw[i], constrained[i], texts[i] = r[k], c[k], t[k]
    return raw, constrained, texts
