"""Merge the agents' polish (dataset/data/v3/expansion/work/polish/out_NN.jsonl) into the expansion's model output.

    venv/bin/python dataset/code/v2/apply_expansion_polish.py [--dry-run] [--dir=FOLDER]

FOLDER (default polish) is a folder under dataset/data/v3/expansion/ with out_NN.jsonl files.

Per changed sentence, checks before accepting:
  - the graph decodes, has no loop in meaning direction, no umr-unknown/amr-unknown;
  - it adds no v2-gate issue that the old graph did not have (fewer is the point);
  - articles inside a name that an agent removed because of the old gate bug (C20: "Down in a Hole")
    are put back.
A rejected change keeps the old graph and is listed. For accepted changes: alignment_fixes are applied,
alignments of nodes that no longer exist are dropped, document links to removed nodes are dropped,
and the documents' problems and umr_txt are written again. Every sentence keeps the agent's verdicts,
changes and unsure note in `polish`; graph_source says "model + rule fixes + agent polish (not reviewed)".
Writes polish/REVIEW_LISTS.json (unsure, rejected, source damaged, clauses missing) and backups
*.before_polish.jsonl.
"""

import contextlib
import io
import json
import logging
import re
import shutil
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import doc_fix_rules as F  # noqa: E402
import export_doc_umr as X  # noqa: E402
import fix_loops as L  # noqa: E402

MO = F.MO
P = MO.parent / "work" / next((a.split("=",1)[1] for a in sys.argv if a.startswith("--dir=")), "polish")
STAGE = {"polish": "agent polish"}.get(P.name, f"agent polish + {P.name} review")
SOURCE = re.compile(r"S2a|lost (words|a |the |its )|source text|truncated|cut off|garbled text|words? (are |is )?missing from the (source|text)", re.I)
MISSING = re.compile(r"(not in the graph|missing from the graph|graph (omits|has no|lacks|covers only)|is (still )?missing|never contained|not represented)", re.I)


def name_ops(graph):
    t = penman.decode(graph)
    inst = {v: c for v, _, c in t.instances()}
    ops = {}
    for v, r, x in t.attributes():
        if inst.get(v) == "name" and r.startswith(":op"):
            ops.setdefault(v, []).append((int(r[3:]), str(x).strip('"')))
    return {v: [w for _, w in sorted(o)] for v, o in ops.items()}


def restore_articles(old, new):
    """Put back an article inside a name that the agent dropped (old gate bug)."""
    o, n = name_ops(old), name_ops(new)
    for v, words in o.items():
        inner = [w for w in words[1:] if w.lower() in ("a", "an", "the")]
        if not inner or v not in n:
            continue
        if [w for w in words if not (w.lower() in ("a", "an", "the") and words.index(w) > 0)] == n[v] and n[v] != words:
            tree = penman.parse(new)
            for node in _nodes(tree.node):
                if node[0] == v:
                    rest = [(r, x) for r, x in node[1] if not r.startswith(":op")]
                    node[1][:] = rest + [(f":op{i}", f'"{w}"') for i, w in enumerate(words, 1)]
            new = penman.format(tree)
    return new


def _nodes(n):
    yield n
    for _, t in n[1]:
        if isinstance(t, tuple):
            yield from _nodes(t)


