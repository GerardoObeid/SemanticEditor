"""Stage 3: the document-level model (Qwen3-1.7B + LoRA). One call per sentence; the prompt is built
as in training (last `window` sentences in full, `entity_window` older ones as entity nodes).
Only the tokens of the training answers and of this document's prompts may be written
(keep_tokens.json comes with the adapter).
"""

import json
from pathlib import Path
from ._paths import ROOT


class DocModel:
    def __init__(self, cfg):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        from peft import PeftModel

        self.cfg, self.torch = cfg, torch
        self.device = (
            "cuda"
            if torch.cuda.is_available()
            else ("mps" if torch.backends.mps.is_available() else "cpu")
        )
        self.tok = AutoTokenizer.from_pretrained(cfg["base"])
        m = AutoModelForCausalLM.from_pretrained(
            cfg["base"], torch_dtype=torch.float16 if self.device == "cuda" else torch.float32
        )
        self.model = PeftModel.from_pretrained(m, str(ROOT / cfg["adapter"])).to(self.device).eval()
        self.keep = set(json.load(open(ROOT / cfg["keep_tokens"])))

    def generate(self, prompts):
        """prompts: [(sentence_no, prompt)] -> [(sentence_no, text of link lines)]"""
        torch, tok = self.torch, self.tok
        out = []
        for n, p in prompts:
            keep = self.keep | set(tok(p, add_special_tokens=False)["input_ids"])
            allow = torch.zeros(self.model.config.vocab_size, dtype=torch.bool)
            allow[torch.tensor(sorted(keep))] = True

            class Allow(__import__("transformers").LogitsProcessor):
                def __call__(self, input_ids, scores):
                    return scores.masked_fill(~allow.to(scores.device), float("-inf"))

            ids = tok(p, add_special_tokens=False, return_tensors="pt")["input_ids"][
                :, -int(self.cfg["max_len"]) :
            ].to(self.device)
            with torch.no_grad():
                g = self.model.generate(
                    input_ids=ids,
                    max_new_tokens=int(self.cfg["max_new_tokens"]),
                    do_sample=False,
                    pad_token_id=tok.pad_token_id,
                    logits_processor=__import__("transformers").LogitsProcessorList([Allow()]),
                )
            out.append((n, tok.decode(g[0, ids.shape[1] :], skip_special_tokens=True)))
            if self.device == "mps":
                torch.mps.empty_cache()
        return out
