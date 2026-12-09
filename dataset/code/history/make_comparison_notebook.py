"""Builds AND executes out/export/comparisson.ipynb (initial graph vs consensus graph, and the
models we could request).

The notebook needs only penman, smatch and the standard library (no pandas, no matplotlib): it reads
out/export/table.jsonl and funnel.json, written by export_txt.py.
Run:  venv/bin/python dataset/code/history/make_comparison_notebook.py
The executor below is a small one on top of jupyter_client (nbformat/nbclient are not installed in
the venv); it stores the outputs in the file so the notebook
opens with its results.
"""

import json, queue, sys, uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NB = HERE.parents[1] / "data" / "work" / "export" / "comparisson.ipynb"

CELLS = []
md = lambda s: CELLS.append(("markdown", s.strip("\n")))
code = lambda s: CELLS.append(("code", s.strip("\n")))

md("""
# Initial graph vs consensus

What the parser gets wrong, what changes between the graph that comes out of the corrector and the one left after the 3-run consensus, and which models we would ask for to improve it.
480 sentences from 20 documents; 123 of them were reviewed (by the user, with Gemini's help). That reviewed version is the reference we measure against, and the models of the pipeline never saw it.
""")

code("""
import json, re, html, collections, statistics
from pathlib import Path
import penman, smatch
from IPython.display import HTML, display

root = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "umr_curated").exists())
EXPORT = root / "dataset/data/work/export"
T = [json.loads(l) for l in open(EXPORT / "table.jsonl")]
funnel = json.load(open(EXPORT / "funnel.json"))
by_id = {r["id"]: r for r in T}
flat = lambda g: re.sub(r"\\s+", " ", g).strip()

def counts(a, b):
    smatch.match_triple_dict.clear()      # smatch caches by node mapping, not by graph pair: without this the scores drift upward
    return smatch.get_amr_match(flat(a), flat(b), sent_num=1)

def one(a, b):
    if flat(a) == flat(b): return 1.0
    m, t, g = counts(a, b)
    return smatch.compute_f(m, t, g)[2]

def micro(pairs):
    M = T_ = G = 0
    for a, b in pairs:
        m, t, g = counts(a, b); M += m; T_ += t; G += g
    return smatch.compute_f(M, T_, G)[2]

def band(x): return ">=0.95" if x >= 0.95 else "0.85-0.95" if x >= 0.85 else "<0.85"

def trip(g):
    t = penman.decode(g).triples
    inst = {s: c for s, r, c in t if r == ":instance"}
    rel = collections.Counter(f"{inst[s]} {r} {inst.get(x, x)}" for s, r, x in t if r != ":instance")
    return rel + collections.Counter(f"node {c}" for c in inst.values())

def diff(a, b):
    ta, tb = trip(a), trip(b)
    return [f"+ {k}" for k in (tb - ta)] + [f"- {k}" for k in (ta - tb)]

def bars(items, scale=1.0, width=380):
    rows = "".join(f"<tr><td style='padding:2px 10px 2px 0'>{html.escape(l)}</td><td><div style='background:#4a7fb5;height:14px;width:{int(width * v / scale)}px'></div></td>"
                   f"<td style='padding-left:8px'>{txt}</td></tr>" for l, v, txt in items)
    display(HTML(f"<table>{rows}</table>"))

def side(sid, cols=("start", "consensus", "reference")):
    r = by_id[sid]
    names = {"start": "initial", "consensus": "consensus", "reference": "reviewed"}
    cols = [c for c in cols if r.get(c)]
    cells = "".join(f"<td style='vertical-align:top;padding-right:14px'><b>{names[c]}</b><pre style='font-size:11px;margin:0'>{r[c]}</pre></td>" for c in cols)
    display(HTML(f"<p><b>{sid}</b> (agreement {r['agreement']:.2f}) — {r['text']}</p><table><tr>{cells}</tr></table>"))
    d = diff(r["start"], r["consensus"])
    print("changes initial -> consensus:", *d, sep="\\n  ") if d else print("no changes")
""")

