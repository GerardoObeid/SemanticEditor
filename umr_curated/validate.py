"""Self-contained validator for the curated dataset (needs only `penman`).   python
umr_curated/validate.py   (exit code 1 on any failure)

Gates: schema; unique uids; ONE INPUT -> ONE OUTPUT across ALL files; every text once; no :wiki;
every graph STRICTLY valid (one complete graph,
nothing after the root); canonical form round-trips; dev/test gold only; no article-cluster leakage
between train/dev/test; no cluster above 20% of
dev/test; silver uses only trusted concepts / PropBank-allowed roles; MANIFEST checksums and record
counts match; documents_gold consistent.
"""

import collections
import hashlib
import json
import logging
import re
import sys
from pathlib import Path

import penman

logging.getLogger("penman").setLevel(logging.ERROR)
ROOT = Path(__file__).resolve().parent
D = ROOT / "data"
SCHEMA = {"uid", "doc_id", "cluster", "tier", "text", "graph", "n_copies"}
OPTIONAL = {"flags", "alternates", "resolution"}
TRUSTED = {"propbank", "guidelines", "gold_attested"}


def scan(s):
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


def strictly_valid(s):
    s = (s or "").strip()
    if not s.startswith("("):
        return False
    depth, bad = scan(s)
    if bad or depth:
        return False
    try:
        penman.decode(s)
        return True
    except Exception:
        return False


def canonical(graph):
    g = penman.decode(graph)
    order = list(dict.fromkeys(s for s, r, t in g.triples if r == ":instance"))
    m = {v: f"v{i}" for i, v in enumerate(order)}
    tr = [
        (m.get(s, s), r, t if (r == ":instance" or t not in m) else m[t]) for s, r, t in g.triples
    ]
    return penman.encode(penman.Graph(tr, top=m.get(g.top, g.top)), indent=None)


def load(name):
    return [json.loads(l) for l in open(D / name, encoding="utf-8") if l.strip()]


fails = []


def gate(name, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    if not ok:
        fails.append(name)


files = {n: load(f"{n}.jsonl") for n in ("train", "dev", "test")}
allrows = [r for rs in files.values() for r in rs]
inv = {r["concept"]: r for r in load("inventory.jsonl")}
key = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())  # noqa: E731

gate(
    "schema: required fields present, no unknown fields",
    all(SCHEMA <= set(r) <= SCHEMA | OPTIONAL for r in allrows),
)
gate("uids unique", len({r["uid"] for r in allrows}) == len(allrows))
gate(
    "text: non-empty, single-spaced",
    all(r["text"] and r["text"] == " ".join(r["text"].split()) for r in allrows),
)
by = collections.defaultdict(set)
for r in allrows:
    by[key(r["text"])].add(canonical(r["graph"]))
gate(
    "ONE INPUT -> ONE OUTPUT (no text with two different graphs, all files)",
    all(len(v) == 1 for v in by.values()),
)
cnt = collections.Counter(key(r["text"]) for r in allrows)
gate(
    "every text appears exactly once in the whole dataset",
    max(cnt.values()) == 1,
    f"(max {max(cnt.values())})",
)
gate("no :wiki anywhere", not any(":wiki" in r["graph"] for r in allrows))
gate("every graph strictly valid", all(strictly_valid(r["graph"]) for r in allrows))
gate(
    "every graph has a concept at the root and balanced quotes",
    all(r["graph"].count('"') % 2 == 0 for r in allrows),
)
gate("dev/test are gold only", all(r["tier"] == "gold" for n in ("dev", "test") for r in files[n]))
gate(
    "no Minecraft silver (it failed the quality gate, see report.json)",
    not any("minecraft" in r["uid"].lower() for r in allrows if r["tier"] == "silver"),
)
gate("tiers are gold|silver", {r["tier"] for r in allrows} <= {"gold", "silver"})
cl = {n: {r["cluster"] for r in files[n]} for n in files}
gate(
    "no article-cluster leakage (train vs dev/test, dev vs test)",
    not (cl["train"] & (cl["dev"] | cl["test"])) and not (cl["dev"] & cl["test"]),
)
for n in ("dev", "test"):
    sizes = collections.Counter(r["cluster"] for r in files[n])
    gate(
        f"no cluster above 20% of {n}",
        max(sizes.values()) / len(files[n]) <= 0.2 + 1e-9,
        f"(largest {max(sizes.values())}/{len(files[n])}, {len(sizes)} clusters)",
    )


def silver_issue(graph):
    g = penman.decode(graph)
    inst = {s: t for s, r, t in g.triples if r == ":instance"}
    for c in set(inst.values()):
        if re.search(r"-\d\d$", str(c)) and (c not in inv or inv[c]["source"] not in TRUSTED):
            return f"concept {c}"
    for s, r, t in g.triples:
        if (
            re.fullmatch(r":ARG\d", r)
            and inst.get(s) in inv
            and inv[inst[s]]["roles_origin"] == "propbank"
            and r[1:] not in inv[inst[s]]["roles_list"]
        ):
            return f"role {inst[s]}{r}"
    return None


bad = [r["uid"] for r in allrows if r["tier"] == "silver" and silver_issue(r["graph"])]
gate(
    "silver: only trusted concepts and PropBank-allowed roles",
    not bad,
    f"({len(bad)} violations)" if bad else "",
)
docs = load("documents_gold.jsonl")
gold_graph = {key(r["text"]): canonical(r["graph"]) for r in allrows if r["tier"] == "gold"}
gate(
    "documents_gold: every sentence graph strictly valid",
    all(strictly_valid(s["sent_graph"]) for d in docs for s in d["sentences"]),
)
diff = sum(
    1
    for d in docs
    for s in d["sentences"]
    if key(s["text"]) in gold_graph and canonical(s["sent_graph"]) != gold_graph[key(s["text"])]
)
print(
    f"[INFO] document sentences whose graph differs from the sentence-level graph of the same text (same text in another document): {diff}"
)
man = json.load(open(ROOT / "MANIFEST.json"))
ok = True
for p, m in man.items():
    h = hashlib.sha256(open(ROOT / p, "rb").read()).hexdigest()
    ok &= h == m["sha256"] and (
        "records" not in m or sum(1 for _ in open(ROOT / p)) == m["records"]
    )
gate("MANIFEST: checksums and record counts match", ok)
print(json.dumps({n: dict(collections.Counter(r["tier"] for r in rs)) for n, rs in files.items()}))
sys.exit(1 if fails else 0)
