"""A very small local language model that writes a few words (or one sentence) on request.

Used by `execute.py` to rewrite the words an edit changes. Greedy decoding, no thinking, a short reply.
The model is read from the local Hugging Face cache; nothing is sent anywhere.

    writer = QwenWriter("Qwen/Qwen3-0.6B")
    writer(system, user)  ->  the model's reply, stripped
"""

import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")


class QwenWriter:
    def __init__(self, model_id="Qwen/Qwen3-0.6B", max_new_tokens=24):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.model_id, self.max_new_tokens = model_id, max_new_tokens
        self.device = "mps" if torch.backends.mps.is_available() else "cpu"
        dtype = torch.float16 if self.device == "mps" else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForCausalLM.from_pretrained(model_id, dtype=dtype).to(self.device)
        self.model.eval()

    def __call__(self, system, user, max_new_tokens=None, shots=()):
        """`shots` are (user, reply) pairs shown before the real request, as earlier turns."""
        import torch

        messages = [{"role": "system", "content": system}]
        for shot_user, shot_reply in shots:
            messages += [
                {"role": "user", "content": shot_user},
                {"role": "assistant", "content": shot_reply},
            ]
        messages.append({"role": "user", "content": user})
        prompt = self.tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
        )
        batch = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        with torch.no_grad():
            out = self.model.generate(
                **batch,
                max_new_tokens=max_new_tokens or self.max_new_tokens,
                do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id,
            )
        reply = self.tokenizer.decode(
            out[0][batch["input_ids"].shape[1] :], skip_special_tokens=True
        )
        return reply.strip()


def as_llm(writer, max_new_tokens=60):
    """The writer as the `llm(prompt) -> str` that the router calls when it is unsure which tool a request
    needs (routing/router.py: a closed choice among the best candidates, one line per change)."""
    system = "You decide which kind of edit a request asks for. Follow the answer format exactly."
    return lambda prompt: writer(system, prompt, max_new_tokens=max_new_tokens)
