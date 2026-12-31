import json

import pytest

from doclevel import train as doc_train
from umr_training import runconfig, splits


def rows(sizes):
    return [{"doc_id": f"d{i}", "set": "a" if i % 2 else "b"} for i, n in enumerate(sizes) for _ in range(n)]


def test_split_share_is_measured_in_sentences_and_documents_do_not_mix():
    data = rows([1, 40, 3, 7, 12, 5, 30, 2, 9, 11] * 5)
    parts, _ = splits.make_splits(data, 0.1, 0.2, seed=0)
    rep = splits.report(parts, data, "doc_id", 0.1, 0.2)
    assert abs(rep["share_of_sentences"]["test"] - 0.2) < 0.02
    assert abs(rep["share_of_sentences"]["dev"] - 0.1) < 0.02
    names = [set(v) for v in parts.values()]
    assert not (names[0] & names[1]) and not (names[0] & names[2]) and not (names[1] & names[2])
    assert sum(map(len, names)) == len({r["doc_id"] for r in data})


def test_split_is_repeatable_and_pool_limits_dev_and_test():
    data = rows([5] * 40)
    a, _ = splits.make_splits(data, 0.1, 0.2, seed=3)
    assert a == splits.make_splits(data, 0.1, 0.2, seed=3)[0]
    pool = ("set", {"a"})
    parts, _ = splits.make_splits(data, 0.1, 0.2, seed=3, pool=pool)
    assert all(int(d[1:]) % 2 for d in parts["test"] + parts["dev"])


def test_split_warns_when_the_pool_is_too_small():
    data = rows([5] * 40)
    _, warnings = splits.make_splits(data, 0.1, 0.8 - 0.1, seed=0, pool=("set", {"a"}))
    assert warnings


def test_json_config_gives_required_options_and_the_command_line_wins(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"_c": "x", "data": "D", "out": "O", "batch-size": 3, "epochs": 7, "offline": True}))
    args = doc_train.parse_args(["--config", str(cfg), "--epochs", "2"])
    assert (args.data, args.out, args.bs, args.epochs, args.offline) == ("D", "O", 3, 2, True)


