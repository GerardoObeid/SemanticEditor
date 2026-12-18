"""Times and hardware of a run, and early stopping.

`RunStats(d)` is made at the start of a run; `summary(log)` gives the `run_stats` section of metrics.json:
start and end time, wall time, GPU name and count, and the per-epoch minutes of training and of the dev decoding,
samples/s and tokens/s (all processes together; tokens are prompt + answer tokens of the examples seen).
`should_stop(log, key, patience)` is the early-stopping rule."""

import datetime
import time

import torch


def hardware(world):
    if torch.cuda.is_available():
        return {"gpus_visible": torch.cuda.device_count(), "gpu_name": torch.cuda.get_device_name(0), "processes": world}
    return {"gpus_visible": 0, "gpu_name": "mps" if torch.backends.mps.is_available() else "cpu", "processes": world}


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


class RunStats:
    def __init__(self, world=1):
        self.started, self.t0, self.hw = now(), time.time(), hardware(world)

    def summary(self, log):
        rows = [
            {k: r[k] for k in ("epoch", "train_minutes", "dev_minutes", "samples_per_s", "tokens_per_s") if k in r}
            for r in log
        ]
        return {
            "started": self.started,
            "ended": now(),
            "wall_minutes": round((time.time() - self.t0) / 60, 1),
            **self.hw,
            "epochs": rows,
        }

    def line(self, log):
        s = self.summary(log)
        return (
            f"[stats] {s['started']} -> {s['ended']} | wall {s['wall_minutes']} min | {s['processes']} process(es) on "
            f"{s['gpu_name']} (visible GPUs {s['gpus_visible']})"
        )


def epoch_speed(samples, tokens, train_seconds):
    """{"samples_per_s", "tokens_per_s"} of one epoch."""
    seconds = max(train_seconds, 1e-9)
    return {"samples_per_s": round(samples / seconds, 2), "tokens_per_s": round(tokens / seconds)}


def should_stop(log, key, patience):
    """True when `patience` > 0 and the score `key` has not improved for `patience` epochs (a tie is not an
    improvement: the first epoch with the best value is the best one)."""
    scored = [r for r in log if key in r]
    if patience <= 0 or not scored:
        return False
    best = max(scored, key=lambda r: (r[key], -r["epoch"]))["epoch"]
    return scored[-1]["epoch"] - best >= patience
