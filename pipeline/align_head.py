"""Alignments from a small head that reads the sentence parser's own hidden states.

For a sentence and its graph the parser model runs ONE forward pass (no generation) over the first
`layer` layers only; the head then gives every node a span of words (the words of
`pipeline/sentences.words`, 1-indexed, inclusive, [0, 0] = no word). It replaces the rule-based
aligner (`aligner.py`) when `align_head` is set in serving/models.json."""

import json

import torch

from ._paths import ROOT


class _Stop(Exception):
    pass


class AlignHead:
    def __init__(self, parser, cfg):
        from alignment_probe.span import SpanHead

        folder = ROOT / cfg["dir"]
        self.conf = json.load(open(folder / "config.json"))
        self.parser, self.layer = parser, int(self.conf["layer_hidden_state_index"])
        self.head = SpanHead(
            self.conf["dim"], self.conf["hidden"], 0.0, self.conf["max_len"], self.conf["ctx"]
        )
        self.head.load_state_dict(torch.load(folder / "head.pt", map_location="cpu"))
        self.head.eval()
        self.batch = int(cfg.get("batch", 8))

    def _layers(self):
        """The decoder layers of the (possibly LoRA-wrapped) model."""
        m = self.parser.model
        for part in ("base_model", "model", "model", "layers"):
            m = getattr(m, part)
        return m

    @torch.no_grad()
    def _states(self, batch):
        """[B, T, D] hidden states after `layer` layers (right padded batch of id lists); the forward
        pass is stopped there, the remaining layers do not run."""
        model, device = self.parser.model, self.parser.device
        n = -(-max(len(i) for i in batch) // 32) * 32
        ids = torch.tensor([i + [0] * (n - len(i)) for i in batch], device=device)
        mask = torch.tensor([[1] * len(i) + [0] * (n - len(i)) for i in batch], device=device)
        holder = []

        def grab(_module, _inputs, output):
            holder.append(output[0] if isinstance(output, tuple) else output)
            raise _Stop

        hook = self._layers()[self.layer - 1].register_forward_hook(grab)
        try:
            model(input_ids=ids, attention_mask=mask)
        except _Stop:
            pass
        finally:
            hook.remove()
        return holder[0].float().cpu()

    def align(self, texts, graphs, tokens):
        """One {variable: [first, last]} per sentence (None where the sentence has no graph or the
        words cannot be located). Variables are the ones of the graph given."""
        from alignment_probe.extract import locate

        tok = self.parser.tok
        found = [
            locate(t, w, g, tok) if g else None for t, g, w in zip(texts, graphs, tokens)
        ]
        out = [None] * len(texts)
        todo = sorted((i for i, f in enumerate(found) if f), key=lambda i: len(found[i]["ids"]))
        for start in range(0, len(todo), self.batch):
            idx = todo[start : start + self.batch]
            states = self._states([found[i]["ids"] for i in idx])
            for row, i in enumerate(idx):
                f = found[i]
                h = states[row]
                nodes = h[f["node_pos"]]
                words = torch.stack([h[w].mean(0) for w in f["word_pos"]])
                with torch.no_grad():
                    logits, s, e = self.head(nodes, words)
                best = logits.argmax(1)
                spans = [
                    [0, 0] if int(c) == 0 else [int(s[c - 1]), int(e[c - 1])] for c in best
                ]
                out[i] = dict(zip(f["order"], spans))
        return out
