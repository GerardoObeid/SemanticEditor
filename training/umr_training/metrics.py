"""Scores of generated graphs: Smatch (repeatable), concept F1, PropBank role violations, node
alignment F1, and the choice of the best beam. Smatch is seeded per pair so an evaluation gives the
same number every time."""

import collections
import contextlib
import io
import random
import re

import penman
import smatch

from .graphs import (
    PREDICATE_RE,
    align_pairs,
    duplicate_variables,
    instances,
    predicate_roles,
    repair,
    unique_tree,
    unique_variables,
)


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


QUOTED = re.compile(r'"[^"]*"')


PARTICIPANT = re.compile(
    r"^:(?:ARG\d|actor|theme|undergoer|experiencer|stimulus|goal|recipient)(?:-of)?$"
)


def _rewrite_roles(tree, release, agnostic):
    """The tree with its relations changed: `release` drops :wiki and writes :poss as :possessor
    (the release data); `agnostic` writes every participant relation (:ARG0-:ARG9, :actor, :theme,
    :undergoer, :experiencer, :stimulus, :goal, :recipient and their -of inverses) as :ROLE. Two
    :ROLE branches to the same child (a node with :ARG0 and :ARG1 to one variable) become one,
    otherwise a graph would match itself more than once and score above 1."""

    def role(name):
        if release and name == ":poss":
            return ":possessor"
        if agnostic and PARTICIPANT.match(name):
            return ":ROLE"
        return name

    def walk(node):
        var, branches = node
        kept = [(r, x) for r, x in branches if not (release and r == ":wiki")]
        out, seen = [], set()
        for r, x in kept:
            r2 = role(r)
            if agnostic and r2 == ":ROLE":
                key = x[0] if isinstance(x, tuple) else x
                if key in seen:
                    continue
                seen.add(key)
            out.append((r2, walk(x) if isinstance(x, tuple) else x))
        return var, out

    return penman.Tree(walk(tree.node), metadata=tree.metadata)


def prepare(graph, release=False, agnostic=False):
    """The graph in a form Smatch reads: re-encoded through penman with duplicated variables
    renamed, and the colons inside quoted strings ("21:00") replaced by a placeholder (Smatch's old
    reader splits on every colon). It is applied to prediction and gold alike, so both strings stay
    equal. With `release` and `agnostic` the relations are rewritten first (see `_rewrite_roles`).
    Raises when penman cannot read the graph."""
    tree = penman.parse(graph)
    if release or agnostic:
        tree = _rewrite_roles(tree, release, agnostic)
    text = penman.format(unique_tree(tree), indent=None)
    return QUOTED.sub(lambda m: m.group(0).replace(":", "_COLON_"), text)


def _match(pred, gold, i):
    # smatch caches by node mapping only: without clearing, scores leak between pairs
    smatch.match_triple_dict.clear()
    smatch.random.reset(1000 + i)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return smatch.get_amr_match(pred, gold, sent_num=i)
    finally:
        smatch.match_triple_dict.clear()


def smatch_corpus(preds, golds, release=False, agnostic=False):
    """Micro P/R/F1. An invalid prediction (None), or one that Smatch cannot read, contributes 0
    matches and 0 predicted triples: it only costs recall. `unreadable_predictions` counts the
    second kind; `unscored` counts every sentence that failed (a gold that cannot be read is left
    out of the totals). `agnostic=True` scores with every participant role written as one label
    (guidelines section 10); `release=True` first drops :wiki and maps :poss to :possessor, for
    comparison with the release data."""
    m = t = g = failures = unreadable = 0
    for i, (p, gold) in enumerate(zip(preds, golds)):
        try:
            gold = prepare(gold, release, agnostic)
            gold_n = _match(gold, gold, i)[2]
        except Exception:
            failures += 1
            continue
        if p is None:
            g += gold_n
            continue
        try:
            a, b, c = _match(prepare(p, release, agnostic), gold, i)
        except Exception:
            failures += 1
            unreadable += 1
            g += gold_n
            continue
        m += a
        t += b
        g += c
    return {**_prf(m, t, g), "unscored": failures, "unreadable_predictions": unreadable}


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
    """beams best-first -> (raw, constrained). A beam is clean when every variable has one instance.
    raw = the top beam if strictly valid as generated (duplicated variables renamed).
    constrained = the first beam that parses (after adding missing closing parentheses), is clean
    AND uses only PropBank-allowed roles; else the first clean parseable beam; else the first
    parseable beam with its duplicated variables renamed; else None."""
    raw = beams[0].strip() if beams else None
    raw = unique_variables(raw) if raw and repair(raw) == raw else None
    parseable = []
    for b in beams:
        r = repair(b)
        if r is None:
            continue
        parseable.append(r)
        if not duplicate_variables(r) and violations(r, inv) == 0:
            return raw, r
    clean = [r for r in parseable if not duplicate_variables(r)]
    if clean:
        return raw, clean[0]
    return raw, (unique_variables(parseable[0]) if parseable else None)
