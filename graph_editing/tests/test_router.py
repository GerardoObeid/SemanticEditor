"""Tests of the router and the graph tools over our documents (final graphs and document-level
links; no hand-written expectations except the held-out prompt file):
    venv/bin/python -m pytest graph_editing/tests
- the tool registry is in sync with the README
- every graph operation, applied wherever its tool can act, on every sentence of the dataset, gives
  a valid graph (+ simple invariants)
- retrieval: prompts generated from the graphs ("Replace <name> with Foo"), truth from a scan of the
  same graphs (checks the index loses no mention; NOT an evaluation of real prompts)
- held-out tool accuracy (data/eval_prompts.jsonl), clause splitting, LLM-answer parsing/validation
Needs the embedding model in the local cache (HF_HUB_OFFLINE=1) and dataset/data/v2.
The test of one complete example document with links and alignments is `test_example_doc.py`,
which needs neither.
"""

import json
import re
from pathlib import Path

import pytest

from graph_editing.graph import graph_ops as ops
from graph_editing.graph import dataset, doc_graph
from graph_editing.graph.doc_graph import DocGraph, ROOT
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.router import (
    _refine_with_llm,
    build_llm_prompt,
    parse_llm_lines,
    route,
    score_sentences,
)
from graph_editing.routing.tool_select import split_clauses
from graph_editing.routing.tools import TOOLS, applicable_nodes

HERE = Path(__file__).resolve().parents[1]
_cache = {}


def docs():
    """Every document of our dataset in one index (final graphs and document-level links; the
    alignments are not needed here). Every query is restricted to one document."""
    if "d" not in _cache:
        d = dataset.load_documents(align=False)
        _cache["d"] = d
        _cache["ix"] = GraphIndex(list(d.values()))
    return _cache["d"], _cache["ix"]


def test_readme_lists_every_tool():
    text = (HERE / "README.md").read_text()
    missing = [a for a in TOOLS if f"`{a}`" not in text]
    assert (
        not missing
    ), f"README.md does not mention {missing}; paste the output of `python -m graph_editing.routing.tools`"


def test_pipeline_chains_use_existing_tools():
    from graph_editing.routing import tools as T

    names = set(T.TOOLS) | set(T.STEPS)
    for c, chain in T.CHAINS.items():
        assert all(x in names or x.startswith("<") for x in chain), c
    assert set(T.CHAIN_OF) == set(T.TOOLS)  # every edit tool has a chain
    # sentence, then graph, then tuned with the others
    assert (
        T.chain_for("insert_sentence").index("draft_content")
        < T.chain_for("insert_sentence").index("parse_text")
        < T.chain_for("insert_sentence").index("align_entities")
    )


def test_apply_op_matches_direct_functions():
    d, _ = docs()
    s = d["d0051"].sentences[1]
    node = next(v for v in s.nodes if v in s.parents and s.nodes[v] != "name")
    assert ops.apply_op(s.graph, "remove_subgraph", node) == ops.remove_subgraph(s.graph, node)
    assert ops.apply_op(s.graph, "no_such_tool", node)[1]["ok"] is False


def test_dataset_documents_carry_graphs_links_and_alignments():
    d, _ = docs()
    assert set(d) == set(dataset.document_ids())
    assert all(s.pg is not None for x in d.values() for s in x.sentences), "every graph parses"
    assert all(x.has_links for x in d.values()), "every document has document-level links"
    special = dataset.CONCEIVERS
    for x in d.values():
        nodes = x.var2sent()
        dangling = [
            l for l in x.links for v in (l.src, l.tgt) if v not in nodes and v not in special
        ]
        assert not dangling, (x.doc_id, dangling[:2])
    aligned = dataset.load_document("d0025")
    assert all(set(s.align) == set(s.nodes) for s in aligned.sentences)


def test_load_gold_reads_the_release_data_when_present():
    if not doc_graph.GOLD_DOCS.exists():
        pytest.skip("release data not available (umr_data/README.md)")
    g = DocGraph.load_gold("english_umr-0001")
    assert len(g.sentences) == 28 and {l.kind for l in g.cross_links()} >= {"coref", "temporal"}


def test_load_gold_without_the_release_data_says_what_to_do(monkeypatch, tmp_path):
    monkeypatch.setattr(doc_graph, "GOLD_DOCS", tmp_path / "missing.jsonl")
    with pytest.raises(FileNotFoundError, match="umr_data/README.md"):
        DocGraph.load_gold("english_umr-0001")


