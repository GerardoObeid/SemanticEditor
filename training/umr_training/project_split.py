"""The project's split of dataset v3 (reviewed, "gold") + expansion ("silver").

    python -m umr_training.project_split [--out ../dataset/data/v3/splits.json] [--seed 0]

Split by document, shares measured in sentences, stratified by source group (ATTRIBUTION.jsonl:
news, wikipedia, cosmopedia_stories, cosmopedia_howto, tinystories, arxiv), fixed seed.

  gold (v3 reviewed):  test 25%, validation 10%, train the rest. The earlier test_frozen and test_extra
                       documents stay in the gold test and the earlier dev documents in the gold
                       validation (reviewed/splits.json), so old numbers stay comparable on them.
  silver (expansion):  test 6%, validation 3.6%, train the rest. Rows with `excluded` are skipped.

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


def build(seed=0):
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
    fixed = {d: "test_frozen" for d in old["test_frozen"]}
    fixed |= {d: "test_extra" for d in old["test_extra"]}
    fixed |= {d: "dev" for d in old["dev"]}
    # the earlier dev documents already overshoot some groups, so lower the per-group dev share until
    # the whole gold validation is as close as possible to 10% of the sentences
    want = 0.10 * sum(gold_n.values())
    best = None
    for k in range(0, 101):
        frac = 0.10 - 0.001 * k
        cand = assign(gold_n, groups, fixed, 0.25, frac, seed)
        got = sum(gold_n[d] for d, p in cand.items() if p == "dev")
        if best is None or abs(got - want) < best[0]:
            best = (abs(got - want), cand)
    gold = best[1]
    silver = assign(silver_n, groups, {}, 0.06, 0.036, seed)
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
    plan["_meta"] = {"seed": seed, "gold": "test 25%, dev 10% of v3 reviewed", "silver": "test 6%, dev 3.6% of the kept expansion"}
    return plan, rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(V3 / "splits.json"))
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)
    plan, rep = build(args.seed)
    out = Path(args.out)
    out.write_text(json.dumps(plan, indent=1) + "\n")
    out.with_name(out.stem + "_report.json").write_text(json.dumps(rep, indent=1) + "\n")
    for part in ("gold", "silver"):
        print(part, {k: v for k, v in rep[part]["ALL"].items()})


if __name__ == "__main__":
    main()
