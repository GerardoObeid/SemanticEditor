"""Make train / dev / test splits BY DOCUMENT with the share you ask for, measured in SENTENCES.

    python -m umr_training.splits --input ../dataset/data/v2/sentences.jsonl --out splits.json \\
        --dev-frac 0.1 --test-frac 0.2 [--seed 0] [--group-by doc_id] \\
        [--eval-pool set=new20,new40] [--stratify-by set]

Documents vary from 1 to 100 sentences, so "20% of the documents" is not 20% of the data. Here the
share is of the sentences, and whole documents are moved (no document is in two splits). Documents are
shuffled with --seed and added to a split while that brings its size closer to the target, so the real
share lands within a few sentences of the request; the real numbers are printed and written to
<out stem>_report.json.

--eval-pool FIELD=v1,v2   only documents whose rows ALL have FIELD in {v1, v2} can go to dev or test
                          (e.g. gold documents only). Without it dev and test are drawn from everything.
                          If the pool is smaller than the share asked for, you get less and a warning.
--stratify-by FIELD       keep the share inside every value of FIELD (e.g. the source of the
                          documents), so dev and test mirror the mix of the training data.

Output: {"train": [doc ids], "dev": [...], "test": [...]}, read by sentence_parser.prepare_data and
doclevel.prepare_data with --splits."""

import argparse
import collections
import json
import random
import sys
from pathlib import Path

from . import jsonl


def group_rows(rows, group_by, stratify_by="", pool=None):
    """{doc: {"n": sentences, "stratum": value, "eligible": bool}}"""
    groups = {}
    for row in rows:
        g = groups.setdefault(
            str(row[group_by]), {"n": 0, "strata": set(), "eligible": True}
        )
        g["n"] += 1
        if stratify_by:
            g["strata"].add(str(row.get(stratify_by)))
        if pool and str(row.get(pool[0])) not in pool[1]:
            g["eligible"] = False
    for name, g in groups.items():
        g["stratum"] = sorted(g.pop("strata"))[0] if stratify_by else ""
    return groups


def pick(candidates, sizes, target, rng):
    """Shuffle the candidates and keep each one that brings the total closer to `target`."""
    order = sorted(candidates)
    rng.shuffle(order)
    chosen, total = [], 0
    for doc in order:
        if abs(total + sizes[doc] - target) < abs(total - target):
            chosen.append(doc)
            total += sizes[doc]
    return chosen


def make_splits(rows, dev_frac, test_frac, seed=0, group_by="doc_id", stratify_by="", pool=None):
    """(splits {"train", "dev", "test": [doc ids]}, warnings)"""
    if dev_frac < 0 or test_frac < 0 or dev_frac + test_frac >= 1:
        raise ValueError("dev-frac + test-frac must be below 1")
    groups = group_rows(rows, group_by, stratify_by, pool)
    sizes = {d: g["n"] for d, g in groups.items()}
    strata = collections.defaultdict(list)
    for doc, g in groups.items():
        strata[g["stratum"]].append(doc)
    rng = random.Random(seed)
    taken = {"test": [], "dev": []}
    warnings = []
    for part, frac in (("test", test_frac), ("dev", dev_frac)):
        for stratum in sorted(strata):
            docs = strata[stratum]
            total = sum(sizes[d] for d in docs)
            used = {d for p in taken.values() for d in p}
            free = [d for d in docs if groups[d]["eligible"] and d not in used]
            target = frac * total
            chosen = pick(free, sizes, target, rng)
            got = sum(sizes[d] for d in chosen)
            taken[part] += chosen
    every = sum(sizes.values())
    for part, frac in (("test", test_frac), ("dev", dev_frac)):
        got = sum(sizes[d] for d in taken[part]) / every
        if frac and got < 0.9 * frac:
            warnings.append(
                f"{part}: asked {frac:.1%} of the sentences, got {got:.1%} "
                "(the eval pool is too small or a stratum is empty)"
            )
    held = set(taken["test"]) | set(taken["dev"])
    splits = {
        "train": sorted(set(groups) - held),
        "dev": sorted(taken["dev"]),
        "test": sorted(taken["test"]),
    }
    return splits, warnings


def report(splits, rows, group_by, dev_frac, test_frac, args=None):
    where = {d: name for name, docs in splits.items() for d in docs}
    count = collections.Counter(where[str(r[group_by])] for r in rows)
    total = sum(count.values())
    return {
        "asked": {"dev": dev_frac, "test": test_frac},
        "sentences": dict(count),
        "documents": {k: len(v) for k, v in splits.items()},
        "share_of_sentences": {k: round(count[k] / total, 4) for k in splits},
        "args": args or {},
    }


def parse_pool(text):
    if not text:
        return None
    field, _, values = text.partition("=")
    if not values:
        raise SystemExit("--eval-pool wants FIELD=value1,value2")
    return field, {v.strip() for v in values.split(",")}


def silver_fields(rows):
    """Names of the fields (tier, source, part, set) whose values mark unreviewed rows."""
    found = set()
    for r in rows:
        for f in ("tier", "source", "part", "set"):
            v = str(r.get(f, "")).lower()
            if "expansion" in v or "silver" in v:
                found.add(f)
    return sorted(found)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--input", required=True, help="sentences.jsonl (one row per sentence)")
    ap.add_argument("--out", required=True, help="splits.json to write")
    ap.add_argument("--dev-frac", type=float, default=0.1, help="share of the SENTENCES (0.1 = 10%%)")
    ap.add_argument("--test-frac", type=float, default=0.2, help="share of the SENTENCES (0.2 = 20%%)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--group-by", default="doc_id", help="rows with the same value stay together")
    ap.add_argument("--eval-pool", default="", help="FIELD=v1,v2: only these can be dev/test")
    ap.add_argument("--stratify-by", default="", help="FIELD: keep the shares inside each value")
    ap.add_argument(
        "--allow-silver-eval",
        action="store_true",
        help="allow dev/test to be drawn from rows marked expansion/silver (not recommended)",
    )
    args = ap.parse_args(argv)
    rows = jsonl.read(args.input)
    marked = silver_fields(rows)
    if marked and not args.eval_pool and not args.allow_silver_eval:
        raise SystemExit(
            f"The input has silver/expansion rows (field {marked}). Without --eval-pool, dev and test would "
            "be drawn from them and gold test documents would move into train. Pass --eval-pool FIELD=gold_value "
            "(or use the project's fixed split, reviewed/splits.json, with sentence_parser.prepare_data "
            "--source v3+expansion), or --allow-silver-eval to force it."
        )
    splits, warnings = make_splits(
        rows,
        args.dev_frac,
        args.test_frac,
        args.seed,
        args.group_by,
        args.stratify_by,
        parse_pool(args.eval_pool),
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(splits, indent=1))
    rep = report(splits, rows, args.group_by, args.dev_frac, args.test_frac, vars(args))
    out.with_name(out.stem + "_report.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("asked", "sentences", "documents", "share_of_sentences")}))
    for w in warnings:
        print("WARNING:", w, file=sys.stderr)


if __name__ == "__main__":
    main()
