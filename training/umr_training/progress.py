"""Progress lines that end with a newline. A saved Kaggle run keeps only complete lines: a tqdm bar
(carriage returns) shows nothing until the epoch ends."""

import sys
import time


def line(prefix, epoch, epochs, done, total, loss_sum, started, memory_gb):
    """one line: epoch, samples done, mean loss, seconds per sample, minutes left, peak memory of every process"""
    elapsed = time.time() - started
    per = elapsed / max(done, 1)
    return (
        f"[{prefix}] epoch {epoch}/{epochs} {done}/{total} samples per process | loss {loss_sum / max(done, 1):.3f} | "
        f"{per:.2f} s/sample | epoch ends in ~{per * (total - done) / 60:.0f} min | peak GPU GB per process {memory_gb}"
    )


def resolve(setting="auto", stream=None):
    """"bar" or "lines". auto: a tqdm bar when the output is a terminal (and tqdm is installed), plain lines
    when it is not (srun/sbatch log files, Kaggle). "bar" and "lines" force one or the other."""
    if setting == "lines":
        return "lines"
    try:
        import tqdm  # noqa: F401
    except ImportError:
        return "lines"
    if setting == "bar":
        return "bar"
    return "bar" if (stream or sys.stdout).isatty() else "lines"


def bar(mode, total, desc, main=True):
    """A tqdm bar counted in samples, or None (not in bar mode, or not the main process)."""
    if mode != "bar" or not main:
        return None
    from tqdm import tqdm

    return tqdm(total=total, desc=desc, unit="sample", dynamic_ncols=True, leave=False)