def test_graph_ops_on_every_real_sentence():
    d, _ = docs()
    n = bad = 0
    for doc in d.values():
        for s in doc.sentences:
            nodes = lambda tool: applicable_nodes(s, tool)  # noqa: E731
            checks = []
            for v in nodes("remove_subgraph"):
                new, rep = ops.remove_subgraph(s.graph, v)
                checks.append(
                    rep["ok"] and len(re.findall(r"/", new)) < len(re.findall(r"/", s.graph))
                )
            for v in nodes("add_subgraph")[:3]:
                new, rep = ops.add_subgraph(s.graph, v, ":mod", "(zzq / test)")
                back, rep2 = ops.remove_subgraph(new, "zzq")
                # add then remove = same node set
                checks.append(
                    rep["ok"]
                    and rep2["ok"]
                    and sorted(re.findall(r"\w+ / ", back))
                    == sorted(re.findall(r"\w+ / ", s.graph))
                )
            for v in nodes("change_concept")[:3] + nodes("change_frame")[:3]:
                new, rep = ops.change_concept(s.graph, v, "zzz-01")
                checks.append(rep["ok"] and "zzz-01" in new)
            for v in nodes("change_name")[:2]:
                new, rep = ops.change_name(s.graph, v, "Foo Bar")
                checks.append(rep["ok"] and '"Foo"' in new and '"Bar"' in new)
            for v in nodes("set_polarity")[:2]:
                new, rep = ops.set_attribute(s.graph, v, ":polarity", "-")
                checks.append(rep["ok"] and ":polarity -" in new)
            for v in nodes("change_role")[:2]:
                new, rep = (
                    ops.change_role(s.graph, v, ":mod")
                    if len(s.parents.get(v, [])) == 1
                    else (s.graph, {"ok": True})
                )
                checks.append(rep["ok"])
            for v in nodes("replace_subgraph")[:2]:
                if len(s.parents.get(v, [])) == 1:
                    new, rep = ops.replace_subgraph(s.graph, v, "(zzq / test)")
                    checks.append(rep["ok"] and "zzq / test" in new)
            n += len(checks)
            bad += checks.count(False)
    print(f"   {n} operations on real graphs, {bad} failed")
    assert n > 1000 and bad == 0


def test_retrieval_on_generated_prompts():
    d, ix = docs()
    tp = fp = fn = cases = 0
    for doc in d.values():
        names = {}
        for s in doc.sentences:
            for nm in set(s.names.values()):
                names.setdefault(nm, set()).add(s.idx)
        for nm, truth in names.items():
            if len(truth) < 2 or re.search(r"\d", nm):
                continue
            got = set(score_sentences(doc, f"Replace {nm} with Foo", "change_name", ix))
            tp += len(got & truth)
            fp += len(got - truth)
            fn += len(truth - got)
            cases += 1
    print(
        f"   {cases} generated prompts: sentence recall {tp / (tp + fn):.3f}, precision {tp / (tp + fp):.3f}"
    )
    assert cases >= 50 and tp / (tp + fn) >= 0.99


def test_grounding():
    d, ix = docs()
    from graph_editing.routing.ground import Grounder

    g = Grounder(ix)
    gs, novel = g.ground("Replace Mousepox with smallpox everywhere", "d0025")
    # name found in the graph (+ longer names containing it), new word flagged as new
    assert "Mousepox" in [x.item for x in gs if x.kind == "entity"] and "smallpox" in novel
    assert not any(x.item in ("replace",) for x in gs)  # the instruction verb is not content
    gs, _ = g.ground("I don't think the dehydration signs are useful", "d0025")
    assert {x.item for x in gs} >= {"sign", "dehydrate"}  # semantic: dehydration ~ dehydrate


def test_dates_and_facts_are_indexed():
    d, ix = docs()
    lo, hi = ix.slice["d0036"]
    # "July 6, 2022" from a date-entity node
    assert any(lo <= g < hi for g, _ in ix.dates[("ymd", 2022, 7, 6)])
    # s006: JWHO provided reproductive health services
    position = next(s.idx for s in d["d0036"].sentences if s.source_id == "d0036-s006")
    f = [ix.facts[i] for i in ix.facts_by_frame["provid"] if ix.facts[i].g == lo + position]
    assert f and "jwho" in f[0].args["ARG0"] and "servic" in f[0].args["ARG1"]


