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

import hashlib
import json
import re

from graph_editing import addition, execute, intent as prompt_intent, verify
from graph_editing.graph import graph_ops, span_edit
from graph_editing.graph.dataset import links_from_annotation
from graph_editing.graph.diff import graph_diff
from graph_editing.graph.doc_graph import DocGraph, Sentence
from graph_editing.graph.text_patch import text_patches
from graph_editing.impact import NEGATIVE, impact, insertion_impact
from graph_editing.routing.router import route

ADDITION_TOOLS = (
    "add_subgraph",
    "assert_claim",
    "insert_sentence",
)  # the tools that put new content in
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


def content_hash(document):
    """A short hash of what a document says (sentence ids, texts, graphs and links), so a caller can tell
    that the document it saves into is still the one the preview was made for."""
    material = {
        "sentences": [[s.sid, s.text, s.graph] for s in document.sentences],
        "links": sorted([l.kind, l.src, l.rel, l.tgt] for l in document.links),
    }
    return hashlib.sha1(json.dumps(material, sort_keys=True).encode()).hexdigest()[:16]


def preview(
    document, prompt, index, operations=None, entities=None, writer=None, prompt_graph=None
):
    """The router's answer for `prompt` plus a read-only preview of the change. `index` is a
    GraphIndex over `document`; `writer` (a small language model, `writer.QwenWriter`) writes the new
    words of an event for a negation, and without it that text is not proposed."""
    plan = route(document, prompt, index=index)
    reading = _read_prompt(prompt, prompt_graph)
    edits = []
    for edit in plan.edits:
        previews, status, note, conflicts = None, None, None, []
        router_tool, router_confidence = edit.tool, edit.confidence
        if reading is not None:
            previews, status, note, conflicts = _from_the_prompt_graph(document, reading, edit)
        if previews is None:
            previews, status, note = _previews(document, edit, prompt, entities, writer, index)
        for item in previews or []:
            item["summary"] = describe(item)
        decided_by = _decided_by(edit, router_tool, reading is not None)
        edits.append(
            {
                "tool": edit.tool,
                "request": edit.request,
                # the probability belongs to the tool the classifier chose; when the form of the request
                # changed the tool there is no probability for the new one: null, with the reason
                "confidence": edit.confidence if decided_by == "classifier" else None,
                "decided_by": decided_by,
                "router_tool": router_tool,
                "router_confidence": router_confidence,
                "grounding": edit.grounding,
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
                "conflicts": conflicts,
                "previews": previews,
                "impact": _with_insertions(
                    document, impact(document, edit.tool, _changed_nodes(edit, previews)), previews
                ),
            }
        )
    return {
        "prompt": prompt,
        "doc_id": document.doc_id,
        "source": plan.source,
        "notes": plan.notes,
        "has_links": document.has_links,
        "applied": False,
        "document_hash": content_hash(document),
        "edits": edits,
        "insert_order": _insert_order(edits),
        "operation_previews": [_operation_preview(document, op, writer) for op in operations or []],
    }


def _with_insertions(document, found, previews):
    """`found` (the impact of the changed nodes) plus, for each new sentence, what it sits between."""
    for item in previews or []:
        if item.get("kind") != "insert":
            continue
        more = insertion_impact(document, item["op"]["after"])
        found["items"] = sorted(
            {
                (i["index"], i["var"], i["relation"], i["why"]): i
                for i in found["items"] + more["items"]
            }.values(),
            key=lambda x: (x["index"], x["var"], x["relation"]),
        )
        for index, severities in more["sentences"].items():
            found["sentences"].setdefault(index, []).extend(severities)
    return found


