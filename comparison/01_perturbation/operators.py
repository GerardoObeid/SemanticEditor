"""Perturbation operators on a sentence graph. The TEXT is never touched.

Each operator is `op(triples, ctx, rng) -> new triples or None` where None means "this sentence has
no target for the operator" (not eligible). Operators act on ONE target per sentence, so severity =
the share of eligible sentences that receive one unit of damage.

Expected effect (who should see it):
  TGF-visible   NAME-del NAME-chg | NUM-chg NUM-del | NEG-drop NEG-add | EVT-rep EVT-del |
                SAY-del SAY-add | INS-NAME INS-EVT INS-NUM (precision of the touched category)
  TGF-blind     ROLE-swap ASPECT-chg MODAL-chg REWIRE (Smatch sees them, TGF must not)
  invariance    RENAME-vars REORDER (nothing may change: any change is a bug)
"""

import re
import sys
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from evaluation.tgf import metric as T  # noqa: E402

SENSE = re.compile(r"-\d\d$")
NOT_NUMBER_ROLES = (":polarity", ":aspect", ":modal-strength", ":mode", ":refer-person",
                    ":refer-number", ":wiki", ":degree")      # same exclusions as tgf.graph_anchors
ASPECTS = ["state", "habitual", "activity", "endeavor", "performance", "process"]
MODALS = ["full-affirmative", "partial-affirmative", "neutral-affirmative", "full-negative"]

EXPECTED = {   # operator -> categories that must move ("" = none)
    "NAME-del": "NAME", "NAME-chg": "NAME", "NUM-chg": "NUM", "NUM-del": "NUM",
    "NEG-drop": "NEG", "NEG-add": "NEG", "EVT-rep": "EVT", "EVT-del": "EVT",
    "SAY-del": "SAY", "SAY-add": "SAY", "INS-NAME": "NAME", "INS-EVT": "EVT", "INS-NUM": "NUM",
    "ROLE-swap": "", "ASPECT-chg": "", "MODAL-chg": "", "REWIRE": "",
    "RENAME-vars": "", "REORDER": "",
}
GROUP = {**{k: "TGF-visible" for k in list(EXPECTED)[:13]},
         **{k: "TGF-blind" for k in ("ROLE-swap", "ASPECT-chg", "MODAL-chg", "REWIRE")},
         **{k: "invariance" for k in ("RENAME-vars", "REORDER")}}


class Ctx:
    """Facts of one graph, computed once: concepts by variable, events, names, top."""

    def __init__(self, triples, top, event_pool):
        self.top = top
        self.inst = {s: t for s, r, t in triples if r == ":instance"}
        self.event_pool = event_pool
        self.events = [v for v, c in self.inst.items() if SENSE.search(c) and not T.ABSTRACT.search(c)]
        self.say = [v for v in self.events if self.inst[v].rsplit("-", 1)[0].split("-")[0] in T.SAY]
        self.name_nodes = [v for v, c in self.inst.items() if c == "name"]
        attrs = {(s, r, t) for s, r, t in triples if r != ":instance" and not _is_var(t, self.inst)}
        self.attrs = attrs
        self.numbers = [(s, r, t) for s, r, t in triples if (s, r, t) in attrs and r not in NOT_NUMBER_ROLES
                        and not (self.inst.get(s) == "name" and r.startswith(":op"))
                        and T.num_norm(t) is not None and str(T.num_norm(t)).isdigit()]


def _is_var(target, inst):
    return target in inst


def _fresh(triples, n=1):
    used = {s for s, _, _ in triples}
    out, i = [], 0
    while len(out) < n:
        i += 1
        if f"zz{i}" not in used:
            out.append(f"zz{i}")
    return out


def _pick(rng, items):
    return items[rng.randrange(len(items))]


# ---------------------------------------------------------------- TGF-visible
def name_del(tr, c, rng):
    if not c.name_nodes:
        return None
    n = _pick(rng, c.name_nodes)
    return [(s, r, t) for s, r, t in tr
            if s != n and t != n and not (r == ":wiki")]


def name_chg(tr, c, rng):
    if not c.name_nodes:
        return None
    n = _pick(rng, c.name_nodes)
    return [(s, r, '"Zzzqx"' if s == n and r.startswith(":op") else t) for s, r, t in tr]


def num_chg(tr, c, rng):
    if not c.numbers:
        return None
    target = _pick(rng, c.numbers)
    new = str(int(float(T.num_norm(target[2]))) + 7)
    return [(s, r, new) if (s, r, t) == target else (s, r, t) for s, r, t in tr]


def num_del(tr, c, rng):
    if not c.numbers:
        return None
    target = _pick(rng, c.numbers)
    return [x for x in tr if x != target]


def neg_drop(tr, c, rng):
    pols = [x for x in tr if x[1] == ":polarity" and x[2] == "-"]
    if not pols:
        return None
    return [x for x in tr if x != _pick(rng, pols)]


