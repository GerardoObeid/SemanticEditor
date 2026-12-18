"""Experiment 03b: the validator on EVERY gold sentence of the release, duplicates kept (627 blocks, 94 files).
Placeholder blocks (not_in_release) and auto-converted blocks (partial_conversion) are left out; nothing else is filtered.
Our side is read from validator_n0.json (experiment 03).

    venv/bin/python comparison/03_validator/release_all_gold.py
"""
import collections
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
spec = importlib.util.spec_from_file_location("val03", HERE / "run.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)
spec = importlib.util.spec_from_file_location("prep", ROOT / "umr_data/prepare_data.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)


def main():
    docs = {}
    with tempfile.TemporaryDirectory() as tmp:
        for f in sorted((ROOT / "umr_data/data/english").glob("*.umr")):
            keep = []
            for lines in P.read_blocks(f):
                b = P.parse_block(lines)
                if b["tier"] == "gold" and b["text"] and b["sent_graph"] and "umr-empty" not in b["sent_graph"]:
                    keep.append("\n".join(lines) + "\n")
            if keep:
                g = Path(tmp) / f.name
                g.write_text(V.convert("".join("#" * 80 + "\n" + re.sub(r"(?m)^#{80}\n", "", k) for k in keep)))
                docs[f.stem] = V.validate(g)
    sents = sum(s for s, _ in docs.values())
    tot = collections.Counter()
    for _, tags in docs.values():
        tot.update(tags)
    groups = collections.Counter()
    for t, c in tot.items():
        groups[V.group(t)] += c
    out = {"documents": len(docs), "sentences": sents, "by_group": dict(groups), "by_tag": dict(tot.most_common()),
           "per_1000": {g: round(1000 * c / sents, 1) for g, c in groups.items()},
           "docs_with_no_sentence_level_error": sum(1 for _, t in docs.values() if not any(V.group(x) in ("Sentence", "Alignment") for x in t))}
    d = config.results_dir("03_validator")
    (d / "validator_release_all_gold.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "by_tag"}, indent=1))
    print({k: v for k, v in list(out["by_tag"].items())[:10]})


if __name__ == "__main__":
    main()
