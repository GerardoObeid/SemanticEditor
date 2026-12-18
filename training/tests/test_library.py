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


TIME_GRAPH = """(s4s / start-01
    :ARG1 (s4s2 / show)
    :temporal (s4r / range
        :op1 (s4d / date-entity :weekday (s4s3 / sunday) :dayperiod (s4n / night) :time "21:00")
        :op2 (s4d2 / date-entity :weekday (s4s4 / sunday) :dayperiod (s4n2 / night) :time "22:00"))
    :aspect performance
    :modal-strength full-affirmative)"""  # d0321-s004: a colon inside a quoted value


def test_smatch_reads_a_colon_inside_a_quoted_value():
    res = metrics.smatch_corpus([TIME_GRAPH], [TIME_GRAPH])
    assert res["f1"] == 1.0 and res["unscored"] == 0


def test_smatch_tells_two_different_times_apart():
    other = TIME_GRAPH.replace('"21:00"', '"20:00"')
    res = metrics.smatch_corpus([other], [TIME_GRAPH])
    assert 0.9 < res["f1"] < 1.0 and res["unscored"] == 0


def test_smatch_renames_a_variable_that_is_defined_twice():
    twice = "(a / go-02 :ARG0 (a / boy) :aspect activity)"
    res = metrics.smatch_corpus([twice], [twice])
    assert res["f1"] == 1.0 and res["unscored"] == 0


def test_smatch_counts_an_unreadable_prediction_as_lost_recall_and_reports_it():
    res = metrics.smatch_corpus(["(a / go-02 :ARG0"], [G])
    assert res["f1"] == 0.0 and res["unreadable_predictions"] == 1 and res["unscored"] == 1


def test_role_agnostic_smatch_ignores_which_participant_role_is_used():
    arg = "(a / eat-01 :ARG0 (b / boy) :ARG1 (c / cake))"
    actor = "(a / eat-01 :actor (b / boy) :theme (c / cake))"
    assert metrics.smatch_corpus([actor], [arg])["f1"] < 1.0
    assert metrics.smatch_corpus([actor], [arg], agnostic=True)["f1"] == 1.0


def test_role_agnostic_smatch_keeps_the_other_relations_and_the_inverses():
    gold = "(a / boy :ARG0-of (b / run-02) :mod (c / small))"
    other = "(a / boy :actor-of (b / run-02) :manner (c / small))"
    res = metrics.smatch_corpus([other], [gold], agnostic=True)
    assert 0.5 < res["f1"] < 1.0


def test_release_view_drops_wiki_and_writes_poss_as_possessor():
    gold = '(a / person :name (n / name :op1 "Ann") :wiki "Ann" :possessor (d / dog))'
    pred = '(a / person :name (n / name :op1 "Ann") :poss (d / dog))'
    assert metrics.smatch_corpus([pred], [gold])["f1"] < 1.0
    assert metrics.smatch_corpus([pred], [gold], release=True)["f1"] == 1.0


class _NoRoles:
    source_of, roles_of = {}, {}


def test_a_graph_with_a_variable_defined_twice_comes_out_with_unique_variables():
    from umr_training.graphs import duplicate_variables, unique_variables

    twice = "(a1 / go-02 :ARG0 (a1 / boy) :ARG1 a1)"
    assert duplicate_variables(twice) == ["a1"]
    fixed = unique_variables(twice)
    assert duplicate_variables(fixed) == [] and "(a1_2 / boy)" in fixed
    assert ":ARG1 a1)" in fixed  # the re-entrant reference stays on the first node
    assert unique_variables("(a / go-02 :ARG0 (b / boy))") == "(a / go-02 :ARG0 (b / boy))"


def test_select_prefers_a_clean_beam_and_repairs_when_none_is_clean():
    twice = "(a / go-02 :ARG0 (a / boy))"
    clean = "(a / go-02 :ARG0 (b / boy))"
    raw, chosen = metrics.select([twice, clean], _NoRoles())
    assert chosen == clean and raw is not None and "a_2" in raw
    raw, chosen = metrics.select([twice], _NoRoles())
    assert chosen is not None and "(a_2 / boy)" in chosen
    assert metrics.smatch_corpus([chosen], [clean])["f1"] == 1.0


def test_role_agnostic_collapse_keeps_self_match_at_one():
    graph = "(a / see-01 :ARG0 (p / person) :ARG1 p :ARG1 (b / book))"
    twice = "(a / see-01 :ARG0 (p / person) :ARG1 p :ARG1 (b / book))"
    result = metrics.smatch_corpus([twice], [graph], agnostic=True)
    assert result["f1"] <= 1.0 and abs(result["f1"] - 1.0) < 1e-9
