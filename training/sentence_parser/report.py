"""The same results table for every model.

    python -m sentence_parser.report RUN_DIR [--data TRAINSET_DIR]

Reads RUN_DIR/predictions.jsonl (gold test), RUN_DIR/silver_test_predictions.jsonl (when the run had
silver_test.jsonl), RUN_DIR/metrics.json and run_config.json (where the data folder comes from), and
writes RUN_DIR/report.json and RUN_DIR/report.md:

    gold test (main number) | test_frozen | test_extra | silver test (apart) | best epoch, gold dev

Smatch is micro F1 over the sentences, exactly as `sentence_parser.evaluate` scores it (a missing or
unreadable graph counts as the empty graph). One seed, so differences of 1-2 points are noise on
test_frozen (180 sentences) and test_extra (131); the checkpoint is the best epoch on the gold dev."""

import argparse
import json
from pathlib import Path

from umr_training import jsonl

from .evaluate import read_graphs, score


def table(run, data):
    """{"rows": [...], "best_epoch", "dev_smatch"} for one run folder and its data folder."""
    run, data = Path(run), Path(data)
    gold_rows = jsonl.read(data / "ours_test.jsonl")
    preds = read_graphs(run / "predictions.jsonl", "constrained")
    subsets = {}
    for r in gold_rows:
        subsets.setdefault(r.get("subset") or "test", {})[r["uid"]] = r["graph"]
    gold = {u: g for sub in subsets.values() for u, g in sub.items()}
    rows = [("gold test (main)", gold)]
    rows += [(name, subsets[name]) for name in ("test_frozen", "test_extra") if name in subsets]
    out = []
    for name, g in rows:
        f1, n, invalid = score(preds, g)
        if not n:  # no predicted sentence in this subset (a --smoke run)
            continue
        out.append({"split": name, "smatch_f1": round(f1, 4), "sentences": n, "invalid": invalid})
    silver_file = run / "silver_test_predictions.jsonl"
    if silver_file.exists() and (data / "silver_test.jsonl").exists():
        sp = read_graphs(silver_file, "constrained")
        sg = {r["uid"]: r["graph"] for r in jsonl.read(data / "silver_test.jsonl")}
        f1, n, invalid = score(sp, sg)
        if n:
            out.append({"split": "silver test (apart, graphs written by our parser)", "smatch_f1": round(f1, 4), "sentences": n, "invalid": invalid})
    log = json.loads((run / "metrics.json").read_text())
    best = log.get("best_epoch")
    dev = next((e.get("dev_smatch") for e in log["epochs"] if e.get("epoch") == best), None)
    return {"rows": out, "best_epoch": best, "dev_smatch": dev}


def markdown(run, cfg, res):
    lines = [
        f"Run `{run}`: model {cfg.get('model')}, seed {cfg.get('seed')}, lora-r {cfg.get('lora_r')}, "
        f"lr {cfg.get('lr')}, epochs {cfg.get('epochs')}; best epoch {res['best_epoch']} "
        f"(gold dev Smatch {res['dev_smatch']}).",
        "",
        "| split | Smatch F1 | sentences | invalid graphs |",
        "|---|---|---|---|",
    ]
    lines += [f"| {r['split']} | {r['smatch_f1']} | {r['sentences']} | {r['invalid']} |" for r in res["rows"]]
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run")
    ap.add_argument("--data", default="", help="trainset folder (default: the one in run_config.json)")
    args = ap.parse_args(argv)
    run = Path(args.run)
    cfg = json.loads((run / "run_config.json").read_text())
    res = table(run, args.data or cfg["data_dir"])
    (run / "report.json").write_text(json.dumps(res, indent=1))
    md = markdown(run, cfg, res)
    (run / "report.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
