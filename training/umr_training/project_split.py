"""The project's split of dataset v3 (reviewed, "gold") + expansion ("silver").

    python -m umr_training.project_split [--out ../dataset/data/v3/splits.json] [--seed 0]
        [--gold-test 0.25 --gold-dev 0.10 --silver-test 0.06 --silver-dev 0.036] [--free]

Split by document, shares measured in sentences, stratified by source group (ATTRIBUTION.jsonl:
news, wikipedia, cosmopedia_stories, cosmopedia_howto, tinystories, arxiv), fixed seed.

  gold (v3 reviewed):  train 70%, validation 10%, test 20%. The earlier test_frozen and test_extra
                       documents stay in the gold test and the earlier dev documents in the gold
                       validation (reviewed/splits.json), so old numbers stay comparable on them.
  silver (expansion):  train 75%, validation 10%, test 15%. Rows with `excluded` are skipped.

The shares are respected: the build stops if the real share of any part is more than --tolerance (1 point)
away from the one asked for, or if gold is missing from train, validation or test, or a source group of
the gold has no document in train or test.
With --free the earlier documents are not pinned, so a different seed or share gives a completely new split.
Without it those documents stay where they were (they are about 7% of the gold, so a gold test of
at least about 10% can be reached).

Score the gold test and the silver test SEPARATELY (gold is the main number); choose checkpoints on the
gold validation. Writes the splits file and a report next to it."""

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from umr_training import jsonl

ROOT = Path(__file__).resolve().parents[2]
V3 = ROOT / "dataset/data/v3"
ATTRIBUTION = ROOT / "dataset/data/ATTRIBUTION.jsonl"


def group_of(row):
    """Source group of an ATTRIBUTION row."""
    src, cfg, dom = row["source"], row.get("config", ""), row.get("domain", "")
    if "cosmopedia" in src:
        return "cosmopedia_howto" if cfg == "wikihow" else "cosmopedia_stories"
    if "TinyStories" in src:
        return "tinystories"
    if "wikipedia" in src:
        return "wikipedia"
    if dom == "news":
        return "news"
    if dom.startswith("science"):
        return "arxiv"
    raise ValueError(f"no group for {src}/{cfg}/{dom}")


def assign(sizes, groups, fixed, test_frac, dev_frac, seed=0):
    """{doc: "train"|"dev"|<fixed part or "test">}: per group, fixed documents first, then random ones
    that bring the sentence count of test, then of dev, closer to its target."""
    out = dict(fixed)
    by_group = defaultdict(list)
    for d in sorted(sizes):
        by_group[groups[d]].append(d)
    for g in sorted(by_group):
        docs = by_group[g]
        total = sum(sizes[d] for d in docs)
        rng = random.Random(f"{seed}-{g}")
        free = [d for d in docs if d not in fixed]
        rng.shuffle(free)
        for part, frac in (("test", test_frac), ("dev", dev_frac)):
            have = sum(sizes[d] for d in docs if (out.get(d) or "").startswith(part))
            for d in list(free):
                if abs(have + sizes[d] - frac * total) < abs(have - frac * total):
                    out[d] = part
                    have += sizes[d]
                    free.remove(d)
        for d in free:
            out[d] = "train"
    return out


