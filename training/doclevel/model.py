"""The model: Qwen with LoRA adapters, and the loss over the reduced output vocabulary."""

import torch
import torch.nn.functional as F
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM

from umr_training import devices, distributed

LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def load_model(model_id, rank_r, device, amp):
    """The base model (half precision on GPU) with LoRA adapters trained in fp32."""
    base = AutoModelForCausalLM.from_pretrained(model_id, dtype=devices.weights_dtype(device, amp))
    base = base.to(device)
    base.gradient_checkpointing_enable()
    base.enable_input_require_grads()
    config = LoraConfig(
        r=rank_r,
        lora_alpha=2 * rank_r,
        lora_dropout=0.05,
        target_modules=LORA_TARGETS,
        task_type="CAUSAL_LM",
    )
    model = get_peft_model(base, config)
    for p in trainable(model):
        p.data = p.data.float()
    return model


def trainable(model):
    return [p for p in model.parameters() if p.requires_grad]


def sync_adapters(d, model):
    """Every process starts from the main process's LoRA initialisation."""
    distributed.broadcast_params(d, trainable(model))


class ReducedHead:
    """The output layer restricted to the kept token ids (about 11,000 of Qwen's 151,000)."""

    def __init__(self, model, keep_ids):
        self.keep = sorted(keep_ids)
        self.lm_head = model.base_model.model.lm_head
        self.body = model.base_model.model.model
        vocab = model.config.vocab_size
        self.remap = torch.full((vocab,), -100, dtype=torch.long)
        self.remap[torch.tensor(self.keep)] = torch.arange(len(self.keep))

    def weight(self):
        """The rows of the output matrix of the kept tokens."""
        w = self.lm_head.weight
        return w[torch.tensor(self.keep, device=w.device)]

    def loss(self, ids, labels, mask):
        """Cross-entropy on the answer tokens only: scores are computed at those positions, over
        the kept tokens, not at every position over 151k words (that is the memory)."""
        if mask.all():
            mask = None  # no padding: the attention can use the light causal kernel
        hidden = self.body(input_ids=ids, attention_mask=mask).last_hidden_state
        target = labels.to(hidden.device)[:, 1:]
        answer = target != -100
        w = self.lm_head.weight
        wanted = self.remap.to(w.device)[target[answer].to(w.device)]
        inside = wanted >= 0
        states = hidden[:, :-1][answer].to(w.device)
        logits = F.linear(states, self.weight()).float()
        return F.cross_entropy(logits[inside], wanted[inside])
