"""Reference-free named-entity coverage of sentence graphs (pilot).
For every sentence: GLiNER finds named entities in the TEXT; the metric asks whether the GRAPH has a
`name` node for each one (recall),
and whether every name written in the graph really occurs in the text (support). No gold graph is
used.
usage (from the project root):
    venv/bin/python -m evaluation.tgf.names TEXTS.umr LABEL=FILE.umr [LABEL=FILE.umr ...] [--out results.json]
TEXTS.umr gives the sentence texts (the gold file); every FILE is scored against those texts,
matched by sentence position.
"""

import json
import re
import sys
from collections import defaultdict

import penman

LABELS = [
    "person",
    "organization",
    "location",
    "country",
    "city",
    # v1: proper names only (v0 also asked for product, group, event: 40% of its gold misses were common
    # nouns)
]
THRESH = 0.7
PRON = {
    "i",
    "he",
    "she",
    "it",
    "we",
    "they",
    "you",
    "him",
    "her",
    "them",
    "us",
    "me",
    "who",
    "this",
    "that",
    "these",
    "those",
    "his",
    "its",
    "their",
    "our",
    "my",
    "your",
    "her",
}


def proper(e):
    """keep a GLiNER span only if it looks like a proper name: not a pronoun and at least one
    capitalised word that is not the first word of the sentence"""
    w = e.split()
    return bool(w) and e.lower() not in PRON and any(x[:1].isupper() for x in w)


def norm(s):
    return re.sub(r"[^\w ]+", "", s.lower()).split()


def read(path):
    out = []
    with open(path) as f:
        txt = f.read()
    if not txt.startswith("#" * 80):
        txt = "#" * 80 + "\n" + txt  # a few release files omit the first separator line
    for blk in re.split(r"(?m)^#{80}\n", txt)[1:]:
        w = re.search(r"(?m)^Words:\s*(.*)$", blk)
        g = re.search(r"# sentence level graph:\n(.*?)(?:\n\s*\n|\Z)", blk, re.S)
        out.append((w.group(1).strip() if w else "", g.group(1) if g else ""))
    return out


def names(graph):
    """list of name strings (op values joined) of the `name` nodes of one PENMAN graph; [] if the
    graph does not parse"""
    try:
        g = penman.decode(graph)
    except Exception:
        return None
    ops = defaultdict(list)
    for s, r, t in g.triples:
        if r.startswith(":op") and r[3:].isdigit():
            if t is not None:   # a role written without a value (":polite" alone) has no target
                ops[s].append((int(r[3:]), t.strip('"')))
    isname = {s for s, r, t in g.triples if r == ":instance" and t == "name"}
    return [" ".join(v for _, v in sorted(ops[n])) for n in isname if ops[n]]


def matches(entity, graph_names):
    """True if the tokenised entity equals a graph name or shares at least half of its tokens"""
    return any(
        entity == n or (set(entity) & set(n) and len(set(entity) & set(n)) / len(set(entity) | set(n)) >= 0.5)
        for n in graph_names
    )


def score(texts, graphs, ents):
    tp = fn = sup = tot = unparsed = 0
    for text, graph, es in zip(texts, graphs, ents):
        ns = names(graph)
        if ns is None:
            unparsed += 1
            ns = []
        gn = [norm(n) for n in ns]
        tt = norm(text)
        joined = " ".join(tt)
        for e in es:
            if matches(norm(e), gn):
                tp += 1
            else:
                fn += 1
        for n in gn:
            tot += 1
            if " ".join(n) in joined:
                sup += 1
    return {
        "entities": tp + fn,
        "recall": tp / max(tp + fn, 1),
        "graph_names": tot,
        "support": sup / max(tot, 1),
        "unparsed_graphs": unparsed,
    }


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    if out:
        args.remove(out)
    from gliner import GLiNER

    m = GLiNER.from_pretrained("urchade/gliner_medium-v2.1")
    base = read(args[0])
    texts = [t for t, _ in base]
    ents = [
        [e["text"] for e in m.predict_entities(t, LABELS, threshold=THRESH) if proper(e["text"])]
        for t in texts
    ]
    res = {"_gliner_entities": sum(len(e) for e in ents), "_sentences": len(texts)}
    for spec in args[1:]:
        lab, path = spec.split("=", 1)
        rows = read(path)
        res[lab] = score(texts, [g for _, g in rows] + [""] * (len(texts) - len(rows)), ents) | {
            "sentences_in_file": len(rows)
        }
    print(json.dumps(res, indent=1))
    if out:
        with open(out, "w") as f:
            json.dump(res, f, indent=1)
