"""Document-level data builder and the best-epoch choice (CPU, no model)."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "training"))


def load_prepare():
    spec = importlib.util.spec_from_file_location(
        "doclevel_prepare_data", ROOT / "training/doclevel/prepare_data.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_conceiver_that_is_not_a_node_is_never_needed_in_the_prompt():
    p = load_prepare()
    assert p.ids_in("modal null-conceiver full-affirmative s3e") == ["s3e"]
    assert p.ids_in("modal author full-affirmative null-conceiver") == []
    assert p.ids_in("modal s2p partial-affirmative s3e") == ["s3e", "s2p"]
    assert p.ids_in("temporal s2b before s1a") == ["s2b", "s1a"]
    assert p.ids_in("relation cause s2b s1a | because") == ["s2b", "s1a"]


def test_links_go_to_the_sentence_of_their_newer_end():
    p = load_prepare()
    node = {"s1a": ("x", True, 1, None), "s2b": ("y", True, 2, None), "s3p": ("person", False, 3, None)}
    ann = {
        "temporal": [{"event": "s2b", "rel": "after", "other": "s1a"}],
        "modal": [
            {"source": "author", "strength": "full-affirmative", "event": "null-conceiver"},
            {"source": "null-conceiver", "strength": "full-affirmative", "event": "s2b"},
            {"source": "s3p", "strength": "partial-affirmative", "event": "s2b"},
        ],
        "coref": [["s1a", "s3p"]],
        "same_event": [],
        "relations": [],
    }
    lines = p.link_lines(ann, node)
    assert lines[2] == [
        "temporal s2b after s1a",
        "modal author full-affirmative null-conceiver",  # where null-conceiver is first used
        "modal null-conceiver full-affirmative s2b",
    ]
    assert lines[3] == ["modal s3p partial-affirmative s2b", "coref s3p s1a"]


def test_best_epoch_is_the_first_on_a_tie():
    from doclevel import train

    log = [
        {"epoch": 1},
        {"epoch": 2, "dev_f1": 0.5},
        {"epoch": 3, "dev_f1": 0.6},
        {"epoch": 4, "dev_f1": 0.6},
    ]
    assert train.best_epoch(log) == 3
    assert train.best_epoch([{"epoch": 1}]) == 0


# SLOW (a few minutes on a CPU): loads Qwen3-0.6B from the local cache and trains 2 epochs on 8 samples.
def test_smoke_run_writes_metrics_run_stats_and_train_log(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    import pytest

    training = Path(__file__).resolve().parents[1]
    data = training.parent / "trainsets/doclevel"
    if not (data / "train.jsonl").exists():
        pytest.skip("trainsets/doclevel is missing")
    out = tmp_path / "run"
    cmd = [sys.executable, "-B", "-m", "doclevel.train", "--data", str(data), "--out", str(out)]
    cmd += ["--model", "Qwen/Qwen3-0.6B", "--smoke", "--device", "cpu", "--log-every", "2", "--patience", "1"]
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "OMP_NUM_THREADS": "1"}
    done = subprocess.run(cmd, cwd=training, env=env, capture_output=True, text=True, timeout=1500)
    assert done.returncode == 0, done.stderr[-2000:]
    metrics = json.loads((out / "metrics.json").read_text())
    assert {"started", "ended", "wall_minutes", "gpu_name", "epochs"} <= set(metrics["run_stats"])
    assert "train_minutes" in metrics["epochs"][0] and "tokens_per_s" in metrics["epochs"][0]
    steps = [json.loads(x) for x in (out / "train_log.jsonl").read_text().splitlines()]
    assert steps and {"epoch", "step", "loss", "lr", "grad_norm", "elapsed_s"} <= set(steps[0])
