"""Stage 1: the sentence parser (Qwen3 + LoRA adapter). The model is loaded ONCE.

Decoding is the trainer's constrained decoder (training/sentence_parser/decoding.py): greedy first;
a sentence with no valid graph is retried once with beams. The output vocabulary is the full one
(a request cannot know the sentences in advance). Not thread-safe by itself: the lock is here."""

import dataclasses
import threading
import time

from ._paths import ROOT
from .sentences import words


class SentenceParser:
    def __init__(self, cfg):
        from sentence_parser import data, decoding, model as model_lib
        from sentence_parser.config import Config
        from umr_training import devices
        from umr_training.graphs import Inventory

        self.cfg = cfg
        self.lock = threading.Lock()
        self.ready = False
        self._data, self._decoding, self._config = data, decoding, Config
        requested = cfg.get("device", "auto")
        self.device = devices.pick_device("" if requested == "auto" else requested)
        self.amp = devices.amp_mode(self.device)
        self.torch_device_type = self.device.type
        self.tok, self.model = model_lib.load_for_inference(
            ROOT / cfg["adapter"], self.device, self.amp, cfg.get("base", "")
        )
        self.inv = Inventory(ROOT / cfg["inventory"])
        self.aligner = None
        if cfg.get("align"):  # the rule-based aligner: the default, and the fallback of the head
            import aligner

            self.aligner = aligner
        self.align_head = None
        if cfg.get("align_head"):
            from .align_head import AlignHead

            self.align_head = AlignHead(self, cfg["align_head"])
        from check import check

        self.check = check
        self._free_memory = devices.free_memory
        self.ready = True

    def _decode(self, texts, beams, max_new):
        gen_batch = int(self.cfg.get("gen_batch", 16 if self.device.type == "cuda" else 4))
        cfg = dataclasses.replace(
            self._config(), gen_batch=gen_batch, max_new_tokens=max_new, beams=beams
        )
        examples = self._data.prompt_examples(self.tok, texts)
        _, graphs, _ = self._decoding.generate(
            self.model, self.tok, examples, cfg, self.device, self.inv, self.amp
        )
        return graphs

    def parse(self, sentences):
        """One dict per sentence: graph (None if no valid graph), valid, gate_issues, tokens, align,
        seconds_per_sentence."""
        started = time.time()
        with self.lock:
            graphs = self._decode(sentences, 1, int(self.cfg["max_new_tokens"]))
            retried = set()
            for i, graph in enumerate(graphs):
                if graph is None:  # one retry with beams, only for the invalid ones
                    retried.add(i)
                    retry = self._decode(
                        [sentences[i]],
                        int(self.cfg["retry_beams"]),
                        int(self.cfg["retry_max_new_tokens"]),
                    )
                    graphs[i] = retry[0]
            spans = self._head_spans(sentences, graphs)
            self._free_memory(self.device)
        results = [
            self._result(s, g, spans[i] if spans else None)
            for i, (s, g) in enumerate(zip(sentences, graphs))
        ]
        seconds = round((time.time() - started) / max(len(sentences), 1), 2)
        for i, result in enumerate(results):
            result["seconds_per_sentence"] = seconds
            result["beam_retry"] = i in retried  # greedy gave no valid graph, beams were tried
        return results

    def _head_spans(self, sentences, graphs):
        """{variable: [first, last]} per sentence from the alignment head (None entries where it
        could not run); None when there is no head or it failed (the rules take over)."""
        if not self.align_head:
            return None
        try:
            return self.align_head.align(sentences, graphs, [words(s) for s in sentences])
        except Exception as e:  # never lose the graphs because of the alignment
            print(f"[align head] failed, using the rules: {str(e)[:80]}", flush=True)
            return None

    def _result(self, sentence, graph, head_spans=None):
        tokens = words(sentence)
        issues = list(self.check(graph)) if graph else ["no_valid_graph"]
        align, source = None, None
        if head_spans:
            align = [[v, a, b] for v, (a, b) in head_spans.items()]
            source = "head"
        elif graph and self.aligner:
            try:
                spans = self.aligner.align(graph, " ".join(tokens))
                align = [[v, a, b] for v, (a, b) in spans.items()]
                source = "rules"
            except Exception:
                align = None
        if align:  # by position in the sentence, unaligned nodes ([0, 0]) last; ties keep the graph order
            align.sort(key=lambda r: (r[1] == 0, r[1], r[2]))
        return {
            "graph": graph,
            "valid": graph is not None,
            "gate_issues": issues,
            "tokens": tokens,
            "align": align,
            "align_source": source,
        }
