"""PENMAN graph helpers shared by the trainers, the evaluation and the pipeline: canonical variables,
alignment text, strict validity and repair of generated graphs, the PropBank concept inventory."""

import collections
import json
import re

import penman

_LETTERS = "abcdefghijklmnopqrstuvwxyz"


PREDICATE_RE = re.compile(r".+-\d\d$")


def _var(i):
    return _LETTERS[i % 26] + (str(i // 26) if i >= 26 else "")


def parse_align_text(text):
    """'s1p: 0-0\ns1l: 9-9' -> {var: (start, end)}; (0, 0) = not aligned (1-indexed word spans over
    text.split())."""
    out = {}
    for line in (text or "").splitlines():
        m = re.match(r"^(\S+):\s*(-?\d+)-(-?\d+)", line)
        if m:
            a, b = int(m.group(2)), int(m.group(3))
            out[m.group(1)] = (a, b) if a > 0 else (0, 0)
    return out


def canonicalize(graph, alignments=None):
    """Single-line PENMAN with variables renamed a, b, c, ... in order of first appearance (Smatch
    ignores variable names,
    so the model never has to memorise annotator variables such as s14c2). With `alignments`
    ({original var: (start, end)}) every node
    gets `:align start-end` right after its concept (0-0 when the node has no alignment)."""
    g = penman.decode(graph)
    order = list(dict.fromkeys(s for s, r, t in g.triples if r == ":instance"))
    m = {v: _var(i) for i, v in enumerate(order)}
    triples = []
    for s, r, t in g.triples:
        triples.append((m.get(s, s), r, t if (r == ":instance" or t not in m) else m[t]))
        if alignments is not None and r == ":instance":
            a, b = alignments.get(s, (0, 0))
            triples.append((m[s], ":align", f"{a}-{b}"))
    return penman.encode(penman.Graph(triples, top=m.get(g.top, g.top)), indent=None)


def strip_align(graph):
    """The same graph without the `:align` attributes (what Smatch and the PropBank checks see)."""
    if graph is None or ":align" not in graph:
        return graph
    g = penman.decode(graph)
    return penman.encode(
        penman.Graph([t for t in g.triples if t[1] != ":align"], top=g.top), indent=None
    )


def align_pairs(graph):
    """Counter of (concept, 'start-end') for every node that has a real alignment."""
    g = penman.decode(graph)
    inst = {s: t for s, r, t in g.triples if r == ":instance"}
    return collections.Counter(
        (inst[s], str(t))
        for s, r, t in g.triples
        if r == ":align" and s in inst and str(t) != "0-0"
    )


def _scan(s):
    """(final_depth, bad): bad = a ')' with nothing open, or text after the root node closed. Quoted
    strings are skipped."""
    depth, instr, esc = 0, False, False
    for i, ch in enumerate(s):
        if instr:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                instr = False
            continue
        if ch == '"':
            instr = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0 or (depth == 0 and s[i + 1 :].strip()):
                return depth, True
    return depth, False


def try_parse(s):
    """Strictly valid: ONE complete graph that consumes the whole string (penman.decode alone
    silently ignores trailing text)."""
    s = (s or "").strip()
    if not s.startswith("("):
        return False
    depth, bad = _scan(s)
    if bad or depth != 0:
        return False
    try:
        penman.decode(s)
        return True
    except Exception:
        return False


def repair(s, max_missing=12):
    """A strictly valid version of s (adds up to `max_missing` closing parentheses at the end) or
    None."""
    s = (s or "").strip()
    if not s:
        return None
    if try_parse(s):
        return s
    depth, bad = _scan(s)
    if not bad and 0 < depth <= max_missing and try_parse(s + ")" * depth):
        return s + ")" * depth
    return None


def instances(graph):
    g = penman.decode(graph)
    return [(s, t) for s, r, t in g.triples if r == ":instance" and isinstance(t, str)]


def predicate_roles(graph):
    """[(concept, 'ARGn')] for every numbered argument edge (inverse roles normalised by penman)."""
    g = penman.decode(graph)
    inst = {s: t for s, r, t in g.triples if r == ":instance" and isinstance(t, str)}
    return [(inst[s], r[1:]) for s, r, t in g.triples if re.fullmatch(r":ARG\d", r) and s in inst]


class Inventory:
    """Concept inventory: which concepts are PropBank frames and which numbered roles they allow."""

    def __init__(self, path):
        rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
        self.source_of = {r["concept"]: r["source"] for r in rows}
        self.roles_of = {r["concept"]: set(r["roles_list"]) for r in rows}


def read_jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def pretty(graph):
    """one-line graph -> the usual indented PENMAN (falls back to the raw string when it does not
    parse)."""
    try:
        return penman.encode(penman.decode(graph), indent=4)
    except Exception:
        return graph or "(no valid graph)"
