"""Alignment review, step 2: check the reviewers' corrections, apply them to the base, write a sheet.

Usage: align_pilot_apply.py [alignment_pilot | alignment_full]  (folder under provenance/)
Input:  provenance/alignment_pilot/base.json, provenance/alignment_pilot/corrections.json
        (the workflow's output: [{docs, corrections: [...], graph_issues: [...]}])
Output: provenance/alignment_pilot/reviewed.json   {sent_id: {var: [a, b]}}
        provenance/alignment_pilot/REVIEW.md       every change with its words, for the person who checks
        provenance/alignment_pilot/rejected.json   corrections that failed a check
Checks: the sentence and variable exist; `old` equals the base span; the new span lies inside the
tokens and has start <= end; after applying, no word belongs to two nodes unless AL6 (name + its
entity) or AL8 (a composite entity contains its parts) allows it. sentences.jsonl is not modified.
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import penman

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "dataset/data/v2"
P = V2 / "provenance" / (sys.argv[1] if len(sys.argv) > 1 else "alignment_pilot")
COMPOSITE = {"date-entity", "temporal-quantity", "monetary-quantity", "distance-quantity", "mass-quantity",
             "volume-quantity", "percentage-entity", "date-interval"}


def main():
    rows = {r["sent_id"]: r for r in map(json.loads, open(V2 / "sentences.jsonl"))}
    base = json.loads((P / "base.json").read_text())
    groups = json.loads((P / "corrections.json").read_text())
    new = {s: {v: list(sp) for v, sp in al.items()} for s, al in base.items()}
    ok, rejected, issues = [], [], []
    for g in groups:
        issues += g.get("graph_issues", [])
        for c in g["corrections"]:
            s, v = c["sent_id"], c["var"]
            why = None
            if s not in base:
                why = "unknown sentence"
            elif v not in base[s]:
                why = "unknown variable"
            elif list(c["old"]) != base[s][v]:
                why = f"old {c['old']} != base {base[s][v]}"
            else:
                a, b = c["new"]
                n = len(rows[s]["tokens"])
                if not ((a, b) == (0, 0) or (1 <= a <= b <= n)):
                    why = "span out of range"
            if why:
                rejected.append({**c, "why": why})
            else:
                new[s][v] = list(c["new"])
                ok.append(c)
    # overlaps after applying
    overlaps = []
    for s, al in new.items():
        g = penman.decode(rows[s]["graph"])
        inst = {v: c for v, _, c in g.instances()}
        named = {t: src for src, r, t in g.edges() if r == ":name"}
        owner = defaultdict(list)
        for v, (a, b) in al.items():
            for i in range(a, b + 1) if a else ():
                owner[i].append(v)
        for i, vs in owner.items():
            rest = [v for v in vs if inst.get(v) not in COMPOSITE and not (v in named and named[v] in vs)]
            if len(rest) > 1:
                overlaps.append((s, i, rows[s]["tokens"][i - 1], rest))
    (P / "reviewed.json").write_text(json.dumps(new, indent=0))
    (P / "rejected.json").write_text(json.dumps(rejected, indent=1))
    by_rule = Counter(c["rule"] for c in ok)
    nodes = sum(len(a) for a in base.values())
    out = ["# Alignment pilot: changes to review", "",
           f"{len(base)} sentences, {nodes} nodes. Accepted corrections: {len(ok)} "
           f"({len(ok) / nodes:.1%} of the nodes); rejected by the checks: {len(rejected)}; "
           f"words still claimed by two nodes: {len(overlaps)}.", "",
           "By rule: " + ", ".join(f"{k} {n}" for k, n in by_rule.most_common()), "",
           "Mark each line: keep it, or write the right span. Rules: dataset/guidelines/ALIGNMENT_GUIDELINES.md.", ""]
    by_sent = defaultdict(list)
    for c in ok:
        by_sent[c["sent_id"]].append(c)
    for s in sorted(by_sent):
        r = rows[s]
        toks = r["tokens"]
        inst = {v: c for v, _, c in penman.decode(r["graph"]).instances()}
        w = lambda sp: " ".join(toks[sp[0] - 1:sp[1]]) if sp[0] else "(none)"
        out += [f"## {s}", "", r["text"], ""]
        for c in by_sent[s]:
            note = f" ({c['note']})" if c.get("note") else ""
            out.append(f"- [ ] `{c['var']}` {inst.get(c['var'])}: {c['old'][0]}-{c['old'][1]} \"{w(c['old'])}\" -> "
                       f"{c['new'][0]}-{c['new'][1]} \"{w(c['new'])}\", {c['rule']}{note}")
        out.append("")
    if overlaps:
        out += ["## Words still claimed by two nodes", ""] + [f"- {s} token {i} \"{t}\": {', '.join(vs)}" for s, i, t, vs in overlaps] + [""]
    if rejected:
        out += ["## Rejected corrections", ""] + [f"- {c['sent_id']} {c['var']}: {c['why']}" for c in rejected] + [""]
    if issues:
        out += ["## Possible graph problems (not changed)", ""] + [f"- {i['sent_id']}: {i['note']}" for i in issues] + [""]
    (P / "REVIEW.md").write_text("\n".join(out))
    print(f"accepted {len(ok)}, rejected {len(rejected)}, overlaps {len(overlaps)}, graph issues {len(issues)}")
    print(by_rule.most_common())


if __name__ == "__main__":
    main()
