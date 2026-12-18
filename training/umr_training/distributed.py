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


def expand_nodelist(text):
    """Host names of a SLURM node list ("gpu[01-03,07],login1" -> gpu01 gpu02 gpu03 gpu07 login1)."""
    hosts, depth, part = [], 0, ""
    for ch in text + ",":
        if ch == "," and depth == 0:
            if part:
                hosts += _expand_part(part)
            part = ""
            continue
        depth += (ch == "[") - (ch == "]")
        part += ch
    return hosts


def _expand_part(part):
    if "[" not in part:
        return [part]
    prefix, rest = part.split("[", 1)
    names = []
    for item in rest.rstrip("]").split(","):
        low, _, high = item.partition("-")
        width = len(low)
        names += [f"{prefix}{i:0{width}d}" for i in range(int(low), int(high or low) + 1)]
    return names


def read_env(environ=None):
    """(rank, world, local) from RANK/WORLD_SIZE/LOCAL_RANK (torchrun, which also covers `srun torchrun`), else
    from SLURM_PROCID/SLURM_NTASKS/SLURM_LOCALID (plain `srun`, one task per GPU), else (0, 1, 0). With SLURM
    and more than one task, MASTER_ADDR (first node of the job) and MASTER_PORT (from the job id) are filled in
    when they are not set."""
    env = os.environ if environ is None else environ
    if "RANK" in env or "WORLD_SIZE" in env:
        keys = (("RANK", 0), ("WORLD_SIZE", 1), ("LOCAL_RANK", 0))
    elif "SLURM_PROCID" in env and int(env.get("SLURM_NTASKS", 1)) > 1:
        keys = (("SLURM_PROCID", 0), ("SLURM_NTASKS", 1), ("SLURM_LOCALID", 0))
        nodes = expand_nodelist(env.get("SLURM_JOB_NODELIST", env.get("SLURM_NODELIST", "")))
        if nodes:
            env.setdefault("MASTER_ADDR", nodes[0])
        env.setdefault("MASTER_PORT", str(10000 + int(env.get("SLURM_JOB_ID", 0)) % 20000))
    else:
        keys = (("RANK", 0), ("WORLD_SIZE", 1), ("LOCAL_RANK", 0))
    return tuple(int(env.get(k, d)) for k, d in keys)


def setup(timeout_hours=3.0, device=""):
    """Read the process ids (see read_env), pick this process's device and, with more than one process,
    start the process group (nccl on GPU, gloo on CPU)."""
    rank, world, local = read_env()
    dev = pick_device(device, local)
    if dev.type == "cuda" and dev.index is not None and dev.index >= torch.cuda.device_count():
        dev = torch.device("cuda:0")  # SLURM bound one GPU to this task: it sees it as cuda:0
    if world > 1 and dev.type == "mps":
        dev = torch.device("cpu")  # gloo cannot move MPS tensors
    if dev.type == "cuda":
        torch.cuda.set_device(dev)
    if world > 1:
        dist.init_process_group(
            "nccl" if dev.type == "cuda" else "gloo",
            rank=rank,
            world_size=world,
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
