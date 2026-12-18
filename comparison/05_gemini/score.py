"""Score the cached Gemini outputs of one model/cell/set/split against gold: Smatch (plain, role-agnostic) and TGF-core
(rules 1.1) of the predictions beside the TGF-core of the gold on the SAME sentences. Only the sentences that were called.

    venv/bin/python comparison/05_gemini/score.py --model gemini-3.6-flash --cell ours-5 --test T-ours --split dev
"""

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prompt as P  # noqa: E402  (puts 00_common on the path)
import config  # noqa: E402
sys.path.insert(0, str(config.ROOT))
import scorer  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}


def clean(text):
    text = re.sub(r"^```[a-z]*\n?|```\s*$", "", text.strip()).strip()
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--cell", required=True)
    ap.add_argument("--test", default="T-ours")
    ap.add_argument("--split", default="dev")
    a = ap.parse_args()
    T.set_rules("1.1")
    rows = {"test": P.TESTS[a.test], "dev": sets.ours_dev if a.test == "T-ours" else sets.release_dev}[a.split]()
    gold = {r["uid"]: r for r in rows}
    calls = [json.loads(l) for l in (config.results_dir("05_gemini") / f"calls_{a.model}.jsonl").read_text().splitlines()]
    calls = [c for c in calls if c["cell"] == a.cell and c["set"] == a.test and c["split"] == a.split]
    got = {}
    for c in calls:
        if c.get("batch", 1) > 1:
            blocks = P.split_batch(c["output"], len(c["uids"]))
            for k, u in enumerate(c["uids"], 1):
                got[u] = clean(blocks.get(k, ""))
        else:
            got[c["uid"]] = clean(c["output"])
    uids = [u for u in gold if u in got]
    preds = [got[u] for u in uids]
    golds = [gold[u]["graph"] for u in uids]
    release = a.test == "T-release"
    sm = scorer.smatch_views(preds, golds, release=release)
    ts = T.TextSide()
    pairs_p = [(gold[u]["text"], p) for u, p in zip(uids, preds)]
    pairs_g = [(gold[u]["text"], g) for u, g in zip(uids, golds)]
    out = {"model": a.model, "cell": a.cell, "set": f"{a.test}/{a.split}", "sentences": len(uids), "smatch": sm,
           "date": sorted({c["date"] for c in calls}), "template": sorted({c["template"][:12] for c in calls})}
    for name, pairs in (("gemini", pairs_p), ("gold", pairs_g)):
        cnt, val = T.collect(pairs, ts, {})
        r = T.scores(cnt, val, CORE)
        out[f"TGF_core_{name}"] = r["TGF"]
        out[f"F_{name}"] = {c: r[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")}
    per = []
    for name, pairs in (("gemini", pairs_p),):
        for (text, g), u in zip(pairs, uids):
            cnt1, _ = T.collect([(text, g)], ts, {})
            per.append({"uid": u, "TGF_core_sentence": T.sentence_tgf(cnt1, CORE)})
    out["sentence_level"] = per
    out["tokens"] = {"in": sum(c["tin"] for c in calls), "out": sum(c["tout"] for c in calls), "requests": len(calls)}
    path = config.results_dir("05_gemini") / f"score_{a.model}_{a.cell}_{a.test}_{a.split}.json"
    path.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
