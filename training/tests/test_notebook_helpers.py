"""The notebook helpers that need no Kaggle: finding inputs, unzipping, command building, zipping."""

import sys
import zipfile

import pytest

from umr_training import notebook


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)


def test_find_input_returns_first_match_or_none(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "state.pt").write_text("x")
    assert notebook.find_input("**/state.pt", str(tmp_path)).endswith("a/b/state.pt")
    assert notebook.find_input("**/nothing.pt", str(tmp_path)) is None


def test_unpack_code_from_zip_and_from_extracted_folder(tmp_path):
    attached = tmp_path / "input" / "code"
    attached.mkdir(parents=True)
    make_zip(attached / notebook.CODE_ZIP, {"umr_training/__init__.py": ""})
    work = tmp_path / "work"
    work.mkdir()
    assert notebook.unpack_code(work, str(tmp_path / "input")) == work
    assert (work / "umr_training" / "__init__.py").exists()
    extracted = tmp_path / "input2" / "code2" / "umr_training"
    extracted.mkdir(parents=True)
    (extracted / "__init__.py").write_text("")
    second = tmp_path / "work2"
    second.mkdir()
    assert notebook.unpack_code(second, str(tmp_path / "input2")) == second
    assert (second / "umr_training" / "__init__.py").exists()


def test_unpack_code_missing_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        notebook.unpack_code(tmp_path, str(tmp_path))


def test_find_dataset_from_zip_and_from_folder(tmp_path):
    (tmp_path / "in" / "d").mkdir(parents=True)
    make_zip(tmp_path / "in" / "d" / "data_x.zip", {"data_x/train.jsonl": "{}"})
    work = tmp_path / "work"
    work.mkdir()
    folder = notebook.find_dataset("data_x", "train.jsonl", work, str(tmp_path / "in"))
    assert (folder / "train.jsonl").exists()
    (tmp_path / "in2" / "d" / "data_x").mkdir(parents=True)
    (tmp_path / "in2" / "d" / "data_x" / "train.jsonl").write_text("{}")
    folder = notebook.find_dataset("data_x", "train.jsonl", work, str(tmp_path / "in2"))
    assert folder == tmp_path / "in2" / "d" / "data_x"
    with pytest.raises(FileNotFoundError):
        notebook.find_dataset("data_y", "train.jsonl", work, str(tmp_path / "in2"))


def test_resume_args(tmp_path):
    assert notebook.resume_args(str(tmp_path)) == []
    (tmp_path / "run" / "ckpt").mkdir(parents=True)
    (tmp_path / "run" / "ckpt" / "state.pt").write_text("x")
    assert notebook.resume_args(str(tmp_path)) == ["--resume", str(tmp_path / "run")]


def test_build_command():
    plain = notebook.build_command("sentence_parser.predict", ["--limit", 5])
    assert plain == [sys.executable, "-m", "sentence_parser.predict", "--limit", "5"]
    multi = notebook.build_command("doclevel.train", ["--data", "d"], nproc=2)
    assert multi[1:5] == ["-m", "torch.distributed.run", "--nproc_per_node=2", "-m"]
    assert multi[5:] == ["doclevel.train", "--data", "d"]


def test_gpu_count_is_at_least_one():
    assert notebook.gpu_count() >= 1


def test_torchao_version_check():
    assert notebook.torchao_too_old("0.10.0")
    assert not notebook.torchao_too_old("0.16.1")


def test_zip_outputs_skips_missing_and_checkpoint(tmp_path):
    run = tmp_path / "run"
    (run / "adapter").mkdir(parents=True)
    (run / "adapter" / "w.bin").write_text("w")
    (run / "ckpt").mkdir()
    (run / "ckpt" / "state.pt").write_text("s")
    (run / "metrics.json").write_text("{}")
    path = notebook.zip_outputs(run, tmp_path / "all.zip")
    assert sorted(zipfile.ZipFile(path).namelist()) == ["adapter/w.bin", "metrics.json"]
    path = notebook.zip_outputs(run, tmp_path / "some.zip", ["metrics.json", "absent.json"])
    assert zipfile.ZipFile(path).namelist() == ["metrics.json"]
