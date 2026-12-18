"""Mechanical fixes of the expansion's model output (no model): the same fixes v3 got.

    venv/bin/python dataset/code/v2/expansion_mechanical.py [--dry-run]

  order    a variable used as a bare reference before the subtree that defines it: the definition
           moves to the first use (N1/N2); the triples are unchanged (checked).
  ops      :op2.. without :op1 renumbered from :op1, order kept (C31).
  loops    a loop through two nodes X :rel M, M :ARGn X is broken by rule N1a (v1.3): with a meaning
           relation the argument pointing back is dropped; with :topic/:mod the relative clause is
           kept. Longer loops are left for review.
Every change goes into `rule_fixes`; `umr_txt` of the document gets the new graph text. Backups
*.before_mechanical.jsonl. Graphs keep the model output's layout (penman's default indentation).
"""

import json
import logging
import re
import shutil
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import fix_loops as L  # noqa: E402
import make_v3 as M  # noqa: E402

MO = ROOT / "dataset/data/v3/expansion/model_output"


def cycle_edges(graph):
    """One loop in meaning direction as a list of (source, role, target), or None."""
    g = penman.decode(graph)
    adj = {}
    for s, r, t in g.edges():
        if r in (":quote", ":modal-predicate"):
            continue
        adj.setdefault(s, []).append((r, t))
    color, stack = {}, []

    def dfs(v):
        color[v] = 1
        for r, w in adj.get(v, ()):
            stack.append((v, r, w))
            if color.get(w) == 1:
                i = next(k for k, e in enumerate(stack) if e[0] == w)
                return stack[i:]
            if w not in color:
                found = dfs(w)
                if found:
                    return found
            stack.pop()
        color[v] = 2
        return None

    for v in [v for v, _, _ in g.instances()]:
        if v not in color:
            found = dfs(v)
            if found:
                return found
    return None


def fix(graph):
    log = []
    tree = penman.parse(graph)
    tri0 = set(penman.decode(graph).triples)
    moved = M.fix_order(tree)
    if moved:
        log.append({"rule": "definition_at_first_use", "var": ",".join(moved), "before": "", "after": ""})
    for v, br in M._nodes(tree.node):
        ops = [i for i, (r, _) in enumerate(br) if re.fullmatch(r":op\d+", r)]
        nums = sorted(int(br[i][0][3:]) for i in ops)
        if nums and nums != list(range(1, len(nums) + 1)):
            for k, i in enumerate(sorted(ops, key=lambda i: int(br[i][0][3:])), 1):
                br[i] = (f":op{k}", br[i][1])
            log.append({"rule": "ops_from_op1", "var": v, "before": str(nums), "after": f"1..{len(nums)}"})
    g = penman.format(tree)
    if not any(x["rule"] == "ops_from_op1" for x in log):
        assert set(penman.decode(g).triples) == tri0
    for _ in range(4):
        cyc = cycle_edges(g)
        if not cyc or len(cyc) != 2:
            break
        (x, rel, m), (m2, arg, x2) = cyc
        if not (re.fullmatch(r":ARG\d", arg) and (rel in L.MEANING or rel in L.WEAK)):
            (m2, arg, x2), (x, rel, m) = cyc
            if not (re.fullmatch(r":ARG\d", arg) and (rel in L.MEANING or rel in L.WEAK)):
                break
        inst = {v: c for v, _, c in penman.decode(g).instances()}
        what = f"loop: {inst[x]}({x}) {rel} {inst[m]}({m}) {arg} -> {inst[x]}"
        res, why = L.propose(g, what)
        if not res:
            break
        new4, dropped = res
        g = penman.format(penman.parse(new4))  # back to the model output's layout
        log.append({"rule": "loop_N1a", "var": x, "before": " ".join(dropped), "after": ""})
    return g, log


def main(dry):
    S = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    D = [json.loads(line) for line in open(MO / "documents.jsonl")]
    by = {d["doc_id"]: d for d in D}
    count, loops_left = {}, 0
    for s in S:
        if not s["graph"] or not s["valid"]:
            continue
        try:
            g, log = fix(s["graph"])
        except Exception as e:  # leave the sentence for review
            print(s["uid"], "skipped:", str(e)[:80])
            continue
        loops_left += L.has_loop(g)
        if not log or g == s["graph"]:
            continue
        if any(i not in G.check(s["graph"]) for i in G.check(g)):  # never add a gate issue
            print(s["uid"], "new gate issue, skipped:", set(G.check(g)) - set(G.check(s["graph"])))
            continue
        for x in log:
            count[x["rule"]] = count.get(x["rule"], 0) + 1
        d = by[s["doc_id"]]
        assert s["graph"] in d["umr_txt"]
        d["umr_txt"] = d["umr_txt"].replace(s["graph"], g)
        s["graph"] = g
        s.setdefault("rule_fixes", []).extend(log)
        s["graph_source"] = "model + rule fixes (not reviewed)"
    print("changes:", count, "| loops left:", loops_left)
    if dry:
        return
    for name in ("sentences", "documents"):
        Path(MO / "history" / f"{name}.before_mechanical.jsonl").parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MO / f"{name}.jsonl", MO / "history" / f"{name}.before_mechanical.jsonl")
    for name, rows in (("sentences", S), ("documents", D)):
        with open(MO / f"{name}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
