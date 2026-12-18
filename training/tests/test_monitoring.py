"""Progress modes, early stopping, SLURM process ids, the step log (CPU, fast)."""

import json

from umr_training import distributed, progress, runconfig, runstats, steplog


class Stream:
    def __init__(self, tty):
        self.tty = tty

    def isatty(self):
        return self.tty


def test_progress_auto_is_a_bar_on_a_terminal_and_lines_in_a_log_file():
    assert progress.resolve("auto", Stream(True)) == "bar"
    assert progress.resolve("auto", Stream(False)) == "lines"
    assert progress.resolve("bar", Stream(False)) == "bar"
    assert progress.resolve("lines", Stream(True)) == "lines"


def test_bar_only_exists_in_bar_mode_on_the_main_process():
    assert progress.bar("lines", 10, "x") is None
    assert progress.bar("bar", 10, "x", main=False) is None
    bar = progress.bar("bar", 10, "x")
    assert bar.total == 10
    bar.close()


def test_progress_options_are_on_the_command_line():
    import argparse

    ap = argparse.ArgumentParser()
    runconfig.add_common(ap)
    args = ap.parse_args([])
    assert (args.progress, args.patience, args.tensorboard) == ("auto", 0, "")
    args = ap.parse_args(["--progress", "lines", "--patience", "2"])
    assert (args.progress, args.patience) == ("lines", 2)


def row(epoch, score):
    return {"epoch": epoch, "dev_smatch": score}


def test_early_stopping_waits_for_patience_epochs_without_improvement():
    log = [row(1, 0.5), row(2, 0.6), row(3, 0.59)]
    assert not runstats.should_stop(log, "dev_smatch", 2)
    assert runstats.should_stop(log + [row(4, 0.6)], "dev_smatch", 2)  # a tie is not an improvement
    assert not runstats.should_stop(log + [row(4, 0.7)], "dev_smatch", 2)
    assert not runstats.should_stop(log + [row(4, 0.1), row(5, 0.1)], "dev_smatch", 0)  # off
    assert not runstats.should_stop([{"epoch": 1}], "dev_smatch", 1)  # nothing scored yet


def test_slurm_ids_are_used_when_torchrun_did_not_set_them():
    env = {"SLURM_PROCID": "3", "SLURM_NTASKS": "4", "SLURM_LOCALID": "1", "SLURM_JOB_NODELIST": "gpu[05-06],x1", "SLURM_JOB_ID": "123"}
    assert distributed.read_env(env) == (3, 4, 1)
    assert env["MASTER_ADDR"] == "gpu05" and env["MASTER_PORT"] == str(10000 + 123)


def test_torchrun_ids_win_and_one_task_is_one_process():
    env = {"RANK": "1", "WORLD_SIZE": "2", "LOCAL_RANK": "1", "SLURM_PROCID": "0", "SLURM_NTASKS": "8"}
    assert distributed.read_env(env) == (1, 2, 1)
    assert distributed.read_env({"SLURM_PROCID": "0", "SLURM_NTASKS": "1"}) == (0, 1, 0)
    assert distributed.read_env({}) == (0, 1, 0)


def test_existing_master_address_is_kept_and_node_lists_are_expanded():
    env = {"SLURM_PROCID": "0", "SLURM_NTASKS": "2", "MASTER_ADDR": "me", "MASTER_PORT": "1", "SLURM_JOB_NODELIST": "a[1-2]"}
    distributed.read_env(env)
    assert (env["MASTER_ADDR"], env["MASTER_PORT"]) == ("me", "1")
    assert distributed.expand_nodelist("n[08-10,12],m3") == ["n08", "n09", "n10", "n12", "m3"]


def test_step_log_writes_one_json_line_per_row_and_appends_on_resume(tmp_path):
    path = tmp_path / "train_log.jsonl"
    log = steplog.StepLog(path)
    log.write(epoch=1, step=5, loss=0.5, lr=1e-4, grad_norm=0.9)
    log.close()
    again = steplog.StepLog(path)
    again.write(epoch=2, step=9, loss=0.4, lr=9e-5, grad_norm=None)
    again.close()
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    assert [r["step"] for r in rows] == [5, 9] and "elapsed_s" in rows[0]
    off = steplog.StepLog(tmp_path / "none.jsonl", enabled=False)
    off.write(epoch=1)
    assert not (tmp_path / "none.jsonl").exists()


def test_tensorboard_missing_only_warns(tmp_path, monkeypatch, capsys):
    import sys

    monkeypatch.setitem(sys.modules, "torch.utils.tensorboard", None)
    log = steplog.StepLog(tmp_path / "t.jsonl", tensorboard=str(tmp_path / "tb"))
    log.write(epoch=1, step=1, loss=1.0)
    log.close()
    assert "--tensorboard ignored" in capsys.readouterr().out
    assert (tmp_path / "t.jsonl").read_text()


def test_run_stats_summary_has_times_and_hardware():
    stats = runstats.RunStats(2)
    summary = stats.summary([{"epoch": 1, "train_minutes": 1.0, "samples_per_s": 3.0, "tokens_per_s": 900, "loss": 1}])
    assert {"started", "ended", "wall_minutes", "gpu_name", "gpus_visible", "processes"} <= set(summary)
    assert summary["epochs"] == [{"epoch": 1, "train_minutes": 1.0, "samples_per_s": 3.0, "tokens_per_s": 900}]
    assert runstats.epoch_speed(100, 5000, 10) == {"samples_per_s": 10.0, "tokens_per_s": 500}
