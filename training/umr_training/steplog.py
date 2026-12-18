"""The history of the optimizer steps of a run: one JSON line per logging point in `train_log.jsonl`
(epoch, step, samples, loss, lr, grad_norm, elapsed_s), and TensorBoard scalars when `--tensorboard DIR` is
given and tensorboard is installed (it is not a requirement: without it a warning is printed and the option is
ignored). Only the main process writes."""

import json
import time
from pathlib import Path


class StepLog:
    def __init__(self, path, tensorboard="", enabled=True):
        self.enabled, self.started, self.writer, self.file = enabled, time.time(), None, None
        if not enabled:
            return
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.file = open(path, "a")
        if tensorboard:
            try:
                from torch.utils.tensorboard import SummaryWriter

                self.writer = SummaryWriter(tensorboard)
            except Exception as error:  # tensorboard missing: keep the jsonl only
                print(f"[warning] --tensorboard ignored ({type(error).__name__}: {error})", flush=True)

    def write(self, **row):
        if not self.enabled:
            return
        row["elapsed_s"] = round(time.time() - self.started, 1)
        self.file.write(json.dumps(row) + "\n")
        self.file.flush()
        if self.writer:
            for key, value in row.items():
                if key not in ("epoch", "step", "elapsed_s") and isinstance(value, (int, float)):
                    self.writer.add_scalar(key, value, row.get("step", 0))

    def close(self):
        if self.file:
            self.file.close()
        if self.writer:
            self.writer.close()
