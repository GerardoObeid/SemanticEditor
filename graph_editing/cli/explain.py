"""Why were these sentences chosen? Prints the full decision trace of the search for one prompt.
    venv/bin/python -m graph_editing.cli.explain "JWHO don't provide abortions" --doc d0036 [--tool assert_claim] [--retrieval hybrid|grounded]
Shows: (1) what the prompt was grounded to (span -> graph item, how it matched, similarity, old/new
role) and the NEW words; (2) every candidate sentence with its score
split into the contribution of each matched item, the whole-prompt similarity term, and the rule
that kept or dropped it; (3) COUNTERFACTUALS: for each grounded item, what
changes if that evidence is removed (which kept sentences would be dropped = decisive evidence;
which dropped sentences would come back = what that item was suppressing).
"""

import argparse
import os
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.graph import dataset
from graph_editing.routing.ground import Grounder
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.router import retrieval_trace, route

HERE = Path(__file__).resolve().parents[1]


def counterfactuals(doc, prompt, tool, index, gs, novel, base):
    sel0 = {x["idx"] for x in base["sentences"] if x["selected"]}
    out = []
    for k, g in enumerate(gs):
        t = retrieval_trace(doc, prompt, tool, index, gs[:k] + gs[k + 1 :], novel, base["mode"])
        sel = {x["idx"] for x in t["sentences"] if x["selected"]}
        out.append((g, sel0 - sel, sel - sel0))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt")
    ap.add_argument("--doc", required=True)
    ap.add_argument("--tool")
    ap.add_argument("--retrieval", default="hybrid", choices=["grounded", "hybrid"])
    ap.add_argument("--top", type=int, default=8)
    a = ap.parse_args()
    doc = dataset.load_document(a.doc)
    ix = GraphIndex([doc])
    ix.retrieval = a.retrieval
    ix.dense_ready()
    tool = a.tool or route(doc, a.prompt, index=ix).edits[0].tool
    sel = getattr(ix, "_sel", None)
    gr = Grounder(ix)
    ix._gr = gr
    gs, novel = gr.ground(a.prompt, doc.doc_id, sel.op_terms(tool) if sel else ())
    tr = retrieval_trace(doc, a.prompt, tool, ix, gs, novel, a.retrieval)
    print(f"prompt: {a.prompt!r}   tool: {tool}   retrieval: {a.retrieval}\n")
    print("1. WHAT THE PROMPT WAS GROUNDED TO")
    for g in tr["groundings"]:
        if g["kind"] != "text":
            print(
                f"   {g['span']!r:34} -> {g['kind']}:{g['item']}   [{g['how']}, similarity {g['score']}"
                + (f", {g['role']}" if g.get("role") else "")
                + f", reaches {g['nodes']} nodes]"
            )
    if tr["novel"]:
        print(f"   NEW words (not in the document): {', '.join(tr['novel'])}")
    print(f"\n2. SENTENCES   rule: {tr['rule']}")
    for x in tr["sentences"][: a.top]:
        s = doc.sentences[x["idx"]]
        mark = "KEPT   " if x["selected"] else "dropped"
        print(
            f"   {mark} {s.sid}  final {x['final']:.2f} (grounded {x['grounded']}"
            + (f" + similarity {x['dense']}" if x.get("dense") is not None else "")
            + f")   {x['why']}"
        )
        print(f"             {s.text[:100]!r}")
        for p in sorted(x["parts"], key=lambda p: -p["contribution"])[:5]:
            print(
                f"             +{p['contribution']:5.2f}  {p['kind']}:{p['item']}   (prompt word {p['span']!r}, {p['how']}, sim {p['similarity']}, idf {p['idf']}, weight {p['weight']}"
                + (f", {p['role']}" if p["role"] else "")
                + ")"
            )
    if len(tr["sentences"]) > a.top:
        print(f"   ... {len(tr['sentences']) - a.top} more candidates")
    print("\n3. COUNTERFACTUALS (remove one piece of evidence and re-decide)")
    for g, lost, gained in counterfactuals(doc, a.prompt, tool, ix, gs, novel, tr):
        if g.kind == "text" and not (lost or gained):
            continue
        txt = []
        if lost:
            txt.append("DECISIVE for " + ", ".join(doc.sentences[i].sid[-4:] for i in sorted(lost)))
        if gained:
            txt.append("suppresses " + ", ".join(doc.sentences[i].sid[-4:] for i in sorted(gained)))
        if txt:
            print(f"   without {g.kind}:{g.item} ({g.span!r}): " + "; ".join(txt))


if __name__ == "__main__":
    main()