def describe(item):
    """What one proposed change does, in plain words, for the screen that asks the user to accept or
    reject it: {title, change, why}. `change` is the one line to read (before -> after); `why` is what the
    request was taken to mean."""
    kind = item.get("kind", "edit")
    before = (item.get("before") or {}).get("text")
    after = (item.get("after") or {}).get("text")
    number = (item.get("index") or 0) + 1
    if kind == "insert":
        where = f"after sentence {number - 1}" if number > 1 else "at the start"
        return {
            "title": f"Add a new sentence {where}",
            "change": f"+ {after}",
            "why": item.get("placed_by", "")
            and f"placed {item['placed_by']}"
            or "new content the document does not have",
        }
    if kind == "extend":
        return {
            "title": f"Extend sentence {number}",
            "change": f"{before}  ->  {after}",
            "why": f"the new content belongs to this sentence: {item.get('fact', '')}",
        }
    patches = item.get("text_patches") or []
    words = "; ".join(f"'{p['old']}' -> '{p['new']}'" for p in patches if "old" in p and "new" in p)
    return {
        "title": f"Edit sentence {number}"
        + (f" ({item['concept']})" if item.get("concept") else ""),
        "change": words or (f"{before}  ->  {after}" if after else "text not proposed"),
        "why": "; ".join((item.get("report") or {}).get("notes", [])),
    }


def _decided_by(edit, router_tool, has_prompt_graph):
    """Who chose the tool: the classifier, or (when the preview changed it) the form of the request."""
    if edit.tool == router_tool:
        return "classifier"
    if has_prompt_graph and edit.tool in ("replace_subgraph", "remove_subgraph", "assert_claim"):
        return "the graph of the prompt (its structure, not the classifier)"
    return "the form of the request (a statement or an 'add that' clause is not a command)"


def _insert_order(edits):
    """[[edit, preview], ...] in the order to apply several insertions so that no position moves under
    another: from the last anchor to the first, and for the same anchor the later request first (so the
    sentences end up in the order of the request)."""
    found = [
        (e, k, p["op"]["after"])
        for e, edit in enumerate(edits)
        for k, p in enumerate(edit["previews"] or [])
        if p.get("kind") == "insert"
    ]
    found.sort(key=lambda f: (-f[2], -f[0], -f[1]))
    return [[e, k] for e, k, _ in found]


def _read_prompt(prompt, prompt_graph):
    """The prompt read from its own graph (`intent.py`), or None when the caller sent no graph or the graph
    does not parse."""
    if not prompt_graph:
        return None
    try:
        return prompt_intent.read(prompt, prompt_graph)
    except ValueError:
        return None


def _from_the_prompt_graph(document, reading, edit):
    """(previews, status, note, conflicts) from the structure of the prompt's graph, or previews None when
    the graph says nothing more than the tool classifier did.

    A command with two contents is a replacement, whatever its verb; the old content is searched in the
    document and the new one is the prompt's own subgraph. A statement that says the opposite of a sentence
    is a claim: the places where they disagree are listed and no edit is chosen."""
    if reading.imperative and len(reading.arguments) >= 2:
        edit.tool = "replace_subgraph"
    if reading.imperative and edit.tool in ("replace_subgraph", "remove_subgraph"):
        found = prompt_intent.plan(document, reading, edit.tool)
        if not found:
            return None, None, None, []
        previews = [_intent_item(document, item) for item in found]
        verb = "replace" if edit.tool == "replace_subgraph" else "remove"
        return (
            previews,
            "ready",
            f"{verb} the content the prompt describes (found by its graph)",
            [],
        )
    if not reading.imperative:
        conflicts = prompt_intent.conflicts(document, reading)
        if conflicts:
            edit.tool = "assert_claim"
            note = "the statement disagrees with the document here; choose what to change"
            return [], "needs_choice", note, conflicts
    return None, None, None, []


def _intent_item(document, item):
    sentence = document.sentences[item["index"]]
    op = item["op"]
    graph, report = graph_ops.apply_op(sentence.graph, op["tool"], op["node"], **op.get("args", {}))
    words, span = sentence.text.split(), item["old_span"]
    text, text_report = None, {
        "ok": False,
        "why": "the words of the old content were not found in the sentence",
    }
    if span:
        if op["tool"] == "replace_subgraph" and item["new"]:
            text = prompt_intent.swap_words(sentence.text, tuple(span), item["new"])
        elif op["tool"] == "remove_subgraph":
            text = execute._tidy(" ".join(words[: span[0] - 1] + words[span[1] :]))
            if words[span[1] - 1].endswith((".", "!", "?")) and not text.endswith((".", "!", "?")):
                text += words[span[1] - 1][-1]
        text_report = {"ok": text is not None, "why": "", "span": tuple(span), "old": item["old"]}
    return _item(sentence, op["node"], graph, report, text, text_report, op)


