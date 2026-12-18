"""Break the loops in meaning direction of v3 by guideline N1a (v1.3). Writes proposals, not v3.

    venv/bin/python dataset/code/v2/fix_loops.py OUT.jsonl

Input: the `cycle-real` findings of comparison/results/2026-12-10/03_validator/findings_v2.json on
dataset/data/v3/reviewed/sentences.jsonl. For a two-link loop X :rel M, M :ARGn X:
  - rel in MEANING (purpose, condition, temporal, manner, cause, concession, source, place):
    drop M :ARGn X (understood);
  - rel in {topic, mod}: keep M :ARGn X as a relative clause (X :ARGn-of M) and drop X :rel M.
Loops through three or more nodes are written with "manual": true for a person (or an agent) to
decide. Every proposal is checked: the graph has no loop left, passes the v2 gate, and differs from
the old graph by exactly the dropped triple.
"""

import json
import logging
import re
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402

FIND = ROOT / "comparison/results/2026-12-10/03_validator/findings_v2.json"
V3 = ROOT / "dataset/data/v3/reviewed/sentences.jsonl"
MEANING = {":purpose", ":condition", ":temporal", ":manner", ":cause", ":concession", ":source", ":place"}
WEAK = {":topic", ":mod"}


def nodes(n):
    yield n
    for _, t in n[1]:
        if isinstance(t, tuple):
            yield from nodes(t)


def has_loop(graph):
    g = penman.decode(graph)
    vars_ = {v for v, _, _ in g.instances()}
    adj = {}
    for s, r, t in g.edges():
        if r in (":quote", ":modal-predicate"):
            continue
        adj.setdefault(s, set()).add(t)
    state = {}

    def dfs(v):
        state[v] = 1
        for w in adj.get(v, ()):
            if state.get(w) == 1 or (w not in state and dfs(w)):
                return True
        state[v] = 2
        return False

    return any(v not in state and dfs(v) for v in vars_)


def find_branch(tree, s, role, t):
    """Locate the branch that states triple (s, role, t), written either way. -> (branches, index, inverted)"""
    for n in nodes(tree.node):
        for i, (r, x) in enumerate(n[1]):
            tx = x[0] if isinstance(x, tuple) else x
            if n[0] == s and r == role and tx == t:
                return n[1], i, False
            if n[0] == t and r == role + "-of" and tx == s:
                return n[1], i, True
    return None


def drop_triple(tree, s, role, t):
    br, i, _ = find_branch(tree, s, role, t)
    _, x = br.pop(i)
    if isinstance(x, tuple):  # the dropped branch defined a subtree: move it to its first bare use
        var = x[0]
        for n in nodes(tree.node):
            for j, (r, y) in enumerate(n[1]):
                if y == var:
                    n[1][j] = (r, x)
                    return
        raise ValueError(f"{var} would be left unattached")


def parse_path(what):
    steps = re.findall(r"(\S+)\((\w+)\) (:[\w-]+)", what.split(": ", 1)[1])
    return [(v, r) for _, v, r in steps]


def propose(graph, what):
    path = parse_path(what)
    if len(path) != 2:
        return None, "loop through three or more nodes"
    (x, rel), (m, arg) = path
    tree = penman.parse(graph)
    if rel in MEANING:
        drop_triple(tree, m, arg, x)
        dropped = (m, arg, x)
    elif rel in WEAK:
        br, i, inv = find_branch(tree, x, rel, m)
        if inv or not isinstance(br[i][1], tuple):
            # simple case only: X :rel (M ...) with a bare X inside M
            return None, "layout not the simple one"
        drop_triple(tree, m, arg, x)  # removes the bare x inside M
        br, i, _ = find_branch(tree, x, rel, m)
        br[i] = (arg + "-of", br[i][1])  # X :ARGn-of (M ...) = M :ARGn X
        dropped = (x, rel, m)
    else:
        return None, f"relation {rel} not covered by N1a"
    new = penman.format(tree, indent=4)
    return (new, dropped), None


def main(out):
    sents = {json.loads(line)["sent_id"]: json.loads(line) for line in open(V3)}
    finds = [f for f in json.load(open(FIND)) if f["type"] == "cycle-real"]
    by = {}
    for f in finds:
        by.setdefault(f["sent_id"], []).append(f)
    n_ok = n_manual = 0
    with open(out, "w") as fo:
        for sid, fs in sorted(by.items()):
            g0 = sents[sid]["graph"]
            g, drops, why = g0, [], None
            for f in fs:
                res, why = propose(g, f["what"])
                if not res:
                    break
                g, d = res
                drops.append(d)
            row = {"sent_id": sid, "text": sents[sid]["text"], "loops": [f["what"] for f in fs]}
            if why is None:
                t0 = set(penman.decode(g0).triples)
                t1 = set(penman.decode(g).triples)
                expected = t0 - {d for d in drops}
                problems = []
                if has_loop(g):
                    problems.append("loop left")
                if G.check(g):
                    problems.append(f"gate: {G.check(g)}")
                if t1 != expected:
                    problems.append(f"diff: removed {sorted(t0 - t1)} added {sorted(t1 - t0)}")
                if problems:
                    why = "; ".join(problems)
            if why:
                row.update({"manual": True, "why": why})
                n_manual += 1
            else:
                row.update({"manual": False, "graph": g, "dropped": [" ".join(d) for d in drops]})
                n_ok += 1
            fo.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"{n_ok} proposals, {n_manual} for a person")


if __name__ == "__main__":
    main(sys.argv[1])
