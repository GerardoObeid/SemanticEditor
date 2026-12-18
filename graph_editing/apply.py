"""Making the change a preview described.

`apply_changes` is stateless: it takes the document the preview was made for and the previews the user
accepted, and returns the NEW state of the document. The caller saves it (one transaction) and keeps the
old version if it wants an undo. Nothing is stored here.

An accepted preview is {index, op: {tool, node, args}, text_patches: [{span, old, new}]}, exactly as the
preview sent it: the graph operation is run again (it is deterministic) and the text is patched with the
words the preview showed, so the small model is not asked again and the user gets what they saw.

What follows from the change is done too: the alignment of a sentence whose text changed is recomputed,
the links that name a removed node are dropped from the analysis, and the modal strength of a negated
event follows its polarity. What cannot be settled here is returned for review (`review`) and the
sentences that should be parsed again (`reparse`).
"""

import copy

from graph_editing.graph import alignment, graph_ops
from graph_editing.graph.diff import graph_diff
from graph_editing.graph.doc_graph import Sentence
from graph_editing.graph.text_patch import apply_text_patches
from graph_editing.impact import NEGATIVE, impact


class ApplyError(ValueError):
    """The request cannot be applied (a wrong index, a graph that does not parse)."""


def _run(graph, op):
    tool, node, args = op.get("tool", ""), op.get("node"), op.get("args") or {}
    if tool == "extend_sentence":  # the words change (text patches); the graph is parsed again
        return graph, {"ok": True, "notes": []}
    if tool == "set_polarity" and args.get("value", "-") == "-":
        from graph_editing.preview import (
            _negated_graph,
        )  # the polarity and the modal strength that goes with it

        return _negated_graph(graph, node)
    return graph_ops.apply_op(graph, tool, node, **args)


def _summary(diff, op):
    parts = []
    for change in diff["changed"]:
        what = change["what"]
        parts.append(
            f"{change['var']}: {what.lstrip(':')} {change['from']!r} -> {change['to']!r}"
            if what != "concept"
            else f"{change['var']}: {change['from']} -> {change['to']}"
        )
    if diff["removed_nodes"]:
        parts.append("removed " + ", ".join(diff["removed_nodes"]))
    if diff["added_nodes"]:
        parts.append("added " + ", ".join(n["var"] for n in diff["added_nodes"]))
    return "; ".join(parts) or op.get("tool", "")


def _update_analysis(analysis, removed, negated):
    """The analysis without the links that name a removed node, and with the modal strength of each
    negated event flipped."""
    result = copy.deepcopy(analysis or {})
    gone = set(removed)
    result["temporal"] = [
        l for l in result.get("temporal", []) if l["event"] not in gone and l["other"] not in gone
    ]
    result["modal"] = [
        l for l in result.get("modal", []) if l["event"] not in gone and l["source"] not in gone
    ]
    for link in result["modal"]:
        if link["event"] in negated and link["strength"] in NEGATIVE:
            link["strength"] = NEGATIVE[link["strength"]]
    for key in ("coref", "same_event", "sameEvent"):
        if key in result:
            chains = [[v for v in chain if v not in gone] for chain in result[key]]
            result[key] = [chain for chain in chains if len(chain) > 1]
    if "relations" in result:
        result["relations"] = [
            r for r in result["relations"] if r.get("from") not in gone and r.get("to") not in gone
        ]
    return result