def neg_add(tr, c, rng):
    free = [v for v in c.events if (v, ":polarity", "-") not in tr]
    if not free:
        return None
    return tr + [(_pick(rng, free), ":polarity", "-")]


def evt_rep(tr, c, rng):
    if not c.events:
        return None
    v = _pick(rng, c.events)
    old = c.inst[v]
    others = [x for x in c.event_pool if x.split("-")[0] != old.split("-")[0]]
    new = _pick(rng, others)
    return [(s, r, new if (s == v and r == ":instance") else t) for s, r, t in tr]


def evt_del(tr, c, rng):
    """The event concept becomes a non-event (`thing`): the node and its arguments stay."""
    if not c.events:
        return None
    v = _pick(rng, c.events)
    return [(s, r, "thing" if (s == v and r == ":instance") else t) for s, r, t in tr]


def say_del(tr, c, rng):
    if not c.say:
        return None
    v = _pick(rng, c.say)
    return [(s, r, "thing" if (s == v and r == ":instance") else t) for s, r, t in tr]


def say_add(tr, c, rng):
    (z,) = _fresh(tr)
    return tr + [(z, ":instance", "say-01"), (c.top, ":ARG1-of", z)]


def ins_name(tr, c, rng):
    z, n = _fresh(tr, 2)
    return tr + [(z, ":instance", "person"), (n, ":instance", "name"), (n, ":op1", '"Zzzqx"'),
                 (z, ":name", n), (c.top, ":mod", z)]


def ins_evt(tr, c, rng):
    (z,) = _fresh(tr)
    return tr + [(z, ":instance", "zorble-01"), (c.top, ":ARG1-of", z)]


def ins_num(tr, c, rng):
    return tr + [(c.top, ":quant", "977")]


# ---------------------------------------------------------------- TGF-blind
def role_swap(tr, c, rng):
    both = [v for v in c.events if (v in {s for s, r, t in tr if r == ":ARG0"})
            and (v in {s for s, r, t in tr if r == ":ARG1"})]
    if not both:
        return None
    v = _pick(rng, both)
    swap = {":ARG0": ":ARG1", ":ARG1": ":ARG0"}
    return [(s, swap[r], t) if s == v and r in swap else (s, r, t) for s, r, t in tr]


def _attr_change(role, values):
    def op(tr, c, rng):
        hits = [x for x in tr if x[1] == role and x[2] in values]
        if not hits:
            return None
        s, r, t = _pick(rng, hits)
        new = _pick(rng, [v for v in values if v != t])
        return [(a, b, new) if (a, b, d) == (s, r, t) else (a, b, d) for a, b, d in tr]
    return op


def rewire(tr, c, rng):
    """Move one relation (not an attribute, not :instance) to hang from the top node."""
    cand = [(s, r, t) for s, r, t in tr
            if r != ":instance" and t in c.inst and s != c.top and t != c.top and s != t]
    if not cand:
        return None
    s, r, t = _pick(rng, cand)
    return [(c.top, r, t) if (a, b, d) == (s, r, t) else (a, b, d) for a, b, d in tr]


# ---------------------------------------------------------------- invariance controls
def rename_vars(tr, c, rng):
    mapping = {}
    for s, _, _ in tr:
        mapping.setdefault(s, f"q{len(mapping)}")
    mapping.setdefault(c.top, f"q{len(mapping)}")
    c.new_top = mapping[c.top]
    return [(mapping[s], r, mapping.get(t, t) if t in c.inst else t) for s, r, t in tr]


def reorder(tr, c, rng):
    first = [x for x in tr if x[1] == ":instance"]
    rest = [x for x in tr if x[1] != ":instance"]
    rng.shuffle(rest)
    return first + rest


OPERATORS = {
    "NAME-del": name_del, "NAME-chg": name_chg, "NUM-chg": num_chg, "NUM-del": num_del,
    "NEG-drop": neg_drop, "NEG-add": neg_add, "EVT-rep": evt_rep, "EVT-del": evt_del,
    "SAY-del": say_del, "SAY-add": say_add, "INS-NAME": ins_name, "INS-EVT": ins_evt,
    "INS-NUM": ins_num, "ROLE-swap": role_swap,
    "ASPECT-chg": _attr_change(":aspect", ASPECTS), "MODAL-chg": _attr_change(":modal-strength", MODALS),
    "REWIRE": rewire, "RENAME-vars": rename_vars, "REORDER": reorder,
}


# ---------------------------------------------------------------- 01q: extra operators (kept apart from OPERATORS on purpose,
# so that the scripts that loop over OPERATORS (core.py, run.py, rel.py) are not changed)
ARGROLE = re.compile(r"^:ARG\d$")


def sense_chg(tr, c, rng):
    """The sense number of one event changes (buy-01 -> buy-02): same word, other PropBank sense."""
    if not c.events:
        return None
    v = _pick(rng, c.events)
    old = c.inst[v]
    n = int(old[-2:])
    new = old[:-2] + f"{(n % 9) + 1:02d}"
    return [(s, r, new if (s == v and r == ":instance") else t) for s, r, t in tr]


