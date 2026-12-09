"""Data-parallel training helpers for processes started by `torchrun` (one process per GPU, the whole
model in each). The same code runs with one process (no process group) and on CPU (gloo, for tests).
"""

import datetime
import os
from dataclasses import dataclass

import torch
import torch.distributed as dist

from .devices import pick_device


@dataclass
class Dist:
    rank: int
    world: int
    local: int
    device: torch.device

    @property
    def main(self):
        return self.rank == 0


def setup(timeout_hours=3.0, device=""):
    """Read RANK, WORLD_SIZE and LOCAL_RANK (set by torchrun), pick this process's device and, with
    more than one process, start the process group (nccl on GPU, gloo on CPU)."""
    rank, world, local = (
        int(os.environ.get(k, d)) for k, d in (("RANK", 0), ("WORLD_SIZE", 1), ("LOCAL_RANK", 0))
    )
    dev = pick_device(device, local)
    if world > 1 and dev.type == "mps":
        dev = torch.device("cpu")  # gloo cannot move MPS tensors
    if dev.type == "cuda":
        torch.cuda.set_device(dev)
    if world > 1:
        dist.init_process_group(
            "nccl" if dev.type == "cuda" else "gloo",
            timeout=datetime.timedelta(hours=timeout_hours),
        )
    return Dist(rank, world, local, dev)


def teardown(d):
    if d.world > 1 and dist.is_initialized():
        dist.destroy_process_group()


def say(d, *args, **kwargs):
    """print on the main process only"""
    if d.main:
        print(*args, **kwargs)


def barrier(d):
    if d.world > 1:
        dist.barrier()


def broadcast_params(d, params):
    """every process starts from the main process's values (LoRA is initialised at random)"""
    if d.world > 1:
        for p in params:
            dist.broadcast(p.data, 0)


def average_gradients(d, params):
    """Mean of the gradients over the processes, in one flat all-reduce. Call it BEFORE unscaling a
    GradScaler, so an fp16 overflow on one GPU is seen by all."""
    if d.world == 1:
        return
    flat = torch.cat(
        [p.grad.flatten() if p.grad is not None else torch.zeros_like(p).flatten() for p in params]
    )
    dist.all_reduce(flat)
    flat /= d.world
    offset = 0
    for p in params:
        n = p.numel()
        p.grad = flat[offset : offset + n].view_as(p).clone()
        offset += n


def shard(d, items, equal=True):
    """The items of this process. equal=True (training): drop the remainder so every process takes the
    same number of steps (a collective call must be made by all). equal=False (evaluation): keep all.
    """
    items = list(items)
    if equal:
        items = items[: len(items) // d.world * d.world]
    return items[d.rank :: d.world]


def gather_objects(d, obj):
    """list of every process's `obj` (a list of one element per process)"""
    if d.world == 1:
        return [obj]
    out = [None] * d.world
    dist.all_gather_object(out, obj)
    return out


def peak_memory_per_process(d, value):
    """[value of process 0, value of process 1, ...] (a float per process, same call on all)"""
    t = torch.zeros(d.world, device=d.device)
    t[d.rank] = value
    if d.world > 1:
        dist.all_reduce(t)
    return [round(x, 1) for x in t.tolist()]
