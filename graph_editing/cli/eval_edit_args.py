"""Does the editor read the right old and new value from a prompt, and find the right nodes?

Rename and number-change prompts are generated from OUR documents, so the truth is exact (no labels
written by hand): the old name or number is one that a node of the document really has, the new one
is a made-up value that the document does not contain, and the nodes to change are every node of the
document that carries the old value.

    venv/bin/python -m graph_editing.cli.eval_edit_args [--per-doc 4] [--limit 60] [--no-entities]

GLiNER entity spans of the prompt are a second reader of the old and new names (--no-entities: spaCy only).
Reports, for rename and for number prompts: the tool chosen, how many nodes of the truth were found
(recall) and how many of the found nodes were right (precision), and how often the new value written
in the edited graph is the requested one.
"""

import argparse
import os
import random
import re

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.graph import dataset, span_edit
from graph_editing.preview import preview
from graph_editing.routing.index import GraphIndex

NEW_NAMES = [
    "Anna Reyes",
    "Nova",
    "Canada",
    "Beacon Labs",
    "Marcus Lee",
    "Helsinki",
    "Orion",
    "Maria",
    "Quantum Dynamics",
    "Lisbon",
    "Tomas",
    "Redwood",
]
RENAME = [
    "Replace {old} with {new}",
    "Change {old} to {new}",
    "Rename {old} to {new}",
    "{old} should be called {new}",
    "It should say {new}, not {old}",
    "Use {new} instead of {old}",
    "Swap {old} for {new}",
    "Everywhere it says {old}, write {new}",
]
NUMBER = [
    "Change {old} to {new}",
    "Replace {old} with {new}",
    "{old} should be {new}",
    "It should be {new}, not {old}",
    "Use {new} instead of {old}",
]


def name_nodes(document):
    """{name: {(sid, var)}} for every :name node of the document."""
    found = {}
    for sentence in document.sentences:
        for var in sentence.names:
            found.setdefault(sentence.names[var], set()).add((sentence.sid, var))
    return found


def number_nodes(document):
    """{number: {(sid, var, attribute)}} for every plain :quant / :value of the document."""
    found = {}
    for sentence in document.sentences:
        for var, attributes in sentence.attrs.items():
            for attribute in (":quant", ":value"):
                value = attributes.get(attribute, "")
                if re.fullmatch(r"\d{2,4}", value):
                    found.setdefault(value, set()).add((sentence.sid, var, attribute))
    return found


def make_tasks(document, rng, per_doc):
    text = " ".join(s.text.lower() for s in document.sentences)
    tasks = []
    names = [n for n in name_nodes(document) if " " not in n or len(n.split()) <= 3]
    rng.shuffle(names)
    for i, old in enumerate(names[:per_doc]):
        new = rng.choice([n for n in NEW_NAMES if n.lower() not in text])
        template = RENAME[(len(tasks) + i) % len(RENAME)]
        tasks.append(("rename", template.format(old=old, new=new), old, new))
    numbers = list(number_nodes(document))
    rng.shuffle(numbers)
    for i, old in enumerate(numbers[: max(1, per_doc // 2)]):
        new = str(rng.choice([n for n in range(2, 999) if str(n) != old and str(n) not in text]))
        template = NUMBER[(len(tasks) + i) % len(NUMBER)]
        tasks.append(("number", template.format(old=old, new=new), old, new))
    return tasks


def graph_value(item, kind):
    """The value the edited graph of a preview item carries on its node."""
    sentence_graph = item["after"]["graph"] or ""
    if kind == "rename":
        names = span_edit.node_text(sentence_graph, item["var"])
        return names
    return None


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--per-doc", type=int, default=4, help="rename prompts per document (numbers: half)"
    )
    parser.add_argument("--limit", type=int, default=0, help="only the first N documents")
    parser.add_argument(
        "--no-entities", action="store_true", help="read the prompt with spaCy only"
    )
    parser.add_argument("--show", type=int, default=8, help="how many failures to print")
    args = parser.parse_args()
    entities = None
    if not args.no_entities:
        from graph_editing.routing.entities import prompt_entities as entities
    rng = random.Random(0)
    stats = {
        kind: dict(n=0, tool=0, found=0, truth=0, right=0, proposed=0, new_ok=0, text=0)
        for kind in ("rename", "number")
    }
    failures = []
    for doc_id in dataset.document_ids()[: args.limit or None]:
        document = dataset.load_document(doc_id)
        index = GraphIndex([document], cache=False)
        index.retrieval = "hybrid"
        index.dense_ready()
        truth_names, truth_numbers = name_nodes(document), number_nodes(document)
        for kind, prompt, old, new in make_tasks(document, rng, args.per_doc):
            result = preview(document, prompt, index, entities=entities)
            edit = result["edits"][0]
            expected_tool = "change_name" if kind == "rename" else "set_quantity"
            truth = (
                truth_names[old] if kind == "rename" else {(a, b) for a, b, _ in truth_numbers[old]}
            )
            got = {(p["sid"], p["var"]) for p in edit["previews"]}
            s = stats[kind]
            s["n"] += 1
            s["tool"] += edit["tool"] == expected_tool
            s["truth"] += len(truth)
            s["found"] += len(got)
            s["right"] += len(got & truth)
            s["proposed"] += bool(got)
            for p in edit["previews"]:
                graph = p["after"]["graph"] or ""
                ok = (
                    span_edit.node_text(graph, p["var"]) == new
                    if kind == "rename"
                    else re.search(rf":(quant|value) {new}\b", graph) is not None
                )
                s["new_ok"] += ok
                s["text"] += p["after"]["text"] is not None
            if got != truth and len(failures) < 400:
                failures.append(
                    (
                        kind,
                        prompt,
                        edit["tool"],
                        edit["preview_status"],
                        len(truth),
                        len(got & truth),
                        len(got),
                    )
                )
    for kind, s in stats.items():
        if not s["n"]:
            continue
        recall = s["right"] / max(s["truth"], 1)
        precision = s["right"] / max(s["found"], 1)
        print(
            f"{kind:7} prompts {s['n']:3} | tool ok {s['tool'] / s['n']:.2f} | nodes recall {recall:.2f} "
            f"precision {precision:.2f} | any preview {s['proposed'] / s['n']:.2f} | "
            f"new value correct {s['new_ok'] / max(s['found'], 1):.2f} | text proposed {s['text'] / max(s['found'], 1):.2f}"
        )
    print(f"\nfirst failures (kind, prompt, tool, status, truth nodes, found right, found):")
    for row in failures[: args.show]:
        print("  ", row)


if __name__ == "__main__":
    main()
