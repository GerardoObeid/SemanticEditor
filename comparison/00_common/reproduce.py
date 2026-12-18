"""Reproduction check: the v2 adapter's stored parse of T-ours, scored by our scorer wrapper, must give
the run's own plain Smatch (0.8016) before any other result is trusted.

    venv/bin/python comparison/00_common/reproduce.py
Input (copied from the Kaggle run, not in the repo's history): results/<date>/00_common/inputs/.
The scored graph is the `constrained` field; rows are matched to T-ours by uid.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import scorer  # noqa: E402
import sets  # noqa: E402

EXPECTED_PLAIN = 0.8016
TOLERANCE = 0.0005


def main():
    inputs = config.results_dir("00_common") / "inputs"
    with open(inputs / "v2_adapter_T-ours_predictions.jsonl") as f:
        parsed = {r["uid"]: r for r in map(json.loads, f)}
    rows = sets.t_ours()
    missing = [r["uid"] for r in rows if r["uid"] not in parsed]
    preds = [(parsed.get(r["uid"]) or {}).get("constrained") or None for r in rows]
    gold_same = sum(1 for r in rows if r["uid"] in parsed and parsed[r["uid"]]["gold"] == r["graph"])
    res = scorer.smatch_views(preds, [r["graph"] for r in rows], release=False)
    out = {"sentences": len(rows), "missing_uids": len(missing), "gold_identical_to_T-ours": gold_same,
           "plain": res["plain"], "role_agnostic": res["role_agnostic"], "expected_plain": EXPECTED_PLAIN,
           "reproduced": abs(res["plain"] - EXPECTED_PLAIN) <= TOLERANCE and not missing}
    (config.results_dir("00_common") / "reproduction.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    sys.exit(0 if out["reproduced"] else 1)


if __name__ == "__main__":
    main()
