"""How the trainers load a Hugging Face model: one place for the options a cluster needs.

    model        a hub id ("Qwen/Qwen3-1.7B") or a LOCAL folder (nothing is downloaded from a folder)
    tokenizer    hub id or folder of the tokenizer when it is not the model's own ("" = the model's)
    offline      never contact the hub (also on when the environment has HF_HUB_OFFLINE=1)
    attn_impl    "" = the library default, else "sdpa", "eager" or "flash_attention_2"
    lora_targets names of the modules that get LoRA ("" = the built-in list of the trainer)
    trust_remote_code  allow the model's own python code (off by default)

The trainers call `configure(...)` once after reading their options; the loaders read it."""

import os
from dataclasses import dataclass, field

from transformers import AutoModelForCausalLM, AutoTokenizer


@dataclass
class Options:
    tokenizer: str = ""
    offline: bool = os.environ.get("HF_HUB_OFFLINE", "") in ("1", "true", "True", "yes")
    attn_impl: str = ""
    lora_targets: list = field(default_factory=list)
    trust_remote_code: bool = False


OPTIONS = Options()


def parse_targets(value):
    """"q_proj,v_proj" or ["q_proj", "v_proj"] -> list ("" or [] -> [])."""
    if isinstance(value, str):
        value = value.split(",")
    return [v.strip() for v in value if v.strip()]


def configure(tokenizer="", offline=None, attn_impl="", lora_targets="", trust_remote_code=False):
    OPTIONS.tokenizer = tokenizer or ""
    if offline is not None:
        OPTIONS.offline = OPTIONS.offline or bool(offline)
    OPTIONS.attn_impl = attn_impl or ""
    OPTIONS.lora_targets = parse_targets(lora_targets or [])
    OPTIONS.trust_remote_code = bool(trust_remote_code)


def load_tokenizer(model_id):
    return AutoTokenizer.from_pretrained(
        OPTIONS.tokenizer or model_id,
        local_files_only=OPTIONS.offline,
        trust_remote_code=OPTIONS.trust_remote_code,
    )


def load_causal_lm(model_id, dtype):
    kwargs = {}
    if OPTIONS.attn_impl:
        kwargs["attn_implementation"] = OPTIONS.attn_impl
    return AutoModelForCausalLM.from_pretrained(
        model_id,
        dtype=dtype,
        local_files_only=OPTIONS.offline,
        trust_remote_code=OPTIONS.trust_remote_code,
        **kwargs,
    )


def lora_targets(default):
    """The configured module names, else the trainer's default list."""
    return OPTIONS.lora_targets or list(default)
