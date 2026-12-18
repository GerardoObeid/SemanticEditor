"""Preview an edit on one of our documents without applying it: the sentences and nodes the prompt
touches and, for a name or number change, the edited graph and text next to the original.

    venv/bin/python -m graph_editing.cli.preview "Replace Mousepox with smallpox" --doc d0025
    venv/bin/python -m graph_editing.cli.preview "change 16 to 18" --doc d0036 --json

The document is read from our dataset: final graphs, document-level links and word alignments.
"""

import argparse
import json
import os
import sys

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from graph_editing.graph import dataset
from graph_editing.preview import preview
from graph_editing.routing.entities import prompt_entities
from graph_editing.routing.index import GraphIndex


def show(result):
    print(f"\ndoc {result['doc_id']}  prompt: {result['prompt']!r}  (links: {result['has_links']})")
    for edit in result["edits"]:
        print(f"\n  TOOL {edit['tool']}  confidence {edit['confidence']}")
        roles = {}
        for target in edit["targets"]:
            roles.setdefault(target["role"], []).append(target["index"] + 1)
        print("  sentences:", ", ".join(f"{role} {ids}" for role, ids in roles.items()))
        print(f"  preview: {edit['preview_status']}  {edit['preview_note']}")
        for item in edit["previews"]:
            print(f"\n    {item['sid']}  node {item['var']} ({item['concept']})")
            print("      before:", item["before"]["text"])
            after = item["after"]["text"]
            print(
                "      after: ",
                after if after else "(text not proposed) " + "; ".join(item["report"]["notes"]),
            )
    print("\nnothing was applied.")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("prompt")
    parser.add_argument("--doc", required=True, help="document id, e.g. d0025")
    parser.add_argument("--json", action="store_true")
    parser.add_argument(
        "--no-entities", action="store_true", help="read the prompt with spaCy only (no GLiNER)"
    )
    args = parser.parse_args()
    try:
        document = dataset.load_document(args.doc)
    except KeyError as error:
        sys.exit(error.args[0])
    index = GraphIndex([document], cache=False)
    index.retrieval = "hybrid"
    index.dense_ready()
    entities = None if args.no_entities else prompt_entities
    result = preview(document, args.prompt, index, entities=entities)
    print(json.dumps(result, ensure_ascii=False, indent=1)) if args.json else show(result)


if __name__ == "__main__":
    main()
