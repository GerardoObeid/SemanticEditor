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
        if cfg.get("align"):
            import aligner

            self.aligner = aligner
        from check import check

        self.check = check
        self._free_memory = devices.free_memory
        self.ready = True

    def _decode(self, texts, beams, max_new):
        cfg = dataclasses.replace(self._config(), gen_batch=4, max_new_tokens=max_new, beams=beams)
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
            for i, graph in enumerate(graphs):
                if graph is None:  # one retry with beams, only for the invalid ones
                    retry = self._decode(
                        [sentences[i]],
                        int(self.cfg["retry_beams"]),
                        int(self.cfg["retry_max_new_tokens"]),
                    )
                    graphs[i] = retry[0]
            self._free_memory(self.device)
        results = [self._result(s, g) for s, g in zip(sentences, graphs)]
        seconds = round((time.time() - started) / max(len(sentences), 1), 2)
        for result in results:
            result["seconds_per_sentence"] = seconds
        return results

    def _result(self, sentence, graph):
        tokens = words(sentence)
        issues = list(self.check(graph)) if graph else ["no_valid_graph"]
        align = None
        if graph and self.aligner:
            try:
                spans = self.aligner.align(graph, " ".join(tokens))
                align = [[v, a, b] for v, (a, b) in spans.items()]
            except Exception:
                align = None
        return {
            "graph": graph,
            "valid": graph is not None,
            "gate_issues": issues,
            "tokens": tokens,
            "align": align,
        }