def main(dry):
    S = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    by = {s["uid"]: s for s in S}
    outs = {}
    for f in sorted(P.glob("out_*.jsonl")):
        for line in open(f):
            line = line.strip()
            if line:
                r = json.loads(line)
                outs[r["uid"]] = r
    lists = {"unsure": [], "rejected": [], "source_damaged": [], "clause_missing": [], "still_failing_gate": []}
    changed_docs, accepted, removed_vars = set(), 0, {}
    for uid, r in outs.items():
        s = by.get(uid)
        if s is None:
            continue
        note = r.get("unsure") or ""
        text_all = note + " " + " ".join(v.get("why", "") for v in r.get("verdicts", []))
        if note:
            lists["unsure"].append({"uid": uid, "note": note})
        if SOURCE.search(text_all):
            lists["source_damaged"].append({"uid": uid, "note": note[:300]})
        if MISSING.search(text_all):
            lists["clause_missing"].append({"uid": uid, "note": note[:300]})
        old = s["graph"] or ""
        new = (r.get("graph") or "").strip()
        s[P.name] = {k: r.get(k) for k in ("verdicts", "changes", "unsure")}
        if not new or new == old:
            if s["graph"] and G.check(s["graph"]):
                lists["still_failing_gate"].append(uid)
            continue
        try:
            if old:
                new = restore_articles(old, new)
            penman.decode(new)
            why = None
            if L.has_loop(new):
                why = "loop"
            elif re.search(r"/ (umr|amr)-unknown", new):
                why = "unknown placeholder"
            elif any(not re.fullmatch(r"s\d+[a-z]+\d*", v) for v, _, _ in penman.decode(new).instances()):
                why = "variable name the official validator rejects (s<N><letters><digits>)"
            else:
                before = set(G.check(old)) if old else {"no_valid_graph"}
                added = set(G.check(new)) - before
                if added:
                    why = f"new gate issues {sorted(added)}"
        except Exception as e:
            why = f"does not decode: {str(e)[:80]}"
        if why:
            lists["rejected"].append({"uid": uid, "why": why})
            continue
        nodes_new = {v for v, _, _ in penman.decode(new).instances()}
        nodes_old = {v for v, _, _ in penman.decode(old).instances()} if old else set()
        removed_vars[s["doc_id"]] = removed_vars.get(s["doc_id"], set()) | (nodes_old - nodes_new)
        al = {v: a for v, a in (s.get("alignment") or {}).items() if v in nodes_new}
        for v, a in (r.get("alignment_fixes") or {}).items():
            if v in nodes_new:
                al[v] = a
        s["alignment"] = al
        if not s["graph"] or not s["valid"]:
            s["valid"] = True
        s["graph"] = new
        s["graph_source"] = ((s.get("graph_source") or "model").replace(" (not reviewed)", "") + f" + {P.name} review (not reviewed)") if P.name != "polish" else "model + rule fixes + agent polish (not reviewed)"
        if G.check(new):
            lists["still_failing_gate"].append(uid)
        changed_docs.add(s["doc_id"])
        accepted += 1
    print(f"agent outputs {len(outs)} | graphs accepted {accepted} | rejected {len(lists['rejected'])}")
    for k, v in lists.items():
        print(f"  {k}: {len(v)}")
    if dry:
        return
    for name in ("sentences", "documents"):
        Path(MO / "history" / f"{name}.before_{P.name}.jsonl").parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MO / f"{name}.jsonl", MO / "history" / f"{name}.before_{P.name}.jsonl")
    with open(MO / "sentences.jsonl", "w") as f:
        for s in S:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    # documents: drop links to removed nodes, re-validate, write umr_txt again
    F.load_expansion()
    aligned = {}
    for s in S:
        if s["graph"] and s["valid"]:
            aligned.setdefault(s["doc_id"], {})[int(s["uid"].split("-s")[1])] = (s["words"], {v: tuple(a) for v, a in s.get("alignment", {}).items()})
    D = [json.loads(line) for line in open(MO / "documents.jsonl")]
    links_dropped = 0
    for d in D:
        if d["doc_id"] not in changed_docs:
            continue
        gone = removed_vars.get(d["doc_id"], set())
        a = d["annotation"]
        if gone:
            n0 = sum(len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked")
            a["temporal"] = [t for t in a.get("temporal", []) if t.get("event") not in gone and t.get("other") not in gone]
            a["modal"] = [m for m in a.get("modal", []) if m.get("event") not in gone and m.get("source") not in gone]
            a["coref"] = [[v for v in c if v not in gone] for c in a.get("coref", [])]
            a["coref"] = [c for c in a["coref"] if len(c) > 1]
            a["same_event"] = [[v for v in c if v not in gone] for c in a.get("same_event", [])]
            a["same_event"] = [c for c in a["same_event"] if len(c) > 1]
            a["relations"] = [x for x in a.get("relations", []) if not (set(str(v) for v in (x.values() if isinstance(x, dict) else x)) & gone)]
            links_dropped += n0 - sum(len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked")
        probs = F.VAL.validate(d["doc_id"], a)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            X.render(d["doc_id"], a, aligned=aligned.get(d["doc_id"], {}))
        left = [s["uid"] for s in S if s["doc_id"] == d["doc_id"] and (not s["graph"] or not s["valid"])]
        d["left_out"] = left
        d["problems"], d["n_problems"] = probs, len(probs)
        d["n_links"] = {k: len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked"}
        d["umr_txt"] = (f"# PREDICTION + rule fixes + {STAGE}, NOT REVIEWED. sentences left out (no valid graph): {left}\n"
                        f"# validator problems of the document-level links: {len(probs)}\n"
                        + "".join(f"#   {p}\n" for p in probs[:20]) + buf.getvalue())
    with open(MO / "documents.jsonl", "w") as f:
        for d in D:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    json.dump(lists, open(P / "REVIEW_LISTS.json", "w"), indent=1, ensure_ascii=False)
    print(f"documents rewritten {len(changed_docs)} | links to removed nodes dropped {links_dropped}")


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