def _changed_nodes(edit, previews):
    """The nodes the edit changes: those of the previews, else the nodes the prompt matched."""
    if previews:
        return [(p["index"], p["var"]) for p in previews if p.get("var")]
    return [(t.sent_idx, var) for t in edit.targets if t.role == "direct" for var in t.nodes]


def _previews(document, edit, prompt, entities, writer, index=None):
    """(previews, status, note): status is "ready", "no_match" or "needs_arguments"."""
    if index is not None and addition.states_content(edit.request, declarative_only=True):
        if edit.tool not in ADDITION_TOOLS:
            edit.tool = "add_subgraph"
        return addition.plan(
            document, edit.request, writer, index._embedder(), targets=edit.targets
        )  # a statement is never a command: it adds a detail or a sentence
    planner = {
        "change_name": lambda: _rename(document, edit, prompt, entities),
        "set_quantity": lambda: _requantify(document, edit),
        "set_polarity": lambda: _negate(document, edit, writer),
        "remove_subgraph": lambda: _remove(document, edit),
    }.get(edit.tool)
    if planner:
        result = planner()
        if result[1] == "ready":
            return result
    if index is not None and (
        edit.tool in ADDITION_TOOLS or addition.states_content(edit.request)
    ):  # no planner resolved it: new content is previewed as a new sentence
        if edit.tool not in ADDITION_TOOLS:
            edit.tool = "add_subgraph"
        return addition.plan(
            document, edit.request, writer, index._embedder(), targets=edit.targets
        )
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


def _one_name(names):
    """Several names that are one: "Derzis" and "Diane Derzis" (the document's full name for the part the
    prompt wrote) are the shortest one, the way the user wrote it."""
    if len(names) < 2:
        return names
    shortest = min(names, key=lambda n: len(n.split()))
    words = shortest.lower().split()

    def inside(name):
        parts = name.lower().split()
        return any(parts[i : i + len(words)] == words for i in range(len(parts) - len(words) + 1))

    return [shortest] if all(inside(n) for n in names) else names


def _name_arguments(document, edit, prompt, entities):
    """(old, new) for a rename. The syntax reads them first; when it cannot tell exactly one old and
    one new name (a capitalised instruction verb or a multi-word new name leaves several candidate
    words), the entity spans of the prompt decide: a span the document has as a name is the old one,
    a span it does not have is the new one."""
    old = _one_name(_grounded_old(edit, "entity"))
    new = _new_values(edit, ("entity", "text"))
    if (old and len(new) == 1) or entities is None:
        return old, new
    spans = [text for text, _, _ in entities(prompt)]
    known = {span_edit.normalise(name) for s in document.sentences for name in s.names.values()}
    from_document = [x for x in spans if span_edit.normalise(x) in known]
    from_user = [x for x in spans if span_edit.normalise(x) not in known]
    if len(from_user) == 1 and len(from_document) <= 1:
        new = from_user
        old = (
            old
            if old and not (len(from_document) == 1 and from_document[0] not in old)
            else from_document
        )
    return old, new


def _rename(document, edit, prompt="", entities=None):
    old, new = _name_arguments(document, edit, prompt, entities)
    if len(old) != 1 or len(new) != 1:
        return (
            [],
            "needs_arguments",
            "change_name needs one old name and one new name in the prompt.",
        )
    previews = []
    for target in edit.targets:
        sentence = document.sentences[target.sent_idx]
        for var, full in span_edit.names_containing(sentence.graph, old[0]):
            name = _match_case(full, span_edit.replace_part(full, old[0], new[0]))
            op = {"tool": "change_name", "node": var, "args": {"name": name}}
            graph, report = graph_ops.change_name(sentence.graph, var, name)
            text, text_report = span_edit.edit_sentence(sentence, var, name)
            previews.append(_item(sentence, var, graph, report, text, text_report, op))
    note = f"rename {old[0]!r} -> {new[0]!r}"
    return previews, "ready" if previews else "no_match", note


