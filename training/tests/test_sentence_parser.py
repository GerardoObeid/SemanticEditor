"""CPU tests of the sentence parser: prompts and batches, the decoding helpers on a tiny fake
tokenizer, the extra scores, and a smoke run of train.py (slow: it loads Qwen3-0.6B)."""

import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest
import torch

from sentence_parser import data, scores
from sentence_parser.config import Config
from sentence_parser.decoding import Allow, Balanced
from sentence_parser.evaluate import EMPTY, canonical_or_empty
from sentence_parser.model import ReducedHead
from sentence_parser.prepare_data import new_document_row

TRAINING = Path(__file__).resolve().parents[1]
DATA = TRAINING.parent / "trainsets" / "sentence"
ROW = {
    "uid": "d1-s001",
    "text_raw": "Ann went home .",
    "graph": "(s1g / go-02 :ARG0 (s1p / person) :aspect activity)",
}


class FakeTokenizer:
    """One token per piece: 0 end, 1 "(", 2 ")", 3 "word", 4 "(x"."""

    pieces = ["<eos>", "(", ")", "word", "(x"]
    eos_token_id = 0
    pad_token_id = 0
    all_special_ids = [0]

    def __len__(self):
        return len(self.pieces)

    def decode(self, ids):
        return "".join(self.pieces[i] for i in ids)

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(c) % 5 + 1 for c in text]}


def test_prompt_and_answer_are_built_as_before():
    examples, stats = data.build([ROW], FakeTokenizer(), 100, True)
    assert data.prompt_for("Ann went home .") == "Sentence: Ann went home .\nGraph:\n"
    assert examples[0]["gold"] == "(a / go-02 :ARG0 (b / person) :aspect activity)"
    assert examples[0]["completion"][-1] == FakeTokenizer.eos_token_id
    assert stats["kept"] == 1 and stats["dropped_too_long"] == 0


def test_long_training_examples_are_dropped_but_long_eval_examples_are_kept():
    train, stats = data.build([ROW], FakeTokenizer(), 10, True)
    evaluation, _ = data.build([ROW], FakeTokenizer(), 10, False)
    assert train == [] and stats["dropped_too_long"] == 1 and len(evaluation) == 1


def test_batches_cover_every_example_once_and_depend_only_on_seed_and_epoch():
    examples = [{"prompt": [1] * n, "completion": [2]} for n in range(1, 21)]
    first = data.epoch_batches(examples, 4, seed=0, epoch=2)
    again = data.epoch_batches(examples, 4, seed=0, epoch=2)
    other = data.epoch_batches(examples, 4, seed=0, epoch=3)
    assert first == again and first != other
    assert sorted(i for chunk in first for i in chunk) == list(range(20))


def test_collate_masks_the_prompt_and_rounds_the_length_to_32():
    ids, mask, labels = data.collate([{"prompt": [5, 6], "completion": [7, 0]}], pad_id=9)
    assert ids.shape == (1, 32) and ids[0, :4].tolist() == [5, 6, 7, 0] and ids[0, 4] == 9
    assert labels[0, :4].tolist() == [-100, -100, 7, 0] and mask[0].sum() == 4


def test_balanced_allows_the_end_token_only_after_the_graph_closes():
    proc = Balanced(FakeTokenizer(), 2, torch.device("cpu"))
    scores_in = torch.zeros(1, 5)
    start = proc(torch.tensor([[3, 3]]), scores_in.clone())  # nothing generated yet
    assert start[0, 0] == float("-inf")
    inside = proc(torch.tensor([[3, 3, 1]]), scores_in.clone())  # "(" is open
    assert inside[0, 0] == float("-inf") and inside[0, 2] == 0
    closed = proc(torch.tensor([[3, 3, 1, 2]]), scores_in.clone())  # "()" is complete
    assert closed[0, 0] == 0 and (closed[0, 1:] == float("-inf")).all()


def test_balanced_never_closes_more_than_was_opened():
    proc = Balanced(FakeTokenizer(), 0, torch.device("cpu"))
    out = proc(torch.tensor([[3]]), torch.zeros(1, 5))  # a word, nothing open
    assert out[0, 2] == float("-inf") and out[0, 3] == 0


def test_allow_keeps_the_kept_tokens_and_the_tokens_of_the_prompt():
    base = torch.tensor([True, False, False, False, False, False])
    proc = Allow(base, [[3], [4]], 6, torch.device("cpu"))
    out = proc(None, torch.zeros(2, 6))
    assert (out[0] == 0).nonzero().flatten().tolist() == [0, 3]
    assert (out[1] == 0).nonzero().flatten().tolist() == [0, 4]


def test_reduced_head_scores_only_kept_tokens_and_remaps_targets():
    linear = torch.nn.Linear(4, 8, bias=False)
    head = ReducedHead(linear, [1, 5, 6], 8)
    assert head(torch.ones(2, 3, 4)).shape == (2, 3, 3)
    head.reduced = False
    assert head(torch.ones(2, 3, 4)).shape == (2, 3, 8)
    targets = head.targets(torch.tensor([-100, 5, 2, 6]))
    assert targets.tolist() == [-100, 1, -100, 2]
    assert head.allowed.nonzero().flatten().tolist() == [1, 5, 6]


