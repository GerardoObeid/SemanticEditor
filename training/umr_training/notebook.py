"""Helpers for the Kaggle notebooks (training/kaggle/notebooks), so the notebooks stay short.

The notebooks unzip the code dataset first, then import this module from it. Nothing here needs
Kaggle to run: the folders are arguments, with the Kaggle paths as defaults."""

import glob
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

KAGGLE_INPUT = "/kaggle/input"
CODE_ZIP = "umr_training_code.zip"
CODE_PACKAGES = ("umr_training", "sentence_parser", "doclevel")
PACKAGES_NEEDED = ("peft", "smatch", "penman")
OLDEST_USABLE_TORCHAO = (0, 16)


def find_input(pattern, root=KAGGLE_INPUT):
    """The first path under `root` that matches the glob `pattern` (searched recursively), or None."""
    found = sorted(glob.glob(os.path.join(root, pattern), recursive=True))
    return found[0] if found else None


def unpack_code(dest=".", root=KAGGLE_INPUT):
    """Put umr_training/, sentence_parser/ and doclevel/ into `dest`: unzip umr_training_code.zip
    (found under `root`), or copy the folders when Kaggle already extracted the zip."""
    dest = Path(dest)
    archive = find_input(f"**/{CODE_ZIP}", root)
    if archive:
        zipfile.ZipFile(archive).extractall(dest)
        return dest
    marker = find_input("**/umr_training/__init__.py", root)
    if not marker:
        raise FileNotFoundError(f"{CODE_ZIP} is not attached to this notebook (searched {root})")
    for package in CODE_PACKAGES:
        source = Path(marker).parents[1] / package
        if source.is_dir():
            shutil.copytree(source, dest / package, dirs_exist_ok=True)
    return dest


def find_dataset(name, marker, dest=".", root=KAGGLE_INPUT):
    """The folder `name` of an attached data dataset: the extracted folder holding `marker`, or the
    zip `name.zip` unzipped into `dest`. Raises FileNotFoundError when neither is attached."""
    found = find_input(f"**/{name}/{marker}", root)
    if found:
        return Path(found).parent
    archive = find_input(f"**/{name}.zip", root)
    if archive:
        zipfile.ZipFile(archive).extractall(dest)
        return Path(dest) / name
    raise FileNotFoundError(f"dataset '{name}' is not attached to this notebook (searched {root})")


def resume_args(root=KAGGLE_INPUT):
    """['--resume', folder] when the output of an earlier run is attached, else []."""
    state = find_input("**/ckpt/state.pt", root)
    if not state:
        print("resuming from: nothing (fresh start)")
        return []
    folder = str(Path(state).parents[1])
    print("resuming from:", folder)
    return ["--resume", folder]


def torchao_too_old(version_text):
    """True for a torchao that the newest peft refuses (Kaggle ships 0.10)."""
    numbers = tuple(int(x) for x in version_text.split(".")[:2])
    return numbers < OLDEST_USABLE_TORCHAO


def install_requirements(packages=PACKAGES_NEEDED):
    """Install what Kaggle lacks. The old torchao is removed first: peft would refuse it."""
    try:
        old = torchao_too_old(importlib.metadata.version("torchao"))
    except importlib.metadata.PackageNotFoundError:
        old = False
    if old:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *packages], check=True)


def gpu_count():
    """Number of GPUs torch sees, at least 1 (one CPU process when there is no GPU)."""
    import torch

    return max(1, torch.cuda.device_count())


def build_command(module, args, nproc=None):
    """The command that runs `python -m module args`. With nproc it goes through torchrun (one
    process per GPU), written as `python -m torch.distributed.run` so no PATH is needed."""
    command = [sys.executable, "-m", "torch.distributed.run", f"--nproc_per_node={nproc}", "-m"]
    if nproc is None:
        command = [sys.executable, "-m"]
    return command + [module] + [str(a) for a in args]


def run_module(module, args, nproc=None, workdir="."):
    """Run the command from `workdir` (where the code was unpacked) and print its output line by
    line as it comes (a plain subprocess call shows nothing in a notebook cell). Raises on failure.
    """
    workdir = str(Path(workdir).resolve())
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([workdir, env.get("PYTHONPATH", "")])
    command = build_command(module, args, nproc)
    print("$", " ".join(command), flush=True)
    process = subprocess.Popen(
        command,
        cwd=workdir,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    for line in process.stdout:
        print(line, end="", flush=True)
    if process.wait() != 0:
        raise RuntimeError(f"{module} failed with exit code {process.returncode}")


def run_torchrun(module, args, workdir="."):
    """Run `module` with one process per GPU found."""
    run_module(module, args, nproc=gpu_count(), workdir=workdir)


def zip_outputs(run_dir, zip_path, names=None):
    """Zip `names` (files or folders inside run_dir; missing ones are skipped with a message). With
    names=None: everything except the checkpoint folder. Returns the zip's path."""
    run_dir = Path(run_dir)
    if names is None:
        names = [p.name for p in sorted(run_dir.iterdir()) if p.name != "ckpt"]
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            add_to_zip(archive, run_dir, name)
    print(f"{zip_path}: {Path(zip_path).stat().st_size / 2**20:.1f} MB")
    return Path(zip_path)


def add_to_zip(archive, run_dir, name):
    path = Path(run_dir) / name
    if not path.exists():
        print("not in the run folder, skipped:", name)
        return
    files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
    for f in files:
        archive.write(f, f.relative_to(run_dir))


def show_metrics(run_dir, max_chars=4000):
    """Print metrics.json of a run (shortened): the epochs, then the scores of every split."""
    metrics = json.loads((Path(run_dir) / "metrics.json").read_text())
    for epoch in metrics.get("epochs", []):
        print("epoch", epoch)
    for split in ("dev", "test"):
        if split in metrics:
            print(split, json.dumps(metrics[split].get("ALL", metrics[split]))[:max_chars])
