"""Read-only preview of an edit: what the editor would change, never applied.

    document + prompt  ->  the real router (tool, sentences, nodes, links)
                       ->  for the tools whose arguments can be read from the prompt, the edited
                           graph and the edited text of every sentence that carries the change.

The document is the one we annotate: sentence graphs with unique variables, the word alignment of
each sentence and the document-level links. Nothing is modified: every `after` is a proposal.

Arguments are read from the prompt for two tools only:
  change_name   the old name is the entity the prompt grounds with role "old", the new name is the
                new material of the prompt ("Replace Mousepox with smallpox")
  set_quantity  the old number is grounded with role "old", the new one is the new number of the prompt
For every other tool the preview lists the sites but does not choose the arguments (the planner is
not built); the caller can then pass `operations` to preview a specific graph change.

    venv/bin/python -m graph_editing.cli.preview "Replace Mousepox with smallpox" --doc d0025
"""

import re

from graph_editing.graph import graph_ops, span_edit
from graph_editing.graph.dataset import links_from_annotation
from graph_editing.graph.doc_graph import DocGraph, Sentence
from graph_editing.routing.router import route

NUMBER = re.compile(r"^\d[\d.,]*$")


def build_document(sentences, analysis=None, doc_id="doc"):
    """A DocGraph from what the platform stores.

    sentences: [{"text", "penman", "alignment": {var: [first, last]} (optional), "id" (optional)}]
    analysis: the document-level result, {"temporal", "modal", "coref", "same_event"|"sameEvent"}
    """
    built = []
    for index, item in enumerate(sentences):
        sentence = Sentence.build(
            index, item["text"], item["penman"], item.get("id") or f"s{index + 1}"
        )
        sentence.align = {var: tuple(span) for var, span in (item.get("alignment") or {}).items()}
        built.append(sentence)
    document = DocGraph(doc_id, built)
    if analysis:
        document.links, document.dropped_links = links_from_annotation(
            analysis, document.var2sent()
        )
    return document


def preview(document, prompt, index, operations=None):
    """The router's answer for `prompt` plus a read-only preview of the change. `index` is a
    GraphIndex over `document`."""
    plan = route(document, prompt, index=index)
    edits = []
    for edit in plan.edits:
        previews, status, note = _previews(document, edit)
        edits.append(
            {
                "tool": edit.tool,
                "request": edit.request,
                "confidence": edit.confidence,
                "alternatives": [{"tool": t, "score": s} for t, s in edit.alternatives],
                "needs_clarification": edit.needs_clarification,
                "notes": edit.notes,
                "grounded": edit.grounded,
                "novel": edit.novel,
                "targets": [
                    {
                        "index": t.sent_idx,
                        "role": t.role,
                        "score": round(t.score, 3),
                        "reasons": t.reasons,
                        "nodes": t.nodes,
                    }
                    for t in edit.targets
                ],
                "sites": [
                    {"index": x.sent_idx, "var": x.var, "concept": x.concept} for x in edit.sites
                ],
                "preserve": list(edit.preserve),
                "preview_status": status,
                "preview_note": note,
                "previews": previews,
            }
        )
    return {
        "prompt": prompt,
        "doc_id": document.doc_id,
        "source": plan.source,
        "notes": plan.notes,
        "has_links": document.has_links,
        "applied": False,
        "edits": edits,
        "operation_previews": [_operation_preview(document, op) for op in operations or []],
    }


def _previews(document, edit):
    """(previews, status, note): status is "ready", "no_match" or "needs_arguments"."""
    if edit.tool == "change_name":
        return _rename(document, edit)
    if edit.tool == "set_quantity":
        return _requantify(document, edit)
    note = (
        f"{edit.tool}: the sites are located but the arguments are not chosen (the planner is not "
        "built). Send `operations` to preview a specific graph change."
    )
    return [], "needs_arguments", note


def _grounded_old(edit, kind):
    """What the prompt says to replace: the words grounded with role "old". When the syntax marks no
    role ("change 16 to 18"), a single grounded item of that kind is taken as the old one."""
    items = [g["item"] for g in edit.grounded if g["kind"] == kind and g.get("role") == "old"]
    if not items:
        items = [g["item"] for g in edit.grounded if g["kind"] == kind and g.get("role") is None]
        if len(set(items)) != 1:
            return []
    return list(dict.fromkeys(items))