md("""
## 1. What the parser gets wrong

The baseline parser is BART-large (dev Smatch 0.506, test 0.467). These are its most common mistakes, ranked by how much they matter. They come from its output on dev and test (123 gold sentences, so treat small counts as indications) and on our 20,060 usable sentences, where there is no gold and the counts come from rules. "No speech verb" uses a broad word list (said, told, according to, reported...), so those shares are approximate.
""")
code("""
e = funnel["parser_errors"]
sh = e["say_root_share"]
print("1. A say-01 wrapper at the root of the graph, share of sentences:")
bars([(k, sh[k][0] / sh[k][1], f"{sh[k][0]}/{sh[k][1]}  ({sh[k][0] / sh[k][1]:.0%})") for k in ("gold train", "gold dev", "gold test", "parser dev", "parser test", "parser corpus")])
pd_, gd_ = sh["parser dev"][0] + sh["parser test"][0], sh["gold dev"][0] + sh["gold test"][0]
nc, cc = e["say_without_cue"]["parser dev+test"], e["say_without_cue"]["parser corpus"]
print(f"dev+test: the parser puts say-01 at the root of {pd_} sentences, the gold of {gd_}; {nc[0]} of the parser's {nc[1]} have no speech verb in the text.")
print(f"corpus: {cc[0]:,} of {cc[1]:,} ({cc[0] / cc[1]:.0%}) of the parser's wrappers have no speech verb in the text.")
print("The gold is itself inconsistent (the train documents use the wrapper a lot, dev and test almost never) and the parser learned that mix.")
""")
code("""
n_, pn, at, co = e["nodes"], e["person_nodes"], e["attributes_gold_vs_parser"], e["corpus"]
fmt = lambda pairs: ", ".join(f"{k} {v:+d}" for k, v in pairs)
rows = [
 ("2", "Extra person nodes", f"{pn['parser']} person nodes against {pn['gold']} in the gold ({pn['parser'] / pn['gold'] - 1:+.0%}); {co['bare_placeholder']:,} of {co['sentences']:,} corpus sentences ({co['bare_placeholder'] / co['sentences']:.0%}) contain an empty person or thing node"),
 ("3", "Content that is missing", f"{n_['parser']:,} nodes against {n_['gold']:,} in the gold ({n_['parser'] / n_['gold'] - 1:+.0%}). Missing most: {fmt(e['missing'])}. Negation: {at[':polarity'][1]} :polarity against {at[':polarity'][0]}; :mode is never predicted ({at[':mode'][1]} against {at[':mode'][0]})"),
 ("4", "Senses and roles outside PropBank", f"a sense that is not in the index in {co['sense_outside_index']:,} corpus sentences ({co['sense_outside_index'] / co['sentences']:.0%}); a role that the frame does not list in {co['role_not_in_frame']:,} ({co['role_not_in_frame'] / co['sentences']:.0%})"),
 ("5", "Aspect leans to state", f"{at['aspect=state'][1]} of the parser's {at[':aspect'][1]} aspect values are state ({at['aspect=state'][1] / at[':aspect'][1]:.0%}), against {at['aspect=state'][0]} of {at[':aspect'][0]} in the gold ({at['aspect=state'][0] / at[':aspect'][0]:.0%})"),
 ("6", "No usable graph", f"{co['no_graph']} sentences without a graph and {co['degenerate']} degenerate ones (one concept repeated) out of {co['records']:,}; {e['dev_test_invalid']} invalid output on dev and test"),
]
display(HTML("<table style='border-spacing:10px 4px'><tr><th>#</th><th>mistake</th><th>what we measured</th></tr>" + "".join(f"<tr><td>{a}</td><td><b>{b}</b></td><td>{c}</td></tr>" for a, b, c in rows) + "</table>"))
print("most over-generated concepts (parser minus gold, dev and test):", fmt(e["over_generated"]))
""")
md("""
### What survives the rules and the corrector
The graph the pipeline produced before the review, against the reviewed graph (123 sentences). The review was made with Gemini's help, so some edits are our conventions (for example aspect), not parser mistakes.
""")
code("""
def rels(g):
    t = penman.decode(g).triples
    return collections.Counter(r for s, r, x in t if r != ":instance")
add, rem, changed, nrev = collections.Counter(), collections.Counter(), 0, 0
for r in T:
    if not r["reference"]: continue
    a, b = rels(r["start"]), rels(r["reference"]); nrev += 1
    changed += a != b; add.update(b - a); rem.update(a - b)
core = lambda c: sum(v for k, v in c.items() if re.fullmatch(r":ARG[0-3]", k))
print(f"{changed} of {nrev} reviewed sentences differ from the graph the pipeline produced. Relations the review added (+) and removed (-):")
top = lambda c, n=6: c.most_common(n)
bars([(f"+ {k}", v / max(add.values()), str(v)) for k, v in top(add)] + [(f"- {k}", v / max(add.values()), str(v)) for k, v in top(rem)])
print(f"core roles (:ARG0 to :ARG3) are {core(rem) / sum(rem.values()):.0%} of the relations the review removed (roles wrongly assigned or attached) but only {core(add) / sum(add.values()):.0%} of those it added; "
      "the additions are mostly aspect, modifiers, names and coordination operands (missing content).")
""")

