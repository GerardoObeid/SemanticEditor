"""End-of-epoch checkpoints, so a stopped session (Kaggle stops one after 12 hours) can go on.

State = the trainable weights, the optimizer, the scheduler, the scaler, the epoch and the log. It is
written to a temporary name and renamed, so a stop in the middle never leaves a broken file."""

from pathlib import Path

import torch


def trainable_state(model):
    return {n: p.data.cpu() for n, p in model.named_parameters() if p.requires_grad}


def save(path, epoch, log, model, optimizer, scheduler, scaler):
    """path = the state file (e.g. out/ckpt/state.pt)"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    torch.save(
        {
            "epoch": epoch,
            "log": log,
            "weights": trainable_state(model),
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(),
            "scaler": scaler.state_dict(),
        },
        tmp,
    )
    tmp.replace(path)


def resume(path, model, optimizer, scheduler, scaler, device):
    """Load `path` into the objects. Returns (next epoch, log), or (1, []) when there is no file."""
    path = Path(path)
    if not path.exists():
        return 1, []
    state = torch.load(path, map_location="cpu", weights_only=False)
    for name, p in model.named_parameters():
        if p.requires_grad:
            p.data.copy_(state["weights"][name].to(device))
    optimizer.load_state_dict(state["optimizer"])
    scheduler.load_state_dict(state["scheduler"])
    scaler.load_state_dict(state["scaler"])
    return state["epoch"] + 1, state["log"]
