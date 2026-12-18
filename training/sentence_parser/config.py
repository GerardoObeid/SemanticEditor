"""The options of one training run (the settings of the chosen parser are the defaults)."""

import dataclasses
from dataclasses import dataclass


@dataclass
class Config:
    """Everything a run needs. Defaults = the run of 2026-12-05 (Qwen3-1.7B, LoRA r32, modal data,
    reduced output vocabulary, greedy decoding)."""

    data_dir: str = ""  # folder with train.jsonl, dev.jsonl, ours_test.jsonl, inventory.jsonl
    out_dir: str = ""
    model: str = "Qwen/Qwen3-1.7B"
    epochs: int = 5
    lr: float = 2e-4
    lora_r: int = 32
    lora_dropout: float = 0.05
    batch_size: int = 4
    accum: int = 2  # optimizer step every `accum` batches (per process, see train.py)
    warmup_ratio: float = 0.05
    weight_decay: float = 0.01
    max_len: int = 2048  # prompt + answer tokens; longer training examples are dropped and counted
    max_new_tokens: int = 1100
    gen_batch: int = 16  # sentences decoded together (lower it if decoding runs out of memory)
    beams: int = 1
    seed: int = 0
    max_hours: float = 0.0  # 0 = no limit
    resume: str = ""  # an earlier output folder that holds ckpt/state.pt
    log_every: int = 25  # progress line every this many samples per process
    smoke: bool = False  # 8 train, 2 dev, 2 test samples, 1 epoch
    device: str = ""  # "" = the GPU of the process, else mps, else cpu
    tokenizer: str = ""  # "" = the model's own (see umr_training/hf.py)
    offline: bool = False  # never contact the hub
    attn_impl: str = ""  # "" = library default
    lora_targets: str = ""  # comma separated module names; "" = built-in list
    trust_remote_code: bool = False
    save_every: int = 1  # checkpoint every N epochs (0 = never)
    progress: str = "auto"  # auto | bar | lines
    patience: int = 0  # early stopping on the gold dev Smatch, in epochs (0 = off)
    tensorboard: str = ""  # folder for TensorBoard scalars ("" = none)

    @property
    def lora_alpha(self):
        """LoRA alpha is always twice the rank (r32 -> alpha 64)."""
        return 2 * self.lora_r

    def as_dict(self):
        return {**dataclasses.asdict(self), "lora_alpha": self.lora_alpha}