md("## 2. Structure\nShare of graphs that pass the checker at each step (the same 480 sentences).")
code("""
names = {"parser graph, canonical form only": "parser (canonical form only)",
         "after the deterministic rules (conform)": "+ deterministic rules",
         "after rules + corrector gpt-4.1-mini": "+ corrector gpt-4.1-mini",
         "final (reviewed, or medoid of 3 GLM runs)": "final (reviewed, or 3-run consensus)"}
n = funnel["n"]
bars([(names[k], v / n, f"{v}/{n}  ({v / n:.1%})") for k, v in funnel["stages"].items()])
""")

md(
    "## 3. Agreement between the 3 runs\nWhen the three independent runs give the same graph there is strong consensus. Below: how close each agreement band ends up to the reviewed version (Smatch)."
)
code("""
auto = [r for r in T if not r["reviewed"]]
cnt = collections.Counter(band(r["agreement"]) for r in auto)
print(f"{len(auto)} sentences with no review: mean agreement {statistics.mean(r['agreement'] for r in auto):.3f}; "
      f"identical in all 3 runs: {sum(len(set(map(flat, r['finals']))) == 1 for r in auto)}")
bars([(b, cnt[b] / len(auto), f"{cnt[b]}") for b in (">=0.95", "0.85-0.95", "<0.85")])

rev = [r for r in T if r["reviewed"]]
rows = ""
for b in (">=0.95", "0.85-0.95", "<0.85"):
    g = [r for r in rev if band(r["agreement"]) == b]
    rows += (f"<tr><td>{html.escape(b)}</td><td>{len(g)}</td><td>{micro([(r['start'], r['reference']) for r in g]):.3f}</td>"
             f"<td>{micro([(r['consensus'], r['reference']) for r in g]):.3f}</td></tr>")
tot = f"<tr><td><b>all</b></td><td>{len(rev)}</td><td>{micro([(r['start'], r['reference']) for r in rev]):.3f}</td><td>{micro([(r['consensus'], r['reference']) for r in rev]):.3f}</td></tr>"
display(HTML("<p>Reviewed sentences (Smatch against the reviewed version):</p><table style='border-spacing:12px 2px'>"
             "<tr><th>agreement</th><th>n</th><th>initial</th><th>consensus</th></tr>" + rows + tot + "</table>"))
""")

md(
    "## 4. Changes with strong consensus\nWe only look at sentences where the consensus changed the initial graph. Do the changes made with high agreement get closer to the reviewed version than the ones made with low agreement?"
)
code("""
for r in T:
    r["changed"] = flat(r["start"]) != flat(r["consensus"])
    if r["reference"]: r["delta"] = one(r["consensus"], r["reference"]) - one(r["start"], r["reference"])
print(f"changed by the consensus: {sum(r['changed'] for r in T)} of {len(T)}  "
      f"(with agreement >=0.95: {sum(r['changed'] and r['agreement'] >= .95 for r in T)})")
rows = ""
for name, f in (("high agreement (>=0.95)", lambda r: r["agreement"] >= .95), ("medium agreement (0.85-0.95)", lambda r: .85 <= r["agreement"] < .95), ("low agreement (&lt;0.85)", lambda r: r["agreement"] < .85)):
    g = [r for r in rev if r["changed"] and f(r)]
    if not g: continue
    up, down = sum(r["delta"] > .02 for r in g), sum(r["delta"] < -.02 for r in g)
    rows += f"<tr><td>{name}</td><td>{len(g)}</td><td>{up}</td><td>{down}</td><td>{statistics.mean(r['delta'] for r in g):+.3f}</td></tr>"
display(HTML("<p>Only reviewed sentences that were changed. Better/worse = closer to / further from the reviewed version (Smatch, margin 0.02):</p><table style='border-spacing:12px 2px'>"
             "<tr><th>band</th><th>changed</th><th>better</th><th>worse</th><th>mean change</th></tr>" + rows + "</table>"))
""")
md(
    "The changes almost always bring the graph closer to the reviewed version. The ones made with high agreement are the safest; the ones with low agreement gain more but sometimes make it worse. Examples of strong consensus, the ones that get closest:"
)
code("""
best = sorted((r for r in rev if r["changed"] and r["agreement"] >= .95), key=lambda r: -r["delta"])[:3]
for r in best: side(r["id"])
""")

md(
    "## 5. Where it fails\nThe consensus does not fix everything. One case where the change moves the graph away from the reviewed version, and one case where the three runs agree on something wrong."
)
code("""
worse = sorted((r for r in rev if r["changed"]), key=lambda r: r["delta"])[:1]
for r in worse: side(r["id"])
side("d0057-s001", cols=("start", "consensus"))
""")