def _new_values(edit, kinds, accept=lambda value: True):
    """The values the prompt introduces: its new material, plus the words it names with role "new"
    when the document already has them (e.g. a number that occurs elsewhere in the text)."""
    values = [x for x in edit.novel if accept(x)]
    for g in edit.grounded:
        if g.get("role") == "new" and g["kind"] in kinds and accept(g["span"]):
            values.append(g["span"])
    return list(dict.fromkeys(values))


def _match_case(old_name, new_name):
    """A name that was capitalised in the node stays capitalised ("Mousepox" -> "Smallpox")."""
    if old_name[:1].isupper() and new_name[:1].islower():
        return new_name[:1].upper() + new_name[1:]
    return new_name


def _rename(document, edit):
    old = _grounded_old(edit, "entity")
    new = _new_values(edit, ("entity", "text"))
    if not old or len(new) != 1:
        return (
            [],
            "needs_arguments",
            "change_name needs one old name and one new name in the prompt.",
        )
    previews = []
    for target in edit.targets:
        sentence = document.sentences[target.sent_idx]
        for var in span_edit.nodes_named(sentence.graph, old[0]):
            name = _match_case(span_edit.node_text(sentence.graph, var), new[0])
            graph, report = graph_ops.change_name(sentence.graph, var, name)
            text, text_report = span_edit.edit_sentence(sentence, var, name)
            previews.append(_item(sentence, var, graph, report, text, text_report))
    note = f"rename {old[0]!r} -> {new[0]!r}"
    return previews, "ready" if previews else "no_match", note


def _requantify(document, edit):
    old = [re.sub(",", "", x) for x in _grounded_old(edit, "number")]
    new = _new_values(edit, ("number",), accept=lambda value: bool(NUMBER.match(value)))
    if not old or len(new) != 1:
        return [], "needs_arguments", "set_quantity needs one old number and one new number."
    previews = []
    for target in edit.targets:
        sentence = document.sentences[target.sent_idx]
        for var, attributes in sentence.attrs.items():
            for attribute in (":quant", ":value"):
                if re.sub(",", "", attributes.get(attribute, "")) == old[0]:
                    graph, report = graph_ops.set_attribute(sentence.graph, var, attribute, new[0])
                    text, text_report = span_edit.edit_number(sentence.text, old[0], new[0])
                    previews.append(_item(sentence, var, graph, report, text, text_report))
    note = f"change the number {old[0]} -> {new[0]}"
    return previews, "ready" if previews else "no_match", note


def _item(sentence, var, graph, report, text, text_report):
    """One preview entry. The text is proposed only when the graph change is valid and the words
    of the node were found in the sentence."""
    patched = report["ok"] and text_report["ok"]
    return {
        "index": sentence.idx,
        "sid": sentence.sid,
        "var": var,
        "concept": sentence.nodes.get(var, ""),
        "before": {"graph": sentence.graph, "text": sentence.text},
        "after": {
            "graph": graph if report["ok"] else None,
            "text": text if patched else None,
        },
        "text_patch": (
            {"span": list(text_report["span"]), "old": text_report["old"]} if patched else None
        ),
        "report": {
            "ok": report["ok"],
            "notes": report.get("notes", [])
            + ([text_report["why"]] if not text_report["ok"] else []),
        },
    }


def _operation_preview(document, operation):
    """Preview of an explicit operation {"tool", "index", "node", "args": {...}} on one sentence
    (graph only: the text of a general graph change is not regenerated)."""
    index = operation.get("index", -1)
    if not 0 <= index < len(document.sentences):
        return {"operation": operation, "report": {"ok": False, "notes": ["no such sentence"]}}
    sentence = document.sentences[index]
    graph, report = graph_ops.apply_op(
        sentence.graph,
        operation.get("tool", ""),
        operation.get("node"),
        **operation.get("args", {}),
    )
    return {
        "operation": operation,
        "index": index,
        "sid": sentence.sid,
        "before": {"graph": sentence.graph, "text": sentence.text},
        "after": {"graph": graph if report["ok"] else None, "text": None},
        "report": {"ok": report["ok"], "notes": report.get("notes", [])},
    }