def name_swap(tr, c, rng):
    """Two name nodes exchange their strings (Spain's graph carries Portugal and the other way round)."""
    ops = {n: sorted([x for x in tr if x[0] == n and x[1].startswith(":op")]) for n in c.name_nodes}
    pairs = [(a, b) for i, a in enumerate(ops) for b in list(ops)[i + 1:]
             if [x[2] for x in ops[a]] != [x[2] for x in ops[b]] and [x[1] for x in ops[a]] == [x[1] for x in ops[b]]]  # same number of words: a clean swap
    if not pairs:
        return None
    a, b = _pick(rng, pairs)
    ta, tb = {x[1]: x[2] for x in ops[a]}, {x[1]: x[2] for x in ops[b]}
    out = []
    for s, r, t in tr:
        if s == a and r in ta:
            t = tb.get(r, t)
        elif s == b and r in tb:
            t = ta.get(r, t)
        out.append((s, r, t))
    return out


def neg_move(tr, c, rng):
    """The negation moves from the event that carries it to another event that has none."""
    pols = [x for x in tr if x[1] == ":polarity" and x[2] == "-" and x[0] in c.events]
    if not pols:
        return None
    s, r, t = _pick(rng, pols)
    free = [v for v in c.events if v != s and (v, ":polarity", "-") not in tr]
    if not free:
        return None
    w = _pick(rng, free)
    return [(w, r, t) if x == (s, r, t) else x for x in tr]


def arg_del(tr, c, rng):
    """One argument and everything that hangs only from it disappears."""
    cand = [(s, r, t) for s, r, t in tr if ARGROLE.match(r) and t in c.inst and c.inst[t] != "name"]
    if not cand:
        return None
    drop = _pick(rng, cand)
    rest = [x for x in tr if x != drop]
    reach, stack = {c.top}, [c.top]
    while stack:
        n = stack.pop()
        for s, r, t in rest:
            if s == n and r != ":instance" and t in c.inst and t not in reach:
                reach.add(t)
                stack.append(t)
    return [x for x in rest if x[0] in reach]


def coref_break(tr, c, rng):
    """A node that two relations share is split in two: the second relation points to a new copy of the concept."""
    inc = {}
    for s, r, t in tr:
        if r != ":instance" and t in c.inst:
            inc.setdefault(t, []).append((s, r, t))
    cand = [e for t, es in inc.items() if len(es) >= 2 and c.inst[t] != "name" for e in es[1:] if e[1] != ":name"]
    if not cand:
        return None
    s, r, t = _pick(rng, cand)
    (z,) = _fresh(tr)
    out = [(s, r, z) if x == (s, r, t) else x for x in tr]
    return out + [(z, ":instance", c.inst[t])]


def arg_chg(tr, c, rng):
    """One argument label changes (:ARG1 -> :ARG2); not a swap."""
    cand = [x for x in tr if ARGROLE.match(x[1]) and x[2] in c.inst]
    if not cand:
        return None
    s, r, t = _pick(rng, cand)
    used = {x[1] for x in tr if x[0] == s}
    options = [f":ARG{i}" for i in range(5) if f":ARG{i}" != r and f":ARG{i}" not in used]
    if not options:
        return None
    new = _pick(rng, options)
    return [(a, new if (a, b, d) == (s, r, t) else b, d) for a, b, d in tr]


def ins_concept(tr, c, rng):
    """A spurious common-noun concept (no sense number, so not an event) hangs from the top node."""
    (z,) = _fresh(tr)
    return tr + [(z, ":instance", "zorble"), (c.top, ":mod", z)]


def ins_edge(tr, c, rng):
    """A spurious relation between two nodes that are not yet linked."""
    nodes = [v for v in c.inst if c.inst[v] != "name"]
    linked = {(s, t) for s, r, t in tr if t in c.inst} | {(t, s) for s, r, t in tr if t in c.inst}
    pairs = [(a, b) for a in nodes for b in nodes if a != b and (a, b) not in linked]
    if not pairs:
        return None
    a, b = _pick(rng, pairs)
    return tr + [(a, ":mod", b)]


EXTRA_OPERATORS = {"SENSE-chg": sense_chg, "NAME-swap": name_swap, "NEG-move": neg_move, "ARG-del": arg_del,
                   "COREF-break": coref_break, "ARG-chg": arg_chg, "INS-CONCEPT": ins_concept, "INS-EDGE": ins_edge}


def apply(graph, name, rng, event_pool):
    """The perturbed graph string, or None if the sentence is not eligible (or the result does not encode)."""
    try:
        g = penman.decode(graph, model=NOOP)
    except Exception:
        return None
    ctx = Ctx(list(g.triples), g.top, event_pool)
    new = {**OPERATORS, **EXTRA_OPERATORS}[name](list(g.triples), ctx, rng)
    if new is None:
        return None
    try:
        out = penman.encode(penman.Graph(new, top=getattr(ctx, "new_top", g.top)), model=NOOP)
        penman.decode(out, model=NOOP)
    except Exception:
        return None
    return out
