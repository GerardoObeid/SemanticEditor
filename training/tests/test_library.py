"""CPU-only tests of umr_training: graphs, metrics, devices, checkpoint, progress, tokens and a two-process
(gloo) run of the distributed helpers."""

import os
import socket
import subprocess
import sys
import textwrap

import torch

from umr_training import checkpoint, devices, graphs, jsonl, metrics, progress, tokens

G = '(a / go-02 :ARG0 (b / person :name (c / name :op1 "Ann")) :aspect activity)'


def test_canonicalize_renames_variables_in_order():
    g = "(s1g / go-02 :ARG0 (s1p / person) :aspect activity)"
    assert graphs.canonicalize(g) == "(a / go-02 :ARG0 (b / person) :aspect activity)"


def test_repair_adds_missing_closing_parentheses_only():
    assert graphs.repair("(a / go-02 :ARG0 (b / person") == "(a / go-02 :ARG0 (b / person))"
    assert graphs.repair("(a / go-02) trailing") is None
    assert graphs.try_parse(G)


def test_smatch_of_a_graph_with_itself_is_one():
    assert metrics.smatch_corpus([G], [G])["f1"] == 1.0


def test_smatch_counts_an_invalid_prediction_as_lost_recall():
    res = metrics.smatch_corpus([None], [G])
    assert res["p"] == 0.0 and res["r"] == 0.0


def test_smatch_is_repeatable():
    p = "(a / go-02 :ARG0 (b / person) :aspect state)"
    assert metrics.smatch_corpus([p], [G]) == metrics.smatch_corpus([p], [G])


def test_select_prefers_a_beam_without_role_violations(tmp_path):
    inv_file = tmp_path / "inv.jsonl"
    jsonl.write(inv_file, [{"concept": "go-02", "source": "propbank", "roles_list": ["ARG0"]}])
    inv = graphs.Inventory(inv_file)
    bad = "(a / go-02 :ARG1 (b / thing))"
    good = "(a / go-02 :ARG0 (b / thing))"
    assert metrics.select([bad, good], inv)[1] == good


def test_amp_mode_on_cpu_is_fp32():
    dev = torch.device("cpu")
    assert devices.amp_mode(dev) is None
    assert devices.weights_dtype(dev, None) == torch.float32


def test_progress_line_ends_without_carriage_return():
    text = progress.line("train", 1, 5, 25, 100, 12.5, 0.0, [1.0, 1.2])
    assert "\r" not in text and "epoch 1/5" in text and "[1.0, 1.2]" in text


def test_checkpoint_round_trip(tmp_path):
    model = torch.nn.Linear(3, 2)
    opt = torch.optim.AdamW(model.parameters(), lr=0.1)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: 1.0)
    scaler = torch.amp.GradScaler("cuda", enabled=False)
    model(torch.ones(1, 3)).sum().backward()
    opt.step()
    checkpoint.save(
        tmp_path / "ckpt" / "state.pt", 2, [{"epoch": 1}, {"epoch": 2}], model, opt, sched, scaler
    )
    saved = model.weight.detach().clone()
    with torch.no_grad():
        model.weight.zero_()
    epoch, log = checkpoint.resume(
        tmp_path / "ckpt" / "state.pt", model, opt, sched, scaler, torch.device("cpu")
    )
    assert epoch == 3 and len(log) == 2 and torch.equal(model.weight, saved)
    assert checkpoint.resume(
        tmp_path / "none.pt", model, opt, sched, scaler, torch.device("cpu")
    ) == (1, [])


def test_allowed_tokens_masks_everything_else():
    proc = tokens.AllowedTokens({1, 3}, 6)
    out = proc(None, torch.zeros(1, 6))
    assert out[0, 1] == 0 and out[0, 0] == float("-inf") and out[0, 5] == float("-inf")


WORKER = textwrap.dedent("""
    import sys, torch
    sys.path.insert(0, {root!r})
    from umr_training import distributed as D
    d = D.setup()
    p = torch.nn.Parameter(torch.ones(2))
    p.grad = torch.full((2,), float(d.rank + 1))
    D.average_gradients(d, [p])
    mine = D.shard(d, list(range(7)))
    gathered = D.gather_objects(d, mine)
    ok = torch.allclose(p.grad, torch.tensor([1.5, 1.5])) and mine == list(range(6))[d.rank::2] and gathered == [[0, 2, 4], [1, 3, 5]]
    D.teardown(d)
    sys.exit(0 if ok else 1)
    """)


def test_two_process_gradient_average_and_shard(tmp_path):
    with socket.socket() as s:
        s.bind(("", 0))
        port = s.getsockname()[1]
    script = tmp_path / "worker.py"
    script.write_text(
        WORKER.format(root=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    )
    base = {
        **os.environ,
        "MASTER_ADDR": "127.0.0.1",
        "MASTER_PORT": str(port),
        "WORLD_SIZE": "2",
        "GLOO_SOCKET_IFNAME": "lo0" if sys.platform == "darwin" else "lo",
        "CUDA_VISIBLE_DEVICES": "",
    }
    procs = [
        subprocess.Popen(
            [sys.executable, str(script)], env={**base, "RANK": str(r), "LOCAL_RANK": str(r)}
        )
        for r in range(2)
    ]
    assert [p.wait(timeout=120) for p in procs] == [0, 0]
