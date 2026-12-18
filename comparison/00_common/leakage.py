"""Leakage check: normalised-text overlap between every test set and every training or shot pool.

    venv/bin/python comparison/00_common/leakage.py

Exit status 1 if any test sentence also occurs in a pool it must not touch. A pool listed under
ALLOWED is not checked (none is allowed today).
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sets  # noqa: E402
from config import results_dir  # noqa: E402


def normalise(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def overlap(test_rows, pool_rows):
    pool = {normalise(r["text"]) for r in pool_rows}
    return sorted({r["uid"] for r in test_rows if normalise(r["text"]) in pool})


def check():
    tests = {"T-ours": sets.t_ours(), "T-release": sets.t_release()}
    pools = {"ours_train": sets.ours_train(), "ours_dev": sets.ours_dev(),
             "release_train": sets.release_train(), "release_dev": sets.release_dev()}
    report = {}
    for tname, trows in tests.items():
        for pname, prows in pools.items():
            report[f"{tname} vs {pname}"] = overlap(trows, prows)
    # the two test sets must not share a sentence either
    report["T-ours vs T-release"] = overlap(tests["T-ours"], tests["T-release"])
    return report


if __name__ == "__main__":
    report = check()
    for name, uids in report.items():
        print(f"{name:34} {len(uids):3} overlapping sentences")
    (results_dir("00_common") / "leakage.json").write_text(json.dumps(report, indent=1))
    sys.exit(1 if any(report.values()) else 0)
