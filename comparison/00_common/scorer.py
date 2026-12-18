"""One wrapper over the project's scorer (training/umr_training/metrics.py, owned by another session),
so every experiment scores the same way and a change there is caught by tests in one place.

    smatch_views(preds, golds, release)  -> {"plain": F1, "role_agnostic": F1}  (micro, corpus level)

`release=True` for T-release (drops :wiki, :poss -> :possessor, as evaluation/scoring does).
A perturbed or parsed graph that is None counts as an empty prediction (costs recall only).

History: until 2026-12-10 role-agnostic self-match could exceed 1 (two participant roles to the same
child collapsed into duplicate triples, d0177-s008). The parser session fixed it in metrics.py; role-agnostic
numbers computed before that fix shift by a few thousandths, so never mix them with later ones.
"""

import sys

from config import ROOT

sys.path.insert(0, str(ROOT / "training"))
from umr_training import metrics  # noqa: E402


def smatch_views(preds, golds, release=False):
    plain = metrics.smatch_corpus(preds, golds, release=release)
    agnostic = metrics.smatch_corpus(preds, golds, release=release, agnostic=True)
    return {"plain": plain["f1"], "role_agnostic": agnostic["f1"],
            "unscored": plain["unscored"], "unreadable": plain["unreadable_predictions"]}