CTX = json.load(open(HERE.parents[1] / "data" / "work" / "export" / "funnel.json"))[
    "context"
]  # written by export_txt.py: run it first
_fits, _need, _n95, _tps = (
    CTX["docs_that_fit"],
    CTX["need_total"],
    CTX["doc_sentences"]["p95"],
    CTX["tokens_per_sentence"],
)
_ratio = (_n95 * (_n95 + 1) / 2 * _tps) / CTX["doc_tokens"]["p95"]

md("""
## 6. Proposal: several models, from different families

Today `gpt-4.1-mini` (Azure) corrects and `glm-5.3-flash` (the school server) judges and repairs. We do not know which models will be offered or at what price, so this asks for roles, not names.

**Why not one model for everything**

- **Independence.** A model judging its own repairs is not a check. Our judge changes its verdict on 7 of 30 graphs when repeated and approves its own repairs, so the judge, the repairer and the corrector should be different models.
- **Different families make different mistakes.** Agreement between runs of one model already predicts quality (0.850 with high agreement, 0.709 with low), but those runs share the same blind spots. Agreement across families should be a stronger signal. That is a hypothesis to test, not a result.
- **Each role needs something different.** A cheap model is enough for the corrector ($0.0008 per sentence). The hard sentences need a stronger repairer and many iterations (more runs and rounds with the same judge raised them from 0.708 to 0.738). The document level needs a very long context. The final parser has to be small enough to run locally.

| What we ask for | Why | How we test it | Success criterion |
|---|---|---|---|
| **A judge from another family** (not Gemini: the reference was made with its help) | Independence. A first test with `gpt-4.1` as the judge that accepts repairs did not help (0.657 vs 0.708), so we test it first as a measuring instrument | The 123 reviewed sentences, as they are and with one injected error, judged twice | Right kind of injected error found in more than 75% of cases (61% today); verdict repeated in more than 90% |
| **A stronger repairer with high throughput** | The hard band (36% of the sentences) is where the errors remain, and more runs and rounds helped at no cost | The 38 hard reviewed sentences, then the 128 new ones | Smatch of at least 0.78 on that band (0.738 today) |
| **A long-context model for the document level** | Links between sentences need the whole document in view (next section) | The 7 gold documents with document-level annotation | Agreement with the gold links; whole-document vs sentence-by-sentence mode compared |
| **An open-weight model and a GPU** | The goal of the project is an editing loop that runs on small local models. A Qwen-class model with LoRA could receive the candidate frames in the prompt | Same data and seed as BART | Better than dev 0.506 / test 0.467 |

One model per role is better than a single large model: it keeps the judge independent of the repairer, and it keeps the cost of each step proportional to what the step needs.
""")

