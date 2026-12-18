"""Experiment 03c: per-sentence list of technical findings in the v2 documents, for the dataset/schema sessions (v3 planning).
Read-only on dataset/data/v2. Sources: the official validator messages of experiment 03 (381 sentence-level messages), a directed-cycle
analysis of the graphs, and the number/date candidates of 02_tgf_on_data. Every finding: sent_id, node, what, rule, fix, confidence.

    venv/bin/python comparison/03_validator/findings.py
Output: results/<date>/03_validator/findings_v2.json and FINDINGS_v2.md
"""
import collections
import json
import re
import sys
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
import config  # noqa: E402

OUT = config.results_dir("03_validator")
EXEMPT = {":quote", ":modal-predicate"}   # the validator does not follow these in its cycle check


def load():
    by_doc = collections.defaultdict(list)
    for line in open(ROOT / "dataset/data/v2/sentences.jsonl"):
        r = json.loads(line)
        by_doc[r["doc_id"]].append(r)
    for d in by_doc:
        by_doc[d].sort(key=lambda r: r["sent_id"])
    return by_doc


def edges_of(g):
    return [(s, r, t) for s, r, t in g.edges() if r not in EXEMPT]


def find_cycle(edges):
    adj = collections.defaultdict(list)
    for s, r, t in edges:
        adj[s].append((r, t))
    state, stack, found = {}, [], []

    def dfs(v):
        state[v] = 1
        for r, t in adj.get(v, []):
            stack.append((v, r, t))
            if state.get(t) == 1:
                i = next(k for k, e in enumerate(stack) if e[0] == t)
                found.append(list(stack[i:]))
                return True
            if t not in state and dfs(t):
                return True
            stack.pop()
        state[v] = 2
        return False
    for v in list(adj):
        if v not in state and dfs(v):
            return found[0]
    return None


def meaning_edges(edges):
    return [(t, r[:-3], s) if r.endswith("-of") else (s, r, t) for s, r, t in edges]


def pattern(cyc, inst):
    rels = sorted({r for _, r, _ in cyc})
    return " + ".join(rels)