def build(seed=0, gold_test=0.20, gold_dev=0.10, silver_test=0.15, silver_dev=0.10, keep_old=True, tolerance=0.01):
    attr = {r["doc_id"]: r for r in jsonl.read(ATTRIBUTION)}
    old = json.loads((V3 / "reviewed/splits.json").read_text())
    gold_n, silver_n = defaultdict(int), defaultdict(int)
    for s in jsonl.read(V3 / "reviewed/sentences.jsonl"):
        gold_n[s["doc_id"]] += 1
    for s in jsonl.read(V3 / "expansion/model_output/sentences.jsonl"):
        if not s.get("excluded"):
            silver_n[s["doc_id"]] += 1
    assert not set(gold_n) & set(silver_n), "a document is in both parts"
    groups = {d: group_of(attr[d]) for d in list(gold_n) + list(silver_n)}
    fixed = {}
    if keep_old:
        fixed = {d: "test_frozen" for d in old["test_frozen"]}
        fixed |= {d: "test_extra" for d in old["test_extra"]}
        fixed |= {d: "dev" for d in old["dev"]}
    # the earlier test and dev documents already overshoot some groups, so lower the per-group shares until
    # the whole gold test and validation are as close as possible to what was asked
    total = sum(gold_n.values())
    best = None
    for kt in range(0, 61):
        for kd in range(0, 101):
            ft = max(gold_test - 0.001 * kt, 0.0)
            fd = max(gold_dev - gold_dev * 0.01 * kd, 0.0)
            cand = assign(gold_n, groups, fixed, ft, fd, seed)
            got_t = sum(gold_n[d] for d, p in cand.items() if p.startswith("test"))
            got_d = sum(gold_n[d] for d, p in cand.items() if p == "dev")
            miss = abs(got_t - gold_test * total) + abs(got_d - gold_dev * total)
            if best is None or miss < best[0]:
                best = (miss, cand)
            if miss <= 2:
                break
        if best[0] <= 2:
            break
    gold = best[1]
    silver = assign(silver_n, groups, {}, silver_test, silver_dev, seed)
    plan = {"gold": defaultdict(list), "silver": defaultdict(list)}
    for part, a in (("gold", gold), ("silver", silver)):
        for d, p in sorted(a.items()):
            plan[part][p].append(d)
    plan = {k: dict(v) for k, v in plan.items()}
    rep = {}
    for part, a, n in (("gold", gold, gold_n), ("silver", silver, silver_n)):
        table = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for d, p in a.items():
            kind = "test" if p.startswith("test") else p
            for key in (groups[d], "ALL"):
                table[key][kind][0] += 1
                table[key][kind][1] += n[d]
        rep[part] = {g: {k: {"docs": v[0], "sentences": v[1]} for k, v in t.items()} for g, t in sorted(table.items())}
    check_shares(rep, {"gold": (gold_test, gold_dev), "silver": (silver_test, silver_dev)}, tolerance)
    plan["_meta"] = {
        "seed": seed,
        "keep_old_test_and_dev": keep_old,
        "gold": f"test {gold_test:.1%}, dev {gold_dev:.1%} of v3 reviewed",
        "silver": f"test {silver_test:.1%}, dev {silver_dev:.1%} of the kept expansion",
    }
    return plan, rep


def check_shares(rep, asked, tolerance):
    """Stop when a real share is further than `tolerance` from the one asked for, or when gold is missing
    from a part (or a source group of the gold from train or test)."""
    problems = []
    for pool, (test, dev) in asked.items():
        total = sum(v["sentences"] for v in rep[pool]["ALL"].values())
        want = {"test": test, "dev": dev, "train": 1 - test - dev}
        for part, share in want.items():
            got = rep[pool]["ALL"].get(part, {"sentences": 0})["sentences"] / total
            if abs(got - share) > tolerance:
                problems.append(f"{pool} {part}: asked {share:.1%}, got {got:.1%}")
    for group, parts in rep["gold"].items():
        for part in ("train", "test") if group != "ALL" else ("train", "dev", "test"):
            if parts.get(part, {"docs": 0})["docs"] == 0:
                problems.append(f"gold {group} has no document in {part}")
    if problems:
        raise SystemExit(
            "The split does not respect the shares (tolerance %.1f points):\n  " % (tolerance * 100)
            + "\n  ".join(problems)
            + "\nTry another --seed, --free, or other shares."
        )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(V3 / "splits.json"))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--gold-test", type=float, default=0.20, help="share of the gold SENTENCES (0.20 = 20%%)")
    ap.add_argument("--gold-dev", type=float, default=0.10)
    ap.add_argument("--silver-test", type=float, default=0.15, help="share of the kept silver sentences")
    ap.add_argument("--silver-dev", type=float, default=0.10)
    ap.add_argument(
        "--free",
        action="store_true",
        help="do not keep the earlier test_frozen / test_extra / dev documents in place: every document is "
        "drawn at random (still by source group), so any share can be reached and old scores stop being comparable",
    )
    ap.add_argument(
        "--tolerance",
        type=float,
        default=0.01,
        help="largest allowed distance between a requested share and the real one (0.01 = 1 point)",
    )
    args = ap.parse_args(argv)
    plan, rep = build(
        args.seed, args.gold_test, args.gold_dev, args.silver_test, args.silver_dev, not args.free, args.tolerance
    )
    out = Path(args.out)
    out.write_text(json.dumps(plan, indent=1) + "\n")
    out.with_name(out.stem + "_report.json").write_text(json.dumps(rep, indent=1) + "\n")
    for part in ("gold", "silver"):
        print(part, {k: v for k, v in rep[part]["ALL"].items()})


if __name__ == "__main__":
    main()