def test_json_config_rejects_an_unknown_key(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text(json.dumps({"data": "D", "out": "O", "epochz": 1}))
    with pytest.raises(SystemExit):
        doc_train.parse_args(["--config", str(cfg)])


def test_checkpoint_schedule():
    assert [runconfig.should_save(e, 5, 2) for e in range(1, 6)] == [False, True, False, True, True]
    assert not runconfig.should_save(5, 5, 0)


def test_silver_rows_need_an_eval_pool(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_text("\n".join(json.dumps({"doc_id": f"d{i}", "tier": "v3_expansion" if i % 2 else "v3_reviewed"}) for i in range(20)))
    with pytest.raises(SystemExit):
        splits.main(["--input", str(f), "--out", str(tmp_path / "o.json")])
    splits.main(["--input", str(f), "--out", str(tmp_path / "o.json"), "--eval-pool", "tier=v3_reviewed"])


def test_project_split_keeps_every_dev_and_test_document_out_of_train():
    from sentence_parser import prepare_data as pd

    plan = json.loads((pd.ROOT / "dataset/data/v3/splits.json").read_text())
    old = json.loads((pd.ROOT / "dataset/data/v3/reviewed/splits.json").read_text())
    docs = [set(v) for part in ("gold", "silver") for v in plan[part].values()]
    assert sum(map(len, docs)) == len(set().union(*docs)), "a document is in two lists"
    assert set(plan["gold"]["test_frozen"]) == set(old["test_frozen"])
    assert set(plan["gold"]["test_extra"]) == set(old["test_extra"])
    assert set(old["dev"]) <= set(plan["gold"]["dev"])
    parts = pd.v3_splits(True)
    pd.check_no_leak(parts)
    train = {r["doc_id"] for r in parts["train"]}
    for part in ("gold", "silver"):
        for name, ds in plan[part].items():
            if name != "train":
                assert not train & set(ds), f"{part} {name} documents are in train"
    assert {r["tier"] for k in ("dev", "ours_test") for r in parts[k]} == {"v3_reviewed"}
    assert {r["tier"] for k in ("silver_dev", "silver_test") for r in parts[k]} == {"v3_expansion"}
    n = {k: len(v) for k, v in parts.items()}
    assert n["dev"] + n["ours_test"] + sum(1 for r in parts["train"] if r["tier"] == "v3_reviewed") == 7599
    assert n["train"] + n["dev"] + n["ours_test"] + n["silver_dev"] + n["silver_test"] == 20234
    gold_train = sum(1 for r in parts["train"] if r["tier"] == "v3_reviewed")
    silver_train = n["train"] - gold_train
    for got, share in (
        (gold_train / 7599, 0.828), (n["dev"] / 7599, 0.057), (n["ours_test"] / 7599, 0.115),
        (silver_train / 12635, 0.682), (n["silver_dev"] / 12635, 0.127), (n["silver_test"] / 12635, 0.191),
    ):
        assert abs(got - share) <= 0.01, (got, share)


def test_project_split_gives_the_committed_split_again():
    from umr_training import project_split

    plan, rep = project_split.build()
    assert plan == json.loads((project_split.V3 / "splits.json").read_text())
    assert rep == json.loads((project_split.V3 / "splits_report.json").read_text())


def test_report_table_has_gold_subsets_and_silver(tmp_path):
    from sentence_parser import report

    g = "(a / go-01\n :ARG0 (b / boy))"
    data, run = tmp_path / "data", tmp_path / "run"
    data.mkdir(), run.mkdir()
    rows = [{"uid": f"d{i}-s1", "graph": g, "subset": s} for i, s in enumerate(["test_frozen", "test_extra", "test"])]
    (data / "ours_test.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (data / "silver_test.jsonl").write_text(json.dumps({"uid": "x-s1", "graph": g}))
    preds = [{"uid": r["uid"], "constrained": g} for r in rows]
    preds[2]["constrained"] = None  # invalid graph: scored as empty
    (run / "predictions.jsonl").write_text("\n".join(map(json.dumps, preds)))
    (run / "silver_test_predictions.jsonl").write_text(json.dumps({"uid": "x-s1", "constrained": g}))
    (run / "metrics.json").write_text(json.dumps({"best_epoch": 2, "epochs": [{"epoch": 2, "dev_smatch": 0.8}]}))
    res = report.table(run, data)
    by = {r["split"].split(" (")[0]: r for r in res["rows"]}
    assert by["gold test"]["sentences"] == 3 and by["gold test"]["invalid"] == 1 and by["gold test"]["smatch_f1"] < 1
    assert by["test_frozen"]["smatch_f1"] == 1.0 and by["test_extra"]["sentences"] == 1
    assert by["silver test"]["smatch_f1"] == 1.0 and res["dev_smatch"] == 0.8


def test_example_configs_are_accepted_by_the_trainers():
    from pathlib import Path

    from sentence_parser import train as st

    for name in ("sentence_qwen3-1.7b", "sentence_qwen3-4b"):
        cfg = st.parse_args(["--config", str(Path(__file__).parents[1] / f"configs/{name}.json")])
        assert cfg.model.startswith("Qwen/Qwen3") and cfg.seed == 0


def test_yaml_config_is_read_like_json(tmp_path):
    import argparse

    pytest.importorskip("yaml")
    cfg = tmp_path / "c.yml"
    cfg.write_text("data: d\nout: o\nbatch-size: 3\npatience: 2\n_note: ignored\n")
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--batch-size", type=int, default=4)
    runconfig.add_common(ap)
    args = runconfig.parse(ap, ["--config", str(cfg), "--patience", "5"])
    assert (args.data, args.out, args.batch_size, args.patience) == ("d", "o", 3, 5)


def test_report_skips_subsets_without_predictions(tmp_path):
    from sentence_parser import report

    g = "(a / go-01\n :ARG0 (b / boy))"
    data, run = tmp_path / "data", tmp_path / "run"
    data.mkdir(), run.mkdir()
    rows = [{"uid": "d0-s1", "graph": g, "subset": "test"}, {"uid": "d1-s1", "graph": g, "subset": "test_frozen"}]
    (data / "ours_test.jsonl").write_text("\n".join(map(json.dumps, rows)))
    (run / "predictions.jsonl").write_text(json.dumps({"uid": "d0-s1", "constrained": g}))
    (run / "metrics.json").write_text(json.dumps({"best_epoch": 1, "epochs": [{"epoch": 1, "dev_smatch": 0.5}]}))
    res = report.table(run, data)
    assert [r["split"] for r in res["rows"]] == ["gold test (main)"]



def test_split_check_refuses_shares_that_are_not_respected():
    import pytest

    from umr_training import project_split

    def part(docs, sentences):
        return {"docs": docs, "sentences": sentences}

    ok = {
        "gold": {
            "ALL": {"train": part(7, 70), "dev": part(1, 10), "test": part(2, 20)},
            "news": {"train": part(7, 70), "dev": part(1, 10), "test": part(2, 20)},
        },
        "silver": {"ALL": {"train": part(7, 75), "dev": part(1, 10), "test": part(2, 15)}},
    }
    asked = {"gold": (0.20, 0.10), "silver": (0.15, 0.10)}
    project_split.check_shares(ok, asked, 0.01)
    bad = {k: dict(v) for k, v in ok.items()}
    bad["silver"] = {"ALL": {"train": part(9, 94), "dev": part(1, 0), "test": part(1, 6)}}
    with pytest.raises(SystemExit, match="silver test: asked 15.0%, got 6.0%"):
        project_split.check_shares(bad, asked, 0.01)
    no_test = {"gold": {"ALL": dict(ok["gold"]["ALL"]), "news": {"train": part(9, 90), "dev": part(1, 10)}}, "silver": ok["silver"]}
    with pytest.raises(SystemExit, match="gold news has no document in test"):
        project_split.check_shares(no_test, asked, 0.01)
