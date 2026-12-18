"""Greedy decoding of windows (only the allowed output tokens may be written; there is no bracket
constraint across a whole window) and the sentence-level scores of the result."""

import torch
from transformers import LogitsProcessorList

from sentence_parser import scores
from sentence_parser.decoding import Allow, left_padded
from sentence_parser.model import find_head, set_reduced
from umr_training import devices, distributed
from umr_training.metrics import select

from .data import split_answer


def decode_batch(model, tok, batch, cfg, device, amp):
    ids, mask, longest = left_padded(batch, tok.pad_token_id)
    chain = []
    head = find_head(model)
    if head is not None:
        chain.append(Allow(head.allowed, [e["prompt"] for e in batch], model.config.vocab_size, device))
    with devices.autocast(device, amp):
        out = model.generate(
            input_ids=ids.to(device),
            attention_mask=mask.to(device),
            max_new_tokens=cfg.max_new_tokens,
            do_sample=False,
            num_beams=1,
            eos_token_id=tok.eos_token_id,
            pad_token_id=tok.pad_token_id,
            logits_processor=LogitsProcessorList(chain),
            repetition_penalty=1.0,
        )
    return tok.batch_decode(out[:, longest:], skip_special_tokens=True)


@torch.no_grad()
def generate(model, tok, examples, cfg, device, amp, label=""):
    """Generated text of every window, in order."""
    model.eval()
    tok.padding_side = "left"
    set_reduced(model, False)
    texts = [None] * len(examples)
    try:
        order = sorted(range(len(examples)), key=lambda i: len(examples[i]["prompt"]))
        for start in range(0, len(order), cfg.gen_batch):
            idx = order[start : start + cfg.gen_batch]
            for i, text in zip(idx, decode_batch(model, tok, [examples[i] for i in idx], cfg, device, amp)):
                texts[i] = text
            if label:
                print(f"[decode {label}] {min(start + cfg.gen_batch, len(order))}/{len(order)} windows", flush=True)
    finally:
        set_reduced(model, True)
    return texts


def generate_all(d, model, tok, examples, cfg, device, amp, label=""):
    mine = distributed.shard(d, range(len(examples)), equal=False)
    part = generate(model, tok, [examples[i] for i in mine], cfg, device, amp, label)
    texts = [None] * len(examples)
    for idx, got in distributed.gather_objects(d, (mine, part)):
        for i, t in zip(idx, got):
            texts[i] = t
    return texts


def sentence_results(examples, texts, inv):
    """Per window: (raw graphs, constrained graphs, segments) of its sentences."""
    out = []
    for ex, text in zip(examples, texts):
        segments = split_answer(text, len(ex["uids"]))
        pairs = [select([s], inv) if s else (None, None) for s in segments]
        out.append(([p[0] for p in pairs], [p[1] for p in pairs], segments))
    return out


def score_windows(examples, texts, inv):
    """(scores over all sentences, per-window results)."""
    results = sentence_results(examples, texts, inv)
    raw = [g for r in results for g in r[0]]
    constrained = [g for r in results for g in r[1]]
    golds = [g for ex in examples for g in ex["golds"]]
    res = scores.score_split(raw, constrained, golds, inv)
    res["windows"] = {
        "n": len(examples),
        "sentences": len(golds),
        "answered": round(sum(s is not None for r in results for s in r[2]) / max(len(golds), 1), 4),
    }
    return res, results
