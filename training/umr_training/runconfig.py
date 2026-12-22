"""Options of a run from a JSON or YAML file and the command line.

    python -m sentence_parser.train --config configs/qwen3-1.7b.json --epochs 3

Order of precedence: command line > JSON file > defaults of the script. A key of the JSON file is any
long option name, with dashes or underscores ("batch-size" or "batch_size"). Keys that start with "_"
are comments. An unknown key is an error (a typo must not silently change a run). A required option
(--data, --out) may come from the file.

`add_common(ap)` adds the options both trainers share (model loading and checkpoints)."""

import argparse
import json
from pathlib import Path

from . import hf


def add_common(ap):
    ap.add_argument("--config", default="", help="JSON or YAML file with options (the command line wins)")
    g = ap.add_argument_group("model loading")
    g.add_argument("--tokenizer", default="", help="tokenizer id or folder (default: the model's)")
    g.add_argument("--offline", action="store_true", help="never contact the Hugging Face hub")
    g.add_argument("--attn-impl", default="", help='"sdpa", "eager" or "flash_attention_2"')
    g.add_argument(
        "--lora-targets",
        default="",
        help="comma separated module names for LoRA (default: q,k,v,o,gate,up,down projections)",
    )
    g.add_argument("--trust-remote-code", action="store_true")
    g = ap.add_argument_group("monitoring")
    g.add_argument(
        "--progress",
        choices=("auto", "bar", "lines"),
        default="auto",
        help="auto: tqdm bar on a terminal, plain lines in a log file; or force one of them",
    )
    g.add_argument(
        "--patience",
        type=int,
        default=0,
        help="early stopping: stop when the dev score has not improved for N epochs (0 = off); "
        "the best epoch is still restored and scored",
    )
    g.add_argument("--tensorboard", default="", help="also write TensorBoard scalars to this folder (needs tensorboard)")
    g = ap.add_argument_group("checkpoints")
    g.add_argument(
        "--save-every",
        type=int,
        default=1,
        help="write ckpt/state.pt every N epochs and after the last one (0 = never)",
    )


def parse(ap, argv=None):
    """ap.parse_args with the --config file applied as defaults."""
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", default="")
    known, _ = pre.parse_known_args(argv)
    if known.config:
        apply_file(ap, known.config)
    return ap.parse_args(argv)


def read_file(path):
    """The options of a .json, .yml or .yaml file (YAML needs PyYAML)."""
    text = Path(path).read_text()
    if Path(path).suffix.lower() in (".yml", ".yaml"):
        try:
            import yaml
        except ImportError:
            raise SystemExit(f"{path}: reading YAML needs PyYAML (pip install pyyaml), or use a .json file")
        return yaml.safe_load(text) or {}
    return json.loads(text)


def apply_file(ap, path):
    values = read_file(path)
    by_name = {}
    for action in ap._actions:
        for flag in action.option_strings:
            if flag.startswith("--"):
                by_name[flag[2:].replace("-", "_")] = action
    defaults = {}
    for key, value in values.items():
        if key.startswith("_"):
            continue
        action = by_name.get(key.replace("-", "_"))
        if action is None:
            ap.error(f"{path}: unknown option {key!r}")
        action.required = False
        defaults[action.dest] = value
    ap.set_defaults(**defaults)


def configure_model(args):
    """Hand the model-loading options of the parsed arguments to umr_training.hf."""
    hf.configure(
        tokenizer=args.tokenizer,
        offline=args.offline,
        attn_impl=args.attn_impl,
        lora_targets=args.lora_targets,
        trust_remote_code=args.trust_remote_code,
    )


def save_resolved(args, out):
    """out/run_config.json: the options this run really used (to repeat it)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    data = {k: v for k, v in vars(args).items() if isinstance(v, (str, int, float, bool, list, type(None)))}
    (out / "run_config.json").write_text(json.dumps(data, indent=1, sort_keys=True))


def should_save(epoch, epochs, every):
    """Is there a checkpoint after this epoch?"""
    return every > 0 and (epoch % every == 0 or epoch == epochs)