def apply_changes(document, analysis, accepted):
    """{sentences, analysis, changes, review, warnings, reparse}; see the module docstring."""
    graphs = {s.idx: s.graph for s in document.sentences}
    texts = {s.idx: s.text for s in document.sentences}
    patches, ops, warnings, changes = {}, {}, [], []
    review, negated, tools = [], set(), []
    for item in accepted:
        index, op = item.get("index", -1), item.get("op") or {}
        if not 0 <= index < len(document.sentences):
            raise ApplyError(f"no sentence {index}")
        graph, report = _run(graphs[index], op)
        if not report["ok"]:
            warnings.append(
                f"sentence {index}: {op.get('tool')} on {op.get('node')} was not applied: {report.get('notes')}"
            )
            continue
        diff = graph_diff(graphs[index], graph)
        graphs[index] = graph
        ops.setdefault(index, []).append(op)
        patches.setdefault(index, []).extend(item.get("text_patches") or [])
        changes.append(
            {
                "index": index,
                "var": op.get("node"),
                "tool": op.get("tool"),
                "summary": _summary(diff, op),
            }
        )
        tools.append((index, op))
        if op.get("tool") == "set_polarity":
            negated.add(op.get("node"))
        review += impact(document, op.get("tool", ""), [(index, op.get("node"))])["items"]
    removed = set()
    sentences = []
    for sentence in document.sentences:
        index = sentence.idx
        text, conflicts = apply_text_patches(texts[index], patches.get(index, []))
        warnings += [
            f"sentence {index}: a text patch was not applied ({c['why']}): {c['patch']}"
            for c in conflicts
        ]
        changed = graphs[index] != sentence.graph or text != sentence.text
        new = Sentence.build(index, text, graphs[index], sentence.sid)
        if new.pg is None:
            raise ApplyError(f"the graph of sentence {index} does not parse after the change")
        removed |= set(sentence.nodes) - set(new.nodes)
        spans = {v: list(a) for v, a in sentence.align.items() if v in new.nodes}
        if text != sentence.text:
            spans = {v: list(a) for v, a in alignment.align(graphs[index], text).items()}
        sentences.append(
            {
                "index": index,
                "id": sentence.sid,
                "text": text,
                "penman": graphs[index],
                "words": text.split(),
                "alignment": spans,
                "changed": changed,
            }
        )
    seen, unique_review = set(), []
    for item in review:
        key = (item["index"], item["var"], item["relation"], item["severity"])
        if key not in seen and item["index"] not in {
            c["index"] for c in changes if c["var"] == item["var"]
        }:
            seen.add(key)
            unique_review.append(item)
    return {
        "applied": True,
        "sentences": sentences,
        "analysis": _update_analysis(analysis, removed, negated),
        "changes": changes,
        "review": unique_review,
        "warnings": warnings,
        "reparse": [
            s["index"]
            for s in sentences
            if s["changed"] and s["text"] != document.sentences[s["index"]].text
        ],
    }


def insert_state(document, analysis, after, text, graph, sid=None):
    """The new state of the document after a sentence is inserted after sentence `after` (-1: at the
    start). `graph` is the parse of `text` made by the caller's parser; here it gets variables that are
    new in the document, an alignment and the links it brings (`insert.py`). Same shape as
    `apply_changes`, plus `new_index`."""
    from graph_editing.insert import insert_sentence

    inserted, report = insert_sentence(document, after, text, lambda _: graph, sid=sid)
    if not report["ok"]:
        raise ApplyError(report["why"])
    new_index = report["index"]
    result = copy.deepcopy(analysis or {})
    result.setdefault("modal", [])
    result.setdefault("coref", [])
    old_links = {(l.kind, l.src, l.rel, l.tgt) for l in document.links}
    for link in inserted.links:
        if (link.kind, link.src, link.rel, link.tgt) in old_links:
            continue
        if link.kind == "modal":
            result["modal"].append({"source": link.src, "strength": link.rel, "event": link.tgt})
        elif link.kind == "coref" and link.rel == "same-entity":
            chain = next((c for c in result["coref"] if link.tgt in c), None)
            if chain is not None:
                chain.append(link.src)
            else:
                result["coref"].append([link.tgt, link.src])
    sentences = [
        {
            "index": s.idx,
            "id": s.sid,
            "text": s.text,
            "penman": s.graph,
            "words": s.text.split(),
            "alignment": {v: list(a) for v, a in s.align.items()},
            "changed": s.idx == new_index,
        }
        for s in inserted.sentences
    ]
    return {
        "applied": True,
        "new_index": new_index,
        "sentences": sentences,
        "analysis": result,
        "changes": [
            {
                "index": new_index,
                "var": None,
                "tool": "insert_sentence",
                "summary": f"inserted after sentence {after}: {text}",
            }
        ],
        "review": [],
        "warnings": [
            "the temporal links and the pronouns of the new sentence are not linked: run the document-level analysis"
        ],
        "reparse": [],
    }