md("""
## 7. Document-level annotation: the model and the context it needs

The document level (coreference, temporal and modal links, links between sentences) will be annotated by an LLM from the sentence graphs, and validated on the 7 gold documents that have document-level annotation (255 sentences; one of them has 141 sentences, about as long as a 95th-percentile document of our corpus). A link can join two sentences that are far apart, so the model needs the whole document in view. How large is that?
""")
code("""
c = funnel["context"]
print(f"{c['docs']} documents, {c['sentences']:,} usable sentences, about {c['tokens_per_sentence']} tokens per sentence (text + graph); tokens counted with {c['tokenizer']}\\n")
eps, tpe = c["events_per_sentence"], c["output_tokens_per_event"]["mean"]
rows = ""
for name, tk, ns, total in (("median document", c["doc_tokens"]["median"], c["doc_sentences"]["median"], c["need_total"]["median_doc"]),
                            ("95th percentile", c["doc_tokens"]["p95"], c["doc_sentences"]["p95"], c["need_total"]["p95_doc"]),
                            ("longest document", c["doc_tokens"]["max"], c["doc_sentences"]["max"], c["need_total"]["longest_doc"])):
    rows += (f"<tr><td>{name}</td><td>{ns}</td><td>{tk:,}</td><td>{c['instructions_tokens'] + c['examples_allowance_tokens']:,}</td>"
             f"<td>{round(ns * eps * tpe):,}</td><td><b>{total:,}</b></td></tr>")
display(HTML("<table style='border-spacing:12px 2px'><tr><th>document</th><th>sentences</th><th>text + graphs</th><th>instructions + examples</th><th>output</th><th>total</th></tr>" + rows + "</table>"))
print(f"output: {eps} events per sentence x {tpe} tokens per event (measured on the 11-document pilot: {c['output_tokens_per_event']['min']}-{c['output_tokens_per_event']['max']}). "
      f"Instructions: the document-level and sentence-level rules ({c['instructions_tokens']:,} tokens); examples: an assumed {c['examples_allowance_tokens']:,}.\\n")
print("documents that fit, counting document + instructions + examples + output:")
bars([(f"{int(k) // 1000}k tokens", v / c["docs"], f"{v} of {c['docs']}") for k, v in c["docs_that_fit"].items()])
n = c["doc_sentences"]["p95"]
print(f"\\nsentence by sentence with the earlier graphs resent each time (no caching): ~{n * (n + 1) // 2 * c['tokens_per_sentence']:,} input tokens for a 95th-percentile document, "
      f"against {c['doc_tokens']['p95']:,} in one pass ({n * (n + 1) / 2 * c['tokens_per_sentence'] / c['doc_tokens']['p95']:.0f}x)")
""")
md(f"""
**What we need: at least one model with a context window of 128k tokens (200k or more preferred) and room to write about 25k tokens of output (plus whatever it spends thinking).**

- **Why 128k.** Counting the document, the instructions and the output, {_fits['128000']} of {CTX['docs']} documents ({_fits['128000'] / CTX['docs']:.0%}) fit in 128k, and only {_fits['32000']} ({_fits['32000'] / CTX['docs']:.0%}) fit in 32k. The longest document needs about {_need['longest_doc'] // 1000}k, so 200k covers all of them.
- **Why not chunk the document.** Annotating sentence by sentence with carried state does not remove the need: by the last sentence the model has to see every earlier graph and link, and resending them each time costs about {_ratio:.0f} times more input tokens for a 95th-percentile document (without caching).
- **Why an LLM here at all.** The links are annotated from the sentence graphs and checked on the 7 gold documents; the earlier pilot with `gpt-4.1` produced links for 11 documents.
- **What is still untested.** The pilot used small documents. How well a model uses 70k or more tokens is exactly what this request would measure, and a long window does not guarantee it. Token counts come from a proxy tokenizer; real ones differ by some tens of percent.
""")


def execute(cells):
    from jupyter_client.manager import start_new_kernel

    km, kc = start_new_kernel(kernel_name="python3", cwd=str(ROOT))
    out_cells, n = [], 0
    try:
        for kind, src in cells:
            cell = {
                "id": uuid.uuid4().hex[:8],
                "cell_type": kind,
                "metadata": {},
                "source": src.splitlines(True),
            }
            if kind == "code":
                n += 1
                cell.update(execution_count=n, outputs=[])
                mid = kc.execute(src)
                while True:
                    try:
                        m = kc.get_iopub_msg(timeout=600)
                    except queue.Empty:
                        raise SystemExit("timeout in a cell")
                    if m["parent_header"].get("msg_id") != mid:
                        continue
                    t, c = m["msg_type"], m["content"]
                    if t == "stream":
                        if (
                            cell["outputs"]
                            and cell["outputs"][-1].get("name") == c["name"]
                            and cell["outputs"][-1]["output_type"] == "stream"
                        ):
                            cell["outputs"][-1]["text"].append(c["text"])
                        else:
                            cell["outputs"].append(
                                {"output_type": "stream", "name": c["name"], "text": [c["text"]]}
                            )
                    elif t == "display_data":
                        cell["outputs"].append(
                            {
                                "output_type": "display_data",
                                "data": c["data"],
                                "metadata": c.get("metadata", {}),
                            }
                        )
                    elif t == "execute_result":
                        cell["outputs"].append(
                            {
                                "output_type": "execute_result",
                                "execution_count": n,
                                "data": c["data"],
                                "metadata": c.get("metadata", {}),
                            }
                        )
                    elif t == "error":
                        cell["outputs"].append(
                            {
                                "output_type": "error",
                                "ename": c["ename"],
                                "evalue": c["evalue"],
                                "traceback": c["traceback"],
                            }
                        )
                    elif t == "status" and c["execution_state"] == "idle":
                        break
            out_cells.append(cell)
    finally:
        kc.stop_channels()
        km.shutdown_kernel(now=True)
    return out_cells


if __name__ == "__main__":
    cells = execute(CELLS)
    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    NB.write_text(json.dumps(nb, ensure_ascii=False, indent=1))
    errs = [
        (i, o["ename"], o["evalue"])
        for i, c in enumerate(cells)
        for o in c.get("outputs", [])
        if o["output_type"] == "error"
    ]
    print("written", NB, "| cells", len(cells), "| errors", errs or "none")
