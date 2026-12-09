"""Progress lines that end with a newline. A saved Kaggle run keeps only complete lines: a tqdm bar
(carriage returns) shows nothing until the epoch ends."""

import time


def line(prefix, epoch, epochs, done, total, loss_sum, started, memory_gb):
    """one line: epoch, samples done, mean loss, seconds per sample, minutes left, peak memory of every process"""
    elapsed = time.time() - started
    per = elapsed / max(done, 1)
    return (
        f"[{prefix}] epoch {epoch}/{epochs} {done}/{total} samples per process | loss {loss_sum / max(done, 1):.3f} | "
        f"{per:.2f} s/sample | epoch ends in ~{per * (total - done) / 60:.0f} min | peak GPU GB per process {memory_gb}"
    )
