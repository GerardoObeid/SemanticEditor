"""Our v2 adapter vs Gemini on the SAME 17 dev sentences (the single-sentence pilot). Descriptive, not a result:
17 sentences from 2 documents, dev split (the adapter's best epoch was chosen on dev, which favours it).

    venv/bin/python comparison/05_gemini/compare_dev17.py <parsed.jsonl of the adapter on these sentences>
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prompt as P  # noqa: E402,F401  (puts 00_common on the path)
import config  # noqa: E402
sys.path.insert(0, str(config.ROOT))
import scorer  # noqa: E402
import sets  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}


def clean(t):
    return re.sub(r"^```[a-z]*\n?|```\s*$", "", t.strip()).strip()


def main():
    T.set_rules("1.1")
    gold = {r["uid"]: r for r in sets.ours_dev()}
    calls = [json.loads(l) for l in open(config.results_dir("05_gemini") / "calls_gemini-3.6-flash.jsonl")]
    gem = {c["uid"]: clean(c["output"]) for c in calls if c["cell"] == "ours-5" and c["split"] == "dev" and c.get("batch", 1) == 1}
    ours = {r["uid"]: (r.get("graph") or "") for r in map(json.loads, open(sys.argv[1]))}
    uids = [u for u in gold if u in gem and u in ours]
    ts = T.TextSide()
    res = {"sentences": len(uids), "documents": len({gold[u]["doc_id"] for u in uids})}
    for name, src in (("our model (v2 adapter)", ours), ("Gemini 3.6 flash, G-ours + 5 shots", gem)):
        preds = [src[u] for u in uids]
        sm = scorer.smatch_views(preds, [gold[u]["graph"] for u in uids])
        cnt, val = T.collect([(gold[u]["text"], p) for u, p in zip(uids, preds)], ts, {})
        s = T.scores(cnt, val, CORE)
        res[name] = {"smatch": sm["plain"], "smatch_role_agnostic": sm["role_agnostic"], "unreadable": sm["unreadable"],
                     "TGF_core": s["TGF"], "F": {c: s[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")},
                     "anchors_text": {c: s[c]["text"] for c in ("NAME", "NUM", "NEG", "EVT")},
                     "validity": s["validity"]}
    # same sentences, only those both systems parsed readably
    ok = [u for u in uids if scorer.smatch_views([ours[u]], [gold[u]["graph"]])["unreadable"] == 0
          and scorer.smatch_views([gem[u]], [gold[u]["graph"]])["unreadable"] == 0]
    res["both_readable"] = {"sentences": len(ok)}
    for name, src in (("our model (v2 adapter)", ours), ("Gemini 3.6 flash, G-ours + 5 shots", gem)):
        res["both_readable"][name] = scorer.smatch_views([src[u] for u in ok], [gold[u]["graph"] for u in ok])["plain"]
    path = config.results_dir("05_gemini") / "compare_dev17.json"
    path.write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
