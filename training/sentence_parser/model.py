"""The model: Qwen3 with LoRA adapters on every attention and MLP projection, and an output layer
that only scores the tokens this task uses (the reduced output vocabulary).

The reduced vocabulary (about 11,000 of Qwen's 151,000 tokens) makes the logits of a long example
small. It is used for the loss only: while generating, the full layer is used and a processor
(decoding.py) restricts the tokens that may be written."""

import torch
from peft import LoraConfig, PeftConfig, PeftModel, get_peft_model
from umr_training import devices, hf

TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]
# Qwen3.5 has linear-attention layers (18 of 24) whose projections have other names; Qwen3 has none
# of these modules, so the list changes nothing for it (peft ignores names a model does not have).
TARGET_MODULES += ["in_proj_qkv", "in_proj_z", "out_proj"]
LOW_RANK_WORD_PIECES = 50000  # token ids are roughly ordered by frequency


def load_tokenizer(model_id):
    tok = hf.load_tokenizer(model_id)
    if tok.pad_token_id is None:
        tok.pad_token = tok.eos_token
    return tok


class ReducedHead(torch.nn.Module):
    """Wraps the model's output layer. reduced=True: logits for the kept tokens only ([B, T, K]),
    used for the loss. reduced=False: the normal full logits, used while generating.

    Buffers: `keep` (kept token ids), `remap` (token id -> position in keep, -100 if not kept) and
    `allowed` (bool mask over the vocabulary: the kept tokens)."""

    def __init__(self, linear, keep, vocab_size):
        super().__init__()
        self.linear = linear
        self.reduced = True
        keep = torch.as_tensor(keep, dtype=torch.long)
        remap = torch.full((vocab_size,), -100, dtype=torch.long)
        remap[keep] = torch.arange(len(keep))
        allowed = torch.zeros(vocab_size, dtype=torch.bool)
        allowed[keep] = True
        self.register_buffer("keep", keep, persistent=False)
        self.register_buffer("remap", remap, persistent=False)
        self.register_buffer("allowed", allowed, persistent=False)

    @property
    def weight(self):
        return self.linear.weight

    def forward(self, x):
        weight = self.linear.weight
        return torch.nn.functional.linear(x, weight[self.keep] if self.reduced else weight)

    def targets(self, labels):
        """Labels in the full vocabulary -> positions in the reduced one (-100 stays -100)."""
        return torch.where(
            labels >= 0, self.remap[labels.clamp(min=0)], torch.full_like(labels, -100)
        )


def find_head(model):
    """The ReducedHead of a model, or None when the model has the ordinary output layer."""
    for module in model.modules():
        if isinstance(module, ReducedHead):
            return module
    return None


def set_reduced(model, reduced):
    head = find_head(model)
    if head is not None:
        head.reduced = reduced


def vocab_keep(tok, prompts, completions):
    """Token ids the output layer keeps: every token of the prompts and answers (so any name can be
    copied), the end token, single ASCII characters, the byte pieces (any string can be spelled) and
    the 50,000 most frequent tokens that look like an English word (they also cover the lemmas a
    graph writes)."""
    keep = {tok.eos_token_id}
    for ids in prompts + completions:
        keep.update(ids)
    for i in range(len(tok)):
        piece = tok.decode([i])
        word = piece.lstrip(" ")
        single_char = len(piece) == 1 and piece.isascii()
        english = i < LOW_RANK_WORD_PIECES and word.isascii() and word.isalpha()
        if single_char or piece == "�" or english:
            keep.add(i)
    return keep


def inventory_tokens(tok, inv):
    """Token ids of every PropBank concept and role, with and without a leading space (a graph
    writes "/ abort-01": the token is " abort")."""
    words = list(inv.source_of) + [r for roles in inv.roles_of.values() for r in roles]
    ids = set()
    for word in words:
        ids.update(tok(word, add_special_tokens=False)["input_ids"])
        ids.update(tok(" " + word, add_special_tokens=False)["input_ids"])
    return ids


def keep_tokens(tok, inv, prompts, completions):
    """Sorted token ids of the reduced output vocabulary."""
    return sorted(vocab_keep(tok, prompts, completions) | inventory_tokens(tok, inv))


def load_base(model_id, device, amp):
    """The base model in the weights dtype of this device (half precision on CUDA with mixed
    precision, else fp32)."""
    dtype = devices.weights_dtype(device, amp)
    return hf.load_causal_lm(model_id, dtype)


def add_lora(model, lora_r, lora_alpha, lora_dropout):
    """LoRA adapters, with gradient checkpointing (long batches need it on a 16 GB GPU)."""
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    config = LoraConfig(
        r=lora_r,
        lora_alpha=lora_alpha,
        lora_dropout=lora_dropout,
        task_type="CAUSAL_LM",
        target_modules=hf.lora_targets(TARGET_MODULES),
    )
    return get_peft_model(model, config)


def build_trainable(cfg, keep, device, amp):
    """Base model + reduced head + LoRA on `device`. The adapter weights are fp32 even when the
    base is half precision."""
    model = load_base(cfg.model, device, amp)
    model.lm_head = ReducedHead(model.lm_head, keep, model.config.vocab_size)
    model = add_lora(model, cfg.lora_r, cfg.lora_alpha, cfg.lora_dropout).to(device)
    for p in model.parameters():
        if p.requires_grad:
            p.data = p.data.float()
    return model


def trainable_parameters(model):
    return [p for p in model.parameters() if p.requires_grad]


def load_for_inference(adapter_dir, device, amp, base=""):
    """(tokenizer, model) with a saved adapter, ready to generate. The base model is the one the
    adapter was trained on (read from its config) unless `base` is given. The output layer is the
    ordinary full one: the allowed tokens are restricted while decoding."""
    base = base or PeftConfig.from_pretrained(str(adapter_dir)).base_model_name_or_path
    tok = load_tokenizer(base)
    model = PeftModel.from_pretrained(load_base(base, device, amp), str(adapter_dir))
    return tok, model.to(device).eval()