def test_old_new_values_from_syntax():
    from graph_editing.routing.ground import nlp, old_new

    for prompt, old, new in [
        ("2022 should be 2021", "2022", "2021"),
        ("replace Mississippi with Alabama", "Mississippi", "Alabama"),
        ("change 200 dead to 300 dead", "200", "300"),
        ("it's step 3 not step 2", "2", "3"),
    ]:
        doc = nlp()(prompt)
        o, n = old_new(doc)
        assert [doc[i].text for i in o] == [old] and [doc[i].text for i in n] == [new], (
            prompt,
            o,
            n,
        )


def test_facts_and_dates_rank_the_right_sentence():
    from graph_editing.routing.ground import Grounder

    doc = docs()[0]["d0036"]
    g = Grounder(GraphIndex([doc]))  # one document per index, as the commands run

    def top(prompt):
        scores = g.score(g.ground(prompt, "d0036")[0])
        return max(scores.items(), key=lambda kv: kv[1][0])[0]

    # who provides what, not just the words
    assert doc.sentences[top("JWHO don't provide abortions")].source_id == "d0036-s006"
    gs, _ = g.ground("the dates are off, 2022 should be 2021", "d0036")
    scores = g.score(gs)
    best = max(x[0] for x in scores.values())
    sc = {doc.sentences[k].source_id[-3:] for k, v in scores.items() if v[0] >= 0.5 * best}
    assert sc == {"003", "031"}, sc  # only the OLD value's sentences


def test_tool_and_sentence_selection_on_heldout_prompts():
    d, ix = docs()
    if not ix.dense_ready():
        return print("   (skipped: embedding model not available)")
    from graph_editing.cli.eval_tools import evaluate

    r = evaluate("hybrid", out=lambda *a: None)
    print(
        f"   held-out: tool top-1 {r['top1']:.2f}, top-3 {r['top3']:.2f}; sentences recall {r['recall']:.2f}, precision {r['precision']:.2f}"
    )
    assert r["top1"] >= 0.75 and r["recall"] >= 0.65 and r["precision"] >= 0.65


def test_clause_split():
    assert len(split_clauses("Remove the intro and then make the ending shorter")) == 2
    assert len(split_clauses("Replace Dr. Green with Anna")) == 1


def test_llm_filter_stage():
    from graph_editing.routing.router import llm_filter, route_targets

    d, ix = docs()
    doc = d["d0025"]
    prompt = "remove the part about hand washing and the spread of the disease"
    targets, _ = route_targets(doc, prompt, "remove_subgraph", ix, [])
    asked = []
    out = llm_filter(
        doc,
        prompt,
        "remove_subgraph",
        ix,
        targets,
        lambda p: asked.append(p) or ("yes" if len(asked) == 1 else "no"),
        [],
    )
    # one closed question per candidate; only the 'yes' one kept
    assert len(asked) >= 2 and len(out) == 1 + sum(t.role != "direct" for t in targets)
    notes = []
    # all-no answer is ignored
    assert (
        llm_filter(doc, prompt, "remove_subgraph", ix, targets, lambda p: "no", notes) == targets
        and notes
    )
    # exact tools are never filtered
    assert llm_filter(doc, prompt, "change_name", ix, targets, lambda p: "no", []) == targets


def test_llm_layer():
    d, ix = docs()
    doc = d["d0025"]
    assert parse_llm_lines("remove_subgraph | 4 | drop it\nchange_name | 0,1 | rename", 30)[1][
        1
    ] == [0, 1]
    for bad in ("Sure! I would delete it.", "explode | 1 | x"):
        try:
            parse_llm_lines(bad, 30)
            raise AssertionError("accepted")
        except ValueError:
            pass
    plan = route(doc, "Replace Mousepox with smallpox", index=ix)
    p = build_llm_prompt(doc, "x", [0, 1], ["change_name", "clarify"])
    assert "{{" not in p and len(p) < 4000  # small-model budget
    out = _refine_with_llm(
        doc,
        "Replace Mousepox with smallpox",
        plan,
        lambda p: "change_name | 0 | rename Mousepox",
        ix,
    )
    assert out.source == "llm+semantic" and out.edits[0].tool == "change_name"