def test_modal_scores_and_the_all_full_baseline():
    gold = "(a / go-02 :aspect activity :modal-strength partial-affirmative)"
    full = "(a / go-02 :aspect activity :modal-strength full-affirmative)"
    assert scores.strip_modal(gold) == "(a / go-02 :aspect activity)"
    assert scores.modal_f1([gold], [gold])["f1"] == 1.0
    assert scores.modal_f1([full], [gold])["f1"] == 0.0
    assert scores.all_full_modal(gold) == full
    assert scores.all_full_modal(None) is None


def test_config_alpha_is_twice_the_rank_and_defaults_are_the_chosen_run():
    cfg = Config(lora_r=16)
    assert cfg.lora_alpha == 32 and Config().lora_alpha == 64
    assert (Config().epochs, Config().batch_size, Config().accum) == (5, 4, 2)


def test_unreadable_prediction_is_scored_as_the_empty_graph():
    assert canonical_or_empty(None) == EMPTY
    assert canonical_or_empty("(a / go-02 :ARG0 (b / person))") == "(a / go-02 :ARG0 (b / person))"


def test_new_document_row_keeps_the_old_layout():
    row = new_document_row(
        {"sent_id": "d9-s001", "doc_id": "d9", "text": "Hi .", "graph": "(a / hi)"}
    )
    assert row["uid"] == "d9-s001" and row["text_raw"] == "Hi ." and row["tier"] == "ours_new"


# SLOW (about 1-3 minutes on a CPU): loads Qwen3-0.6B from the local Hugging Face cache and trains
# on 8 sentences. Skipped when the data or the model is not on disk.
def run_train(out, resume=""):
    cmd = [sys.executable, "-B", "-m", "sentence_parser.train", "--data", str(DATA)]
    cmd += ["--out", str(out), "--model", "Qwen/Qwen3-0.6B", "--smoke", "--device", "cpu"]
    cmd += ["--batch-size", "2", "--log-every", "2"] + (["--resume", str(resume)] if resume else [])
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "OMP_NUM_THREADS": "1"}
    return subprocess.run(cmd, cwd=TRAINING, env=env, capture_output=True, text=True, timeout=900)


@pytest.mark.skipif(not (DATA / "train.jsonl").exists(), reason="trainsets/sentence is missing")
def test_smoke_run_writes_the_result_files_and_resumes(tmp_path):
    first = run_train(tmp_path / "run")
    assert first.returncode == 0, first.stderr[-2000:]
    out = tmp_path / "run"
    metrics = json.loads((out / "metrics.json").read_text())
    assert {"config", "epochs", "train_stats", "eval_stats", "metrics", "dev_metrics"} <= set(
        metrics
    )
    assert {"raw", "constrained"} <= set(metrics["metrics"])
    stats = metrics["run_stats"]  # times and hardware
    assert {"started", "ended", "wall_minutes", "gpu_name", "processes", "epochs"} <= set(stats)
    assert {"train_minutes", "dev_minutes", "samples_per_s", "tokens_per_s"} <= set(stats["epochs"][0])
    steps = [json.loads(x) for x in (out / "train_log.jsonl").read_text().splitlines()]
    assert steps and {"epoch", "step", "samples", "loss", "lr", "grad_norm", "elapsed_s"} <= set(steps[0])
    assert "[stats]" in first.stdout
    assert (out / "adapter" / "adapter_model.safetensors").exists()
    assert (out / "ckpt" / "state.pt").exists() and (out / "keep_tokens.json").exists()
    rows = [json.loads(line) for line in (out / "predictions.jsonl").read_text().splitlines()]
    assert len(rows) == 2 and {"uid", "text", "gold", "raw", "constrained"} <= set(rows[0])
    second = run_train(tmp_path / "again", resume=out)
    assert second.returncode == 0, second.stderr[-2000:]
    assert "[resume] epoch 1 loaded" in second.stdout


def test_best_epoch_is_the_highest_dev_smatch_and_the_first_on_a_tie():
    from sentence_parser.train import best_epoch

    assert best_epoch([]) == 0
    assert best_epoch([{"epoch": 1, "loss": 1.0}]) == 0
    log = [{"epoch": e, "dev_smatch": s} for e, s in [(1, 0.70), (2, 0.74), (3, 0.74), (4, 0.72)]]
    assert best_epoch(log) == 2


def test_v2_rows_use_the_original_text_for_the_prompt():
    from sentence_parser.prepare_data import v2_row

    row = {
        "sent_id": "d0001-s001",
        "doc_id": "d0001",
        "text": "He didn't go.",
        "graph": "(a / go-02)",
    }
    out = v2_row(row, "test_extra")
    assert out["uid"] == "d0001-s001" and out["text_raw"] == "He didn't go."
    assert out["subset"] == "test_extra" and "subset" not in v2_row(row)