def main():
    by_doc = load()
    findings = []
    sid_of = {}
    for d, rows in by_doc.items():
        for n, r in enumerate(rows, 1):
            sid_of[(d, f"snt{n}")] = r
    seen_cycle = set()
    for line in open(OUT / "ours_sentence_level_messages.txt"):
        doc, msg = line.rstrip("\n").split("\t", 1)
        m = re.search(r"Sent (snt\d+)\]: \[L\d (\w+) ([\w-]+)\] (.*)", msg)
        if not m:
            continue
        snt, _, kind, text = m.groups()
        row = sid_of[(doc, snt)]
        g = penman.decode(row["graph"], model=NOOP)
        inst = {v: c for v, _, c in g.instances()}
        base = {"doc_id": doc, "sent_id": row["sent_id"], "text": row["text"][:160]}
        if kind == "cycle":
            if row["sent_id"] in seen_cycle:
                continue
            seen_cycle.add(row["sent_id"])
            written = find_cycle(edges_of(g))
            real = find_cycle(meaning_edges(edges_of(g)))
            if real:
                path = " ".join(f"{inst.get(s, s)}({s}) {r}" for s, r, t in real) + f" -> {inst.get(real[0][0], '')}"
                findings.append({**base, "type": "cycle-real", "node": real[0][0], "concept": inst.get(real[0][0]), "pattern": pattern(real, inst),
                                 "what": "the graph loops in its meaning direction: " + path, "rule": "N1 (one rooted tree) and the validator's cycle check; the guidelines have no explicit rule for a clause that modifies a coordination and also takes it as an argument",
                                 "fix": "needs a human: break the loop by removing the second attachment, or attach the modifier to the coordination once (NEEDS a guideline rule first)", "confidence": "needs human decision"})
            else:
                findings.append({**base, "type": "cycle-validator-artefact", "node": written[0][0] if written else None,
                                 "what": "flagged only because the validator follows an inverted -of relation (relative clause) as an arrow; in meaning direction there is no loop",
                                 "rule": "none broken (R4 prescribes the inverse role)", "fix": "none for the meaning; leave as is (the release gold has the same artefact in 25 sentences)", "confidence": "confident it is not an error"})
        elif kind == "unknown-node-id":
            var = re.search(r"'(\w+)'", text).group(1)
            defined = var in inst
            findings.append({**base, "type": "unknown-node-id", "node": var, "concept": inst.get(var),
                             "what": f"variable {var} is used before its definition" + (" (it is defined later in the graph)" if defined else " and is never defined in this graph"),
                             "rule": "N1 / N2 (every variable declared exactly once, reachable from the root)",
                             "fix": "move the definition to the first use and write a bare reference later" if defined else "needs a human: restore the node or remove the reference",
                             "confidence": "confident (mechanical re-ordering)" if defined else "needs human decision"})
        elif kind == "missing-attribute":
            var = re.search(r"Node (\w+) is an event", text).group(1)
            c = inst.get(var, "")
            abstract = bool(re.search(r"-9[12]$", c))
            findings.append({**base, "type": "missing-aspect", "node": var, "concept": c,
                             "what": f"event node {var} ({c}) has no :aspect (it has an incoming inverse role, so it is an event)",
                             "rule": "A3 (every event carries exactly one :aspect)",
                             "fix": "add :aspect state (abstract predicate, DEP-06)" if abstract else "add :aspect by the A5 procedure (an annotator picks the value)",
                             "confidence": "confident" if abstract else "needs human decision"})
        elif kind == "repeated-relation":
            var = re.search(r"Node '(\w+)'", text).group(1)
            rel = re.search(r"relation '(:[\w-]+)'", text).group(1)
            kids = [(r, t) for s, r, t in g.edges() if s == var and r == rel]
            findings.append({**base, "type": "repeated-relation", "node": var, "concept": inst.get(var), "relation": rel,
                             "what": f"node {var} ({inst.get(var)}) has {rel} twice, towards " + " and ".join(f"{t} ({inst.get(t, t)})" for _, t in kids),
                             "rule": "N3 covers only identical triples; the validator and UMR allow each role once per node",
                             "fix": "needs a human: usually the two children should be joined under a coordination (R9) or one is the wrong role", "confidence": "needs human decision"})
        elif kind == "skipped-op-relation":
            nodes = [v for v in inst if any(r == ":op2" for s, r, t in g.edges() if s == v) and not any(r == ":op1" for s, r, t in g.edges() if s == v)
                     or any(r == ":op2" and s == v for s, r, t in g.attributes()) and not any(r == ":op1" and s == v for s, r, t in g.attributes())]
            findings.append({**base, "type": "skipped-op", "node": nodes[0] if nodes else None, "concept": inst.get(nodes[0]) if nodes else None,
                             "what": "a node has :op2 but no :op1", "rule": "C31 (:op1..:opN in text order)",
                             "fix": "renumber the operands from :op1", "confidence": "confident (mechanical), check the operands' order"})
        elif kind == "unexpected-value":
            rel = re.search(r"because '(:[\w-]+)'", text).group(1)
            val = re.search(r"value '([^']*)'", text).group(1)
            if rel == ":timezone":
                fx, rule, conf = f"write the timezone as a concept: :timezone (x / {val.lower()})", "C27 (date relations; the validator requires a node child; the dataset already writes EST this way in other sentences)", "confident (mechanical)"
            elif rel == ":weekday":
                fx, rule, conf = f"write the weekday as a concept: :weekday (x / {val})", "C27 (a weekday is a concept)", "confident (mechanical)"
            elif rel == ":li":
                fx, rule, conf = f'quote the list marker: :li "{val}" (our guideline says a quoted string); the validator expects a node, so the guideline and the validator disagree', "N8 and table 4.2 (:li is a quoted string)", "needs human decision (guideline vs validator)"
            else:
                fx, rule, conf = "needs a human: a numbered role takes a node (e.g. a quantity), not a bare value", "R1 (participants of the roleset; a role filler is a node)", "needs human decision"
            findings.append({**base, "type": "unexpected-value:" + rel.lstrip(":") if rel in (":timezone", ":weekday", ":li") else "unexpected-value:ARGn-literal",
                             "node": None, "relation": rel, "value": val, "what": f"{rel} has the bare value {val!r}", "rule": rule, "fix": fx, "confidence": conf})
    # numbers and dates found by reading 62 candidate sentences (02_tgf_on_data/number_candidates_v2.json)
    reading = {
        "d0053-s032": ("date-time", "T:20:40", "the text says 8:40 p.m.; the graph writes :time \"08:40\"", "C27 (:time is a 24-hour value)", 'change :time "08:40" to :time "20:40"', "confident"),
        "d0455-s089": ("date-omitted", None, "the text starts with 'In 2007' and the graph has no date for it", "completeness (a stated year is annotated)", "add a :temporal date-entity :year 2007", "confident the year is missing; placement needs the annotator"),
        "d0036-s024": ("date-omitted", None, "the text names 2022 (the hearing) and the graph only has 2021", "completeness", "check and add :year 2022 if the sentence states it", "needs human decision"),
        "d0076-s010": ("date-omitted", None, "the text mentions 2015 and the graph only has 2014", "completeness", "check and add 2015", "needs human decision"),
        "d0082-s001": ("date-omitted", None, "the text gives a 2010 date that the graph lacks", "completeness", "check and add 2010", "needs human decision"),
        "d0247-s011": ("number-omitted", None, "'the two countries' has no quantity in the graph", "completeness (a stated number is annotated, C30)", "check: add :quant 2 on the entity or leave if the coordination carries it", "needs human decision (low confidence)"),
        "d0091-s026": ("number-omitted", None, "'two intersections' has no quantity in the graph", "completeness (C30)", "check: add :quant 2", "needs human decision (low confidence)"),
    }
    for sid, (typ, _, what, rule, fix, conf) in reading.items():
        d = sid.split("-")[0]
        row = next(r for r in by_doc[d] if r["sent_id"] == sid)
        findings.append({"doc_id": d, "sent_id": sid, "text": row["text"][:160], "type": typ, "node": None, "what": what, "rule": rule, "fix": fix, "confidence": conf})
    counts = collections.Counter((f["type"], f["confidence"].split(" (")[0]) for f in findings)
    (OUT / "findings_v2.json").write_text(json.dumps(findings, indent=1, ensure_ascii=False))
    L = ["# Technical findings in dataset/data/v2 (read-only analysis; v2 was not edited)", "",
         "Source: official UFAL validator (experiment 03) on the 4,362 sentences of 200 documents, a meaning-direction cycle analysis, and a reading of candidate number/date misses. Full per-sentence list: `findings_v2.json` (fields: doc_id, sent_id, node, concept, what, rule, fix, confidence).", "",
         "| type | findings | confident | needs a human decision |", "|---|---|---|---|"]
    types = sorted({f["type"] for f in findings})
    for t in types:
        fs = [f for f in findings if f["type"] == t]
        conf = sum(1 for f in fs if f["confidence"].startswith("confident"))
        L.append(f"| {t} | {len(fs)} | {conf} | {len(fs) - conf} |")
    L.append("")
    for t in types:
        fs = [f for f in findings if f["type"] == t]
        L.append(f"## {t} ({len(fs)})")
        L.append(f"Rule: {fs[0]['rule']}")
        L.append("")
        if t == "cycle-real":
            pats = collections.Counter(f["pattern"] for f in fs)
            L.append("Patterns: " + "; ".join(f"{p} x{c}" for p, c in pats.most_common()))
            L.append("")
        if t == "cycle-validator-artefact":
            L.append("No fix needed; listed in the JSON only. Sentences: " + ", ".join(f["sent_id"] for f in fs))
            L.append("")
            continue
        L.append("| sent_id | node | what | proposed fix | confidence |")
        L.append("|---|---|---|---|---|")
        for f in fs:
            L.append(f"| {f['sent_id']} | {f.get('node') or ''}{(' (' + f['concept'] + ')') if f.get('concept') else ''} | {f['what'][:170]} | {f['fix'][:150]} | {f['confidence'].split(' (')[0]} |")
        L.append("")
    (OUT / "FINDINGS_v2.md").write_text("\n".join(L))
    print(json.dumps({f"{a} | {b}": c for (a, b), c in sorted(counts.items())}, indent=1))
    print(len(findings))


if __name__ == "__main__":
    main()
