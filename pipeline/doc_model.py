"""Stage 3: the document-level model (Qwen3-1.7B + LoRA). The prompt of every sentence is built as in
training (last `window` sentences in full, `entity_window` older ones as entity nodes). Only the tokens of
the training answers and of the prompt's own text may be written (keep_tokens.json comes with the
adapter).

The prompts do not depend on each other, so they are decoded in batches (left padded, longest last).
When the sentence parser has the same base model, this model does NOT load a second copy: its adapter is
added to the parser's model under the name "doclevel" and switched on while this stage runs (about half
the memory, half the loading time)."""

import json

from ._paths import ROOT

ADAPTER = "doclevel"


class DocModel:
    def __init__(self, cfg, shared=None):
        import torch
        from transformers import AutoTokenizer

        self.cfg, self.torch, self.shared = cfg, torch, None
        self.tok = AutoTokenizer.from_pretrained(cfg["base"])
        if shared is not None and shared.cfg.get("base", "Qwen/Qwen3-1.7B") == cfg["base"]:
            self.shared = shared
            self.model, self.device = shared.model, shared.device
            self.model.load_adapter(str(ROOT / cfg["adapter"]), adapter_name=ADAPTER)
            self.model.set_adapter("default")
        else:
            from peft import PeftModel
            from transformers import AutoModelForCausalLM

            self.device = (
                "cuda"
                if torch.cuda.is_available()
                else ("mps" if torch.backends.mps.is_available() else "cpu")
            )
            m = AutoModelForCausalLM.from_pretrained(
                cfg["base"], dtype=torch.float16 if self.device == "cuda" else torch.float32
            )
            self.model = PeftModel.from_pretrained(m, str(ROOT / cfg["adapter"])).to(self.device)
        self.model.eval()
        self.keep = set(json.load(open(ROOT / cfg["keep_tokens"])))
        self.batch = int(cfg.get("gen_batch", 8 if str(self.device).startswith("cuda") else 4))

    def generate(self, prompts):
        """prompts: [(sentence_no, prompt)] -> [(sentence_no, text of link lines)], same order."""
        if self.shared is None:
            return self._generate(prompts)
        with self.shared.lock:  # the model is shared: nobody may parse sentences meanwhile
            self.model.set_adapter(ADAPTER)
            try:
                return self._generate(prompts)
            finally:
                self.model.set_adapter("default")

    def _generate(self, prompts):
        from sentence_parser.decoding import Allow
        from transformers import LogitsProcessorList

        torch, tok, device = self.torch, self.tok, self.device
        vocab = self.model.config.vocab_size
        base_mask = torch.zeros(vocab, dtype=torch.bool)
        base_mask[torch.tensor(sorted(self.keep))] = True
        max_len = int(self.cfg["max_len"])
        ids = [tok(p, add_special_tokens=False)["input_ids"][-max_len:] for _, p in prompts]
        order = sorted(range(len(prompts)), key=lambda i: len(ids[i]))
        texts = [None] * len(prompts)
        for start in range(0, len(order), self.batch):
            idx = order[start : start + self.batch]
            longest = max(len(ids[i]) for i in idx)
            pad = tok.pad_token_id
            batch = torch.tensor([[pad] * (longest - len(ids[i])) + ids[i] for i in idx])
            mask = torch.tensor([[0] * (longest - len(ids[i])) + [1] * len(ids[i]) for i in idx])
            allow = Allow(base_mask, [ids[i] for i in idx], vocab, device)
            with torch.no_grad():
                out = self.model.generate(
                    input_ids=batch.to(device),
                    attention_mask=mask.to(device),
                    max_new_tokens=int(self.cfg["max_new_tokens"]),
                    do_sample=False,
                    pad_token_id=pad,
                    logits_processor=LogitsProcessorList([allow]),
                )
            for row, i in enumerate(idx):
                texts[i] = tok.decode(out[row, longest:], skip_special_tokens=True)
            if str(device) == "mps":
                torch.mps.empty_cache()
        return [(n, texts[i]) for i, (n, _) in enumerate(prompts)]
