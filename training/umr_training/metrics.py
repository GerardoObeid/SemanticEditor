"""Scores of generated graphs: Smatch (repeatable), concept F1, PropBank role violations, node
alignment F1, and the choice of the best beam. Smatch is seeded per pair so an evaluation gives the
same number every time."""

import collections
import contextlib
import io
import random

import smatch

from .graphs import PREDICATE_RE, align_pairs, instances, predicate_roles, repair


class _DeterministicRandom(random.Random):
    """smatch seeds its restarts from OS entropy; here the sequence is fixed per pair, so a whole
    evaluation is repeatable."""

    def __init__(self):
        self._base, self._n = 0, 0
        super().__init__(0)

    def reset(self, base):
        self._base, self._n = base, 0
        super().seed(base)

    def seed(self, a=None, version=2):
        if a is None:
            self._n += 1
            a = self._base * 1000 + self._n
        super().seed(a, version)


smatch.random = _DeterministicRandom()


def _prf(match, test, gold):
    p = match / test if test else 0.0
    r = match / gold if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"p": round(p, 4), "r": round(r, 4), "f1": round(f, 4)}


def _match(pred, gold, i):
    # smatch caches by node mapping only: without clearing, scores leak between pairs
    smatch.match_triple_dict.clear()
    smatch.random.reset(1000 + i)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return smatch.get_amr_match(pred, gold, sent_num=i)
    finally:
        smatch.match_triple_dict.clear()


def smatch_corpus(preds, golds):
    """Micro P/R/F1. An invalid prediction (None) contributes 0 matches and 0 predicted triples: it
    only costs recall."""
    m = t = g = failures = 0
    for i, (p, gold) in enumerate(zip(preds, golds)):
        try:
            gold_n = _match(gold, gold, i)[2]
        except Exception:
            failures += 1
            continue
        if p is None:
            g += gold_n
            continue
        try:
            a, b, c = _match(p, gold, i)
        except Exception:
            failures += 1
            g += gold_n
            continue
        m += a
        t += b
        g += c
    return {**_prf(m, t, g), "unscored": failures}


def violations(graph, inv):
    return sum(
        1
        for c, role in predicate_roles(graph)
        if inv.source_of.get(c) == "propbank" and role not in inv.roles_of[c]
    )


def evaluate(preds, golds, inv):
    """preds: canonical graph strings or None (aligned with golds)."""
    n = len(golds)
    res = {
        "n": n,
        "valid_rate": round(sum(p is not None for p in preds) / max(n, 1), 4),
        "smatch": smatch_corpus(preds, golds),
    }
    cm = ct = cg = 0
    for p, gold in zip(preds, golds):
        gc = collections.Counter(c for _, c in instances(gold))
        pc = collections.Counter(c for _, c in instances(p)) if p else collections.Counter()
        cm += sum((gc & pc).values())
        ct += sum(pc.values())
        cg += sum(gc.values())
    res["concept_f1"] = _prf(cm, ct, cg)
    edges = bad = pred_pred = unknown = 0
    for p in preds:
        if not p:
            continue
        for c, role in predicate_roles(p):
            if inv.source_of.get(c) == "propbank":
                edges += 1
                bad += role not in inv.roles_of[c]
        for _, c in instances(p):
            if PREDICATE_RE.match(c):
                pred_pred += 1
                unknown += c not in inv.source_of
    res["role_violation_rate"] = round(bad / max(edges, 1), 4)
    res["unknown_predicate_rate"] = round(unknown / max(pred_pred, 1), 4)
    return res


def align_metrics(preds, gold_als):
    """Node-level alignment P/R/F1 over (concept, span) pairs of aligned nodes. A prediction that is
    None has no pairs."""
    tp = tpred = tgold = 0
    for p, g in zip(preds, gold_als):
        gp = align_pairs(g)
        pp = align_pairs(p) if p else collections.Counter()
        tp += sum((gp & pp).values())
        tpred += sum(pp.values())
        tgold += sum(gp.values())
    return _prf(tp, tpred, tgold)


def headline(res):
    s = res["smatch"]
    extra = (
        f" | align F1 {res['alignment']['f1']:.3f} (P {res['alignment']['p']:.3f} R {res['alignment']['r']:.3f})"
        if "alignment" in res
        else ""
    )
    return (
        f"smatch F1 {s['f1']:.4f} (P {s['p']:.3f} R {s['r']:.3f}) | valid {res['valid_rate']:.3f} | concept F1 {res['concept_f1']['f1']:.3f} | "
        f"role-viol {res['role_violation_rate']:.3f} | unknown-pred {res['unknown_predicate_rate']:.3f}"
        + extra
    )


def select(beams, inv):
    """beams best-first -> (raw, constrained). raw = top beam if strictly valid as generated;
    constrained = first beam that parses
    (after adding missing closing parentheses) AND uses only PropBank-allowed roles; else the first
    parseable beam; else None.
    """
    raw = beams[0].strip() if beams else None
    raw = raw if raw and repair(raw) == raw else None
    parseable = []
    for b in beams:
        r = repair(b)
        if r is None:
            continue
        parseable.append(r)
        if violations(r, inv) == 0:
            return raw, r
    return raw, (parseable[0] if parseable else None)
