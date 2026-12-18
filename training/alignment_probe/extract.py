"""Hidden states of the frozen parser for every v2 sentence, teacher forced on the gold graph.

For each sentence: the states of the graph nodes (at the last token of the concept) and the states
of the sentence words (mean of the sub-word tokens of the word), for the chosen layers, plus the
gold span of every node over the stored word tokens (0 = no word, 1-indexed, inclusive).

    python -m alignment_probe.extract --adapter ../models/sentence_parser/2026-12-11_v2/adapter \
        --data ../trainsets/sentence --v2 ../dataset/data/v2/sentences.jsonl --out DIR"""

import argparse
import json
import re
import time
from pathlib import Path

import penman
import torch

from sentence_parser import data as sdata, model as model_lib
from umr_training import devices, jsonl
from umr_training.graphs import _var, canonicalize

NODE = re.compile(r"\((\S+) / ([^\s()]+)")
SPLITS = ("dev", "ours_test", "train")


def node_order(graph):
    g = penman.decode(graph)
    return list(dict.fromkeys(s for s, r, t in g.triples if r == ":instance"))


def word_char_spans(text, words):
    """Character span of every word token in `text` (searched left to right), or None."""
    spans, pos = [], 0
    for w in words:
        i = text.find(w, pos)
        if i < 0:
            return None
        spans.append((i, i + len(w)))
        pos = i + len(w)
    return spans


def last_token(offsets, start, end):
    """Index of the last token that overlaps the character span [start, end)."""
    hit = [i for i, (a, b) in enumerate(offsets) if a < end and b > start and b > a]
    return hit[-1] if hit else None


def mean_tokens(offsets, start, end):
    return [i for i, (a, b) in enumerate(offsets) if a < end and b > start and b > a]


def locate(text, tokens, graph, tok):
    """What the head needs for one sentence and one graph: token ids (prompt + canonical graph + end),
    the position of every node (last token of its concept), the token positions of every word, and the
    variables of the graph in node order. None when a word cannot be found in the text or a node in
    the canonical graph."""
    prompt_text = sdata.prompt_for(text)
    offset = len(prompt_text) - len(text) - len("\nGraph:\n")
    spans = word_char_spans(text, tokens)
    if spans is None:
        return None
    canon = canonicalize(graph)
    p = tok(prompt_text, add_special_tokens=False, return_offsets_mapping=True)
    a = tok(canon, add_special_tokens=False, return_offsets_mapping=True)
    ids = p["input_ids"] + a["input_ids"] + [tok.eos_token_id]
    order = node_order(graph)
    where = {m.group(1): m for m in NODE.finditer(canon)}
    node_pos = []
    for i in range(len(order)):
        m = where.get(_var(i))
        pos = last_token(a["offset_mapping"], m.start(2), m.end(2)) if m else None
        if pos is None:
            return None
        node_pos.append(len(p["input_ids"]) + pos)
    word_pos = [mean_tokens(p["offset_mapping"], offset + s, offset + e) for s, e in spans]
    if any(not w for w in word_pos):
        return None
    return {"ids": ids, "node_pos": node_pos, "word_pos": word_pos, "order": order}


def build(row, v2row, tok):
    """`locate` plus the gold span of every node (from the v2 alignment), or None."""
    found = locate(row["text_raw"], v2row["tokens"], row["graph"], tok)
    if found is None:
        return None
    found["labels"] = [v2row["alignment"].get(var, [0, 0]) for var in found["order"]]
    return found


@torch.no_grad()
def hidden(model, ids, layers, device):
    # right padded to a multiple of 32 (few distinct shapes: the MPS allocator keeps one buffer per
    # shape); the real tokens do not see the padding
    n = -(-len(ids) // 32) * 32
    padded = torch.tensor([ids + [0] * (n - len(ids))], device=device)
    mask = torch.tensor([[1] * len(ids) + [0] * (n - len(ids))], device=device)
    out = model(input_ids=padded, attention_mask=mask, output_hidden_states=True)
    return [out.hidden_states[l][0].float().cpu() for l in layers]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--v2", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--layers", default="16,22,-1")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--splits", default="dev,ours_test,train")
    ap.add_argument("--start", type=int, default=0, help="first row to process (resume)")
    ap.add_argument("--part0", type=int, default=0, help="number of the first shard file")
    ap.add_argument("--shard", type=int, default=500, help="save every this many sentences")
    ap.add_argument("--device", default="")
    args = ap.parse_args(argv)
    layers = [int(x) for x in args.layers.split(",")]
    device = devices.pick_device(args.device)
    tok, model = model_lib.load_for_inference(args.adapter, device, None)
    v2 = {r["sent_id"]: r for r in jsonl.read(args.v2)}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for split in args.splits.split(","):
        name = "ours_test" if split == "ours_test" else split
        rows = jsonl.read(Path(args.data) / f"{name}.jsonl")
        rows = rows[: args.limit] if args.limit else rows
        rows = rows[args.start :]
        items, skipped, started, part = [], 0, time.time(), args.part0

        def flush(final=False):
            nonlocal items, part
            if not items and not final:
                return
            name_out = f"{split}.pt" if (final and part == 0 and not args.start) else f"{split}_{part:02d}.pt"
            torch.save({"layers": layers, "items": items, "skipped": skipped}, out / name_out)
            part += 1
            items = []

        for k, row in enumerate(rows, 1):
            b = build(row, v2[row["uid"]], tok)
            if b is None:
                skipped += 1
                continue
            states = hidden(model, b["ids"], layers, device)
            item = {"uid": row["uid"], "labels": b["labels"], "n_words": len(b["word_pos"])}
            item["nodes"] = torch.stack([s[b["node_pos"]] for s in states], 1).half()
            item["words"] = torch.stack(
                [torch.stack([s[w].mean(0) for w in b["word_pos"]]) for s in states], 1
            ).half()
            items.append(item)
            if len(items) >= args.shard:
                flush()
            if k % 100 == 0:
                devices.free_memory(device)
            if k % 50 == 0:
                print(f"[{split}] {k}/{len(rows)} skipped {skipped} {time.time()-started:.0f}s", flush=True)
        flush(final=True)
        print(f"[{split}] done, skipped {skipped}", flush=True)


if __name__ == "__main__":
    main()
