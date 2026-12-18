"""Greedy decoding over the kept tokens, the sharded evaluation, and a few examples to read."""

import gc

import torch
import torch.nn.functional as F

from umr_training import devices, distributed

from . import data


@torch.no_grad()
def greedy(head, ids, eos_id, max_new, autocast):
    """Greedy decoding over the kept tokens only. The output layer is applied to ONE position per
    step: generate() would compute the 151k-word scores of the whole prompt (about 3 GB for 6000
    tokens) and run out of memory. Returns the generated token ids (without the end token)."""
    weight = head.weight()
    with autocast():
        out = head.body(input_ids=ids, use_cache=True)
    written = []
    for _ in range(max_new):
        scores = F.linear(out.last_hidden_state[:, -1].to(weight.device), weight)
        token = head.keep[int(scores.argmax(-1))]
        if token == eos_id:
            break
        written.append(token)
        step = torch.tensor([[token]], device=ids.device)
        with autocast():
            out = head.body(input_ids=step, past_key_values=out.past_key_values, use_cache=True)
    return written


def answer_for(run, row, max_new):
    """The model's answer (text) for one sample."""
    ids = data.prompt_ids(run.tokenizer, row, run.args.max_len, run.d.device)
    written = greedy(run.head, ids, run.tokenizer.eos_token_id, max_new, run.autocast)
    return run.tokenizer.decode(written, skip_special_tokens=True)


def evaluate(run, rows, name):
    """Greedy decoding of every sample, split over the processes. Returns (scores per link type,
    predictions sorted by document and sentence)."""
    mine = rows[run.d.rank :: run.d.world]
    predictions = []
    for i, row in enumerate(mine):
        if i % 10 == 0:
            distributed.say(
                run.d, f"[decode {name}] {i}/{len(mine)} samples per process", flush=True
            )
        item = {"set": name, "doc_id": row["doc_id"], "sent": row["sent"]}
        if row.get("subset"):
            item["subset"] = row["subset"]
        item["gold"] = row["completion"]
        item["prediction"] = answer_for(run, row, run.args.max_new)
        predictions.append(item)
    gathered = distributed.gather_objects(run.d, predictions)
    everything = [item for part in gathered for item in part]
    everything.sort(key=lambda x: (x["doc_id"], x["sent"]))
    return data.link_scores(everything), everything


def show_examples(run, tag, n=3):
    """Decode a few fixed dev samples on the main process and print them (the others wait)."""
    if run.d.main:
        _print_examples(run, tag, n)
    distributed.barrier(run.d)


def _print_examples(run, tag, n):
    """= found in the gold, - gold link missing, + extra link: to see by eye how the model does."""
    run.model.eval()
    dev = run.dev
    picks = sorted({round(i * (len(dev) - 1) / max(n - 1, 1)) for i in range(n)}) if dev else []
    for i in picks:
        row = dev[i]
        gold = data.links(row["completion"])
        found = data.links(answer_for(run, row, min(run.args.max_new, 250)))
        head = f"--- [{tag}] dev {row['doc_id']} sentence {row['sent']}"
        print(
            f"{head}: {len(gold & found)} of {len(gold)} gold links found, {len(found - gold)} extra"
        )
        print_marked("=", gold & found)
        print_marked("- missing", gold - found)
        print_marked("+ extra", found - gold)
    devices.free_memory(run.d.device)
    run.model.train()


def print_marked(mark, items):
    for item in sorted(items)[:10]:
        print(f"   {mark} {item}", flush=True)
