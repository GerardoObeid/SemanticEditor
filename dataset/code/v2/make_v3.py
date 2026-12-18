"""Build dataset/data/v3/reviewed = v2 + the mechanical fixes found by the evaluation session.

    venv/bin/python dataset/code/v2/make_v3.py

Source of the fixes: comparison/results/2026-12-10/03_validator/findings_v2.json (official UFAL
validator over the 4,362 v2 sentences), the findings marked "confident (mechanical...)", plus one
clear error read by hand (d0053-s032: "8:40 p.m." written :time "08:40", should be "20:40").

  unknown-node-id   N1/N2: a variable used as a bare reference before the subtree that defines it.
                    The defining subtree is moved to the first use and a bare reference left in its
                    place. The triples (the meaning) are unchanged; checked for every sentence.
  timezone/weekday  C27: a bare string or atom becomes a concept node, as elsewhere in the data
                    (`:timezone (s11e2 / est)`, `:weekday (s1s / sunday)`); aligned to its word.
  skipped-op        C31: :op2.. without :op1 are renumbered from :op1, order kept.

v2 is not touched. Every changed sentence gets `v3_changes` (list of {fix, detail}).
"""

import json
import re
import shutil
import sys
from pathlib import Path

import penman
from penman.models.noop import model as NOOP
import logging

logging.disable(logging.CRITICAL)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402

V2, V3 = ROOT / "dataset/data/v2", ROOT / "dataset/data/v3/reviewed"
FIND = ROOT / "comparison/results/2026-12-10/03_validator/findings_v2.json"
TIME_FIX = {"d0053-s032": ('"08:40"', '"20:40"')}


def walk(node, parent=None, idx=None):
    """Preorder over tree positions: yields (container_branches, index, target)."""
    var, br = node
    for i, (r, t) in enumerate(br):
        if r == "/":
            continue
        yield br, i, t
        if isinstance(t, tuple):
            yield from walk(t)


def defined_vars(node):
    out = {node[0]}
    for _, t in node[1]:
        if isinstance(t, tuple):
            out |= defined_vars(t)
    return out


def fix_order(tree):
    """Move each definition to its variable's first (preorder) use. Returns moved variables."""
    moved = []
    for _ in range(50):
        seen, done = {tree.node[0]}, True
        allvars = defined_vars(tree.node)
        for br, i, t in walk(tree.node):
            r = br[i][0]
            if isinstance(t, tuple):
                seen.add(t[0])
                continue
            if isinstance(t, str) and t in allvars and t not in seen and r != "/":
                # find the defining subtree and swap it with this bare use
                for br2, j, t2 in walk(tree.node):
                    if isinstance(t2, tuple) and t2[0] == t:
                        br[i] = (r, t2)
                        br2[j] = (br2[j][0], t)
                        break
                moved.append(t)
                done = False
                break
        if done:
            return moved
    raise RuntimeError("could not order variables")


def new_var(graph, sent_no, concept):
    used = set(re.findall(r"\((\S+) /", graph))
    base = f"s{sent_no}{concept[0]}"
    if base not in used:
        return base
    k = 2
    while f"{base}{k}" in used:
        k += 1
    return f"{base}{k}"


def align_word(s, var, word):
    toks = [t.lower() for t in s["tokens"]]
    if word.lower() in toks and var not in s["alignment"]:
        i = toks.index(word.lower()) + 1
        s["alignment"][var] = [i, i]


def main():
    find = [f for f in json.load(open(FIND)) if f["confidence"].startswith("confident (")]
    todo = {}
    for f in find:
        todo.setdefault(f["sent_id"], []).append(f)
    sents = [json.loads(line) for line in open(V2 / "sentences.jsonl")]
    changed = 0
    for s in sents:
        sid = s["sent_id"]
        if sid not in todo and sid not in TIME_FIX:
            continue
        g0 = s["graph"]
        tri0 = set(penman.decode(g0).triples)  # default model: X-of == inverse of X
        log = []
        n = int(re.search(r"-s(\d+)$", sid).group(1))
        tree = penman.parse(g0)
        types = {f["type"] for f in todo.get(sid, [])}
        if "unknown-node-id" in types:
            mv = fix_order(tree)
            log.append({"fix": "definition_at_first_use", "detail": ", ".join(mv)})
        if "skipped-op" in types:
            for var, br in [(v, b) for v, b in _nodes(tree.node)]:
                ops = [i for i, (r, _) in enumerate(br) if re.fullmatch(r":op\d+", r)]
                nums = [int(br[i][0][3:]) for i in ops]
                if nums and nums != list(range(1, len(nums) + 1)) and min(nums) > 1:
                    for k, i in enumerate(sorted(ops, key=lambda i: int(br[i][0][3:])), 1):
                        br[i] = (f":op{k}", br[i][1])
                    log.append({"fix": "ops_from_op1", "detail": var})
        g = penman.format(tree, indent=4)
        if "unknown-node-id" in types or "skipped-op" in types:
            tri1 = set(penman.decode(g).triples)
            if "skipped-op" not in types:
                assert tri0 == tri1, sid  # pure re-ordering: same meaning
        for f in todo.get(sid, []):
            if f["type"].startswith("unexpected-value:"):
                rel, val = f["relation"], f["value"]
                concept = val.strip('"').lower()
                v = new_var(g, n, concept)
                pat = re.compile(re.escape(rel) + r" " + re.escape(val if val.startswith('"') else val) + r"(?=[\s)])")
                if not pat.search(g):
                    pat = re.compile(re.escape(rel) + r' "?' + re.escape(val.strip('"')) + r'"?(?=[\s)])')
                assert pat.search(g), (sid, rel, val)
                g = pat.sub(f"{rel} ({v} / {concept})", g, count=1)
                align_word(s, v, val.strip('"'))
                log.append({"fix": f"{rel[1:]}_as_concept", "detail": f"{val} -> ({v} / {concept})"})
        if sid in TIME_FIX:
            a, b = TIME_FIX[sid]
            assert f":time {a}" in g
            g = g.replace(f":time {a}", f":time {b}")
            log.append({"fix": "time_24h", "detail": f"{a} -> {b} (text: 8:40 p.m.)"})
        assert not G.check(g), (sid, G.check(g))
        s["graph"] = g
        s["v3_changes"] = log
        changed += 1
    V3.mkdir(exist_ok=True)
    with open(V3 / "sentences.jsonl", "w") as f:
        for s in sents:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    for name in ("documents.jsonl", "splits.json"):
        shutil.copy2(V2 / name, V3 / name)
    print(f"v3: {len(sents)} sentences, {changed} changed")


def _nodes(node):
    yield node[0], node[1]
    for _, t in node[1]:
        if isinstance(t, tuple):
            yield from _nodes(t)


if __name__ == "__main__":
    main()
