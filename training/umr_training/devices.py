"""Device and precision choices, in one place, for every trainer.

On Kaggle (T4 or P100) the GPU has no native bf16: mixed precision is fp16 with a gradient scaler.
On Ampere or newer it is bf16 (no scaler). On a Mac (MPS) or a CPU everything is fp32."""

import contextlib
import gc

import torch


def pick_device(requested="", local_rank=0):
    """'' -> the process's CUDA device if there is a GPU, else mps, else cpu. Anything else is used as given."""
    if requested:
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device(f"cuda:{local_rank}")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def amp_mode(device, precision="auto"):
    """None (fp32), 'bf16' or 'fp16'. auto: Ampere or newer -> bf16; older CUDA (T4, P100) -> fp16;
    MPS and CPU -> fp32."""
    if device.type != "cuda" or precision == "fp32":
        return None
    if precision in ("bf16", "fp16"):
        return precision
    return "bf16" if torch.cuda.get_device_capability(device)[0] >= 8 else "fp16"


def autocast(device, mode):
    """The autocast context for `mode` (see amp_mode); a no-op when mode is None."""
    if mode is None or device.type != "cuda":
        return contextlib.nullcontext()
    return torch.autocast("cuda", dtype=torch.bfloat16 if mode == "bf16" else torch.float16)


def grad_scaler(device, mode):
    """A GradScaler for fp16 on CUDA (it does nothing otherwise)."""
    return torch.amp.GradScaler("cuda", enabled=(device.type == "cuda" and mode == "fp16"))


def weights_dtype(device, mode):
    """dtype of the frozen base weights: half precision on CUDA when mixed precision is on, else fp32."""
    if device.type == "cuda" and mode is not None:
        return torch.bfloat16 if mode == "bf16" else torch.float16
    return torch.float32


def gpu_report():
    """[(name, total memory in GB)] of the visible GPUs (empty without CUDA)."""
    return [
        (
            torch.cuda.get_device_name(i),
            round(torch.cuda.get_device_properties(i).total_memory / 2**30, 1),
        )
        for i in range(torch.cuda.device_count())
    ]


def peak_memory_gb(device):
    """Peak memory allocated on this device in GB (0 when the device does not report it)."""
    return torch.cuda.max_memory_allocated(device) / 2**30 if device.type == "cuda" else 0.0


def free_memory(device):
    """Release cached accelerator memory. Call it around evaluation decoding, not inside the training
    loop: on CUDA, emptying the cache every few steps only forces re-allocations."""
    gc.collect()
    if device.type == "mps":
        torch.mps.empty_cache()
    elif device.type == "cuda":
        torch.cuda.empty_cache()