def _requantify(document, edit):
    # a year is a number too: "change 1995 to 1996" edits :year of a date, as "15 to 12" edits :quant
    old = [re.sub(",", "", x) for x in _grounded_old(edit, "number") or _grounded_old(edit, "date")]
    new = _new_values(edit, ("number",), accept=lambda value: bool(NUMBER.match(value)))
    if not old or len(new) != 1:
        return [], "needs_arguments", "set_quantity needs one old number and one new number."
    previews = []
    for target in edit.targets:
        sentence = document.sentences[target.sent_idx]
        for var, attributes in sentence.attrs.items():
            for attribute in (":quant", ":value", ":year"):
                if re.sub(",", "", attributes.get(attribute, "")) == old[0]:
                    graph, report = graph_ops.set_attribute(sentence.graph, var, attribute, new[0])
                    op = {
                        "tool": "set_quantity",
                        "node": var,
                        "args": {"value": new[0], "attr": attribute},
                    }
                    text, text_report = span_edit.edit_number(sentence.text, old[0], new[0])
                    previews.append(_item(sentence, var, graph, report, text, text_report, op))
    note = f"change the number {old[0]} -> {new[0]}"
    return previews, "ready" if previews else "no_match", note


def _carrier(sentence, var):
    """The node to remove so that nothing is left hanging: when `var` is the last core argument of an event
    ("with security cameras destroyed": the camera is the only thing `destroy` has), the event only said
    something about it, so the event goes with it. Climbs while that holds; never takes the top node.
    """
    while True:
        parents = [p for p, role in sentence.parents.get(var, []) if role.startswith(":ARG")]
        if len(parents) != 1 or parents[0] == sentence.pg.top:
            return var
        parent = parents[0]
        below = execute.removed_nodes(sentence, var)
        others = [
            c
            for r, c in sentence.children.get(parent, [])
            if r.startswith(":ARG") and c not in below
        ]
        if others or ":aspect" not in sentence.attrs.get(parent, {}):
            return var
        var = parent


def _remove(document, edit):
    """Remove what the prompt names: in each sentence the request is about, the grounded nodes that are not
    already inside another grounded node ("security cameras" is one removal, at the camera), each taken out
    with what hangs below it and with its words."""
    previews = []
    for target in edit.targets:
        if target.role != "direct" or not target.nodes:
            continue
        sentence = document.sentences[target.sent_idx]
        below = {var: execute.removed_nodes(sentence, var) for var in target.nodes}
        roots = [
            var
            for var in target.nodes
            if below[var] and not any(var in below[o] for o in target.nodes if o != var)
        ]
        for var in roots:
            var = _carrier(sentence, var)
            removed = execute.removed_nodes(sentence, var)
            graph, report = graph_ops.apply_op(sentence.graph, "remove_subgraph", var)
            text, text_report = execute.delete_nodes(sentence, removed)
            item = _item(
                sentence,
                var,
                graph,
                report,
                text,
                {**text_report, "span": (0, 0), "old": ""},
                {"tool": "remove_subgraph", "node": var, "args": {}},
            )
            item["text_patch"] = None
            if report["ok"] and text_report["ok"] and text_report.get("unaligned"):
                item["report"]["notes"].append(
                    f"no words found for nodes {text_report['unaligned']}"
                )
            previews.append(item)
    if not previews:
        return [], "no_match", "remove_subgraph: no node of the request can be removed"
    return previews, "ready", "remove " + ", ".join(i["concept"] for i in previews)


def _negated_graph(graph, var):
    """The graph with the event negated: `:polarity -` and the modal strength that goes with it."""
    graph, report = graph_ops.set_attribute(graph, var, ":polarity", "-")
    if report["ok"]:
        parsed = graph_ops._decode(graph)
        strength = next(
            (t for s, r, t in parsed.triples if s == var and r == ":modal-strength"), None
        )
        if strength in NEGATIVE:
            graph, report = graph_ops.set_attribute(
                graph, var, ":modal-strength", NEGATIVE[strength]
            )
    return graph, report


def _negation_text(sentence, var, writer):
    """(text, report) for a negated event: the model rewrites only the event's words. The result is
    checked at once with the fast spaCy check (`verified`)."""
    if writer is None:
        return None, {"ok": False, "why": "no writer model is configured, so no text is proposed"}
    text, report = execute.rewrite_span(sentence, var, "negate", writer)
    if report["ok"]:
        report["verified"] = verify.negation_in_text(text, sentence.nodes[var])
    return (text if report["ok"] else None), report


def _negate(document, edit, writer):
    """Negate the events the prompt matched; without a match, the one event of a single named sentence."""
    nodes = [
        (t.sent_idx, var)
        for t in edit.targets
        if t.role == "direct"
        for var in t.nodes
        if ":aspect" in document.sentences[t.sent_idx].attrs.get(var, {})
    ]
    direct = [t for t in edit.targets if t.role == "direct"]
    if not nodes and len(direct) == 1:
        sentence = document.sentences[direct[0].sent_idx]
        events = [v for v in sentence.roots if ":aspect" in sentence.attrs.get(v, {})]
        nodes = [(sentence.idx, events[0])] if events else []
    if not nodes:
        return (
            [],
            "needs_arguments",
            "set_polarity needs the event to negate: name the sentence or the verb.",
        )
    previews = []
    for index, var in nodes:
        sentence = document.sentences[index]
        if sentence.attrs[var].get(":polarity") == "-":
            continue  # already negative: affirming is a different edit
        graph, report = _negated_graph(sentence.graph, var)
        text, text_report = _negation_text(sentence, var, writer)
        op = {"tool": "set_polarity", "node": var, "args": {"value": "-"}}
        item = _item(sentence, var, graph, report, text, text_report, op)
        item["verified"] = text_report.get("verified")
        previews.append(item)
    return previews, "ready" if previews else "no_match", "negate the event"


def _item(sentence, var, graph, report, text, text_report, op):
    """One preview entry. The text is proposed only when the graph change is valid and the words
    of the node were found in the sentence. `op` and `text_patches` are what /apply needs to make
    exactly this change: the operation on the graph and the words to replace in the text."""
    patched = report["ok"] and text_report["ok"]
    return {
        "index": sentence.idx,
        "sid": sentence.sid,
        "var": var,
        "concept": sentence.nodes.get(var, ""),
        "op": op,
        "before": {"graph": sentence.graph, "text": sentence.text},
        "after": {
            "graph": graph if report["ok"] else None,
            "text": text if patched else None,
        },
        "graph_diff": graph_diff(sentence.graph, graph) if report["ok"] else None,
        "text_patches": text_patches(sentence.text, text) if patched else [],
        "text_patch": (
            {
                "span": list(text_report.get("span") or text_report["window"]),
                "old": text_report["old"],
            }
            if patched
            else None
        ),
        "report": {
            "ok": report["ok"],
            "notes": report.get("notes", [])
            + ([text_report["why"]] if not text_report["ok"] else []),
        },
    }


def _operation_preview(document, operation, writer=None):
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
    node = operation.get("node")
    known = node in sentence.nodes
    text, notes, verified = None, report.get("notes", []), None
    if report["ok"] and operation.get("tool") == "remove_subgraph":
        text, text_report = execute.delete_nodes(sentence, execute.removed_nodes(sentence, node))
        text = text if text_report["ok"] else None
        notes = (
            notes
            + ([text_report["why"]] if not text_report["ok"] else [])
            + (
                [f"no words for nodes {text_report['unaligned']}"]
                if text_report.get("unaligned")
                else []
            )
        )
    elif report["ok"] and operation.get("tool") == "set_polarity" and known:
        graph, report = _negated_graph(sentence.graph, node)
        text, text_report = _negation_text(sentence, node, writer)
        verified = text_report.get("verified")
        notes = notes + ([text_report["why"]] if not text_report["ok"] else [])
    return {
        "operation": operation,
        "index": index,
        "sid": sentence.sid,
        "before": {"graph": sentence.graph, "text": sentence.text},
        "after": {"graph": graph if report["ok"] else None, "text": text},
        "graph_diff": graph_diff(sentence.graph, graph) if report["ok"] else None,
        "text_patches": text_patches(sentence.text, text) if text else [],
        "verified": verified,
        "report": {"ok": report["ok"], "notes": notes},
        "impact": impact(document, operation.get("tool", ""), [(index, node)] if known else []),
    }
