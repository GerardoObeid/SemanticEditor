"""The tool library: the basic operations an edit is made of. The router does NOT classify prompts
into "edit types"; it ranks these tools
by meaning (tool_select.py) and checks on the graph which nodes each tool can act on (`applies`).

level   node      acts on a node of one sentence graph        (executable: graph_ops.py)
        sentence  acts on one whole sentence (text-level or structure of one sentence)
        document  acts on several sentences / their order / the document as a whole
effect  graph     the sentence graph changes, text is regenerated from it
        text      the graph must stay IDENTICAL (tone, wording): the check is re-parse and compare
        doc       sentences added / removed / moved / joined
select  all      every sentence that mentions the matched entity/number (index postings)      best
the best-matching sentences   best_or_doc  best match, else the whole document
        doc      the whole document
composite  True = not a primitive: it expands into primitives later (planner), listed so the router
can still identify the intent
"""

import re
from dataclasses import dataclass
from typing import Callable

FRAME = re.compile(r"-\d\d$")
NUMERIC_ATTRS = (":quant", ":value", ":year", ":day", ":month", ":decade", ":century", ":time")


def _frame(s, v):
    return bool(FRAME.search(s.nodes.get(v, "")))


def _content(s, v):
    return s.nodes.get(v) not in (None, "name")


def _non_root(s, v):
    return _content(s, v) and s.pg is not None and v != s.pg.top


@dataclass(frozen=True)
class Tool:
    name: str
    level: str
    effect: str
    summary: str  # natural language: what it does (also what the LLM reads)
    params: tuple  # slots the planner must fill
    select: str = "best"
    applies: Callable = lambda s, v: True  # node-level: (Sentence, var) -> bool
    composite: bool = False
    executable: bool = False  # has an implementation in graph_ops.py


TOOLS = {
    t.name: t
    for t in [
        # ---- node-level, change the graph ----
        Tool(
            "add_subgraph",
            "node",
            "graph",
            "Attach new content (a modifier, detail, argument or clause) under an existing node.",
            ("parent", "role", "subgraph"),
            applies=_content,
            executable=True,
        ),
        Tool(
            "remove_subgraph",
            "node",
            "graph",
            "Delete a part of a sentence: a node with everything hanging below it.",
            ("node",),
            applies=_non_root,
            executable=True,
        ),
        Tool(
            "replace_subgraph",
            "node",
            "graph",
            "Replace a whole part of a sentence (a node and its subtree) by different content, keeping its role.",
            ("node", "subgraph"),
            applies=_non_root,
            executable=True,
        ),
        Tool(
            "change_frame",
            "node",
            "graph",
            "Change the event/relation of a node (the verb or predicate, e.g. kill -> murder) keeping its participants.",
            ("node", "frame"),
            select="all",
            applies=_frame,
            executable=True,
        ),
        Tool(
            "change_concept",
            "node",
            "graph",
            "Change what a thing is (a noun concept), e.g. dog -> cat, disease -> illness.",
            ("node", "concept"),
            select="all",
            applies=lambda s, v: _content(s, v) and not _frame(s, v),
            executable=True,
        ),
        Tool(
            "change_name",
            "node",
            "graph",
            "Rename a named entity (person, place, organisation).",
            ("node", "name"),
            select="all",
            applies=lambda s, v: v in s.names,
            executable=True,
        ),
        Tool(
            "set_quantity",
            "node",
            "graph",
            "Change a number, amount, date or measure.",
            ("node", "value"),
            select="all",
            applies=lambda s, v: any(a in s.attrs.get(v, {}) for a in NUMERIC_ATTRS),
            executable=True,
        ),
        Tool(
            "set_polarity",
            "node",
            "graph",
            "Negate an event or state, or make a negated one affirmative.",
            ("node", "polarity"),
            applies=_frame,
            executable=True,
        ),
        Tool(
            "set_aspect",
            "node",
            "graph",
            "Change when/how an event happens: past or future, completed, ongoing, habitual, state.",
            ("node", "aspect"),
            select="best_or_doc",
            applies=_frame,
            executable=True,
        ),
        Tool(
            "set_modality",
            "node",
            "graph",
            "Change how certain the text is about an event: fact, probable, possible, hedged, denied.",
            ("node", "strength"),
            applies=_frame,
        ),
        Tool(
            "set_person_number",
            "node",
            "graph",
            "Change grammatical person or number of a participant: I/you/he/they, singular/plural.",
            ("node", "person", "number"),
            select="best_or_doc",
            applies=lambda s, v: any(
                a in s.attrs.get(v, {}) for a in (":refer-person", ":refer-number")
            ),
            executable=True,
        ),
        Tool(
            "change_role",
            "node",
            "graph",
            "Change which role a participant plays (who does what to whom), including swapping subject and object or active/passive.",
            ("child", "new_role"),
            applies=_non_root,
            executable=True,
        ),
        # ---- sentence-level ----
        Tool(
            "restyle_text",
            "sentence",
            "text",
            "Change tone, register or wording (formal, casual, friendly, simpler, polished) WITHOUT changing the meaning.",
            ("style",),
            select="best_or_doc",
        ),
        Tool(
            "reframe_focus",
            "sentence",
            "text",
            "Change emphasis: what is stressed, comes first, or stands out, WITHOUT changing the facts.",
            ("focus",),
        ),
        Tool(
            "split_sentence",
            "sentence",
            "doc",
            "Break one long sentence into two or more.",
            ("sentence",),
        ),
        # ---- document-level ----
        Tool(
            "insert_sentence",
            "document",
            "doc",
            "Write a new sentence at a given place in the document.",
            ("anchor", "content"),
        ),
        Tool(
            "delete_sentence",
            "document",
            "doc",
            "Remove a whole sentence from the document.",
            ("sentence",),
        ),
        Tool(
            "merge_sentences",
            "document",
            "doc",
            "Join two or more sentences into one.",
            ("sentences",),
        ),
        Tool(
            "reorder_sentences",
            "document",
            "doc",
            "Move sentences or parts of the text to a different position.",
            ("order",),
        ),
        Tool(
            "resize_document",
            "document",
            "doc",
            "Make the whole text shorter (summarise) or longer (elaborate).",
            ("direction", "target"),
            select="best_or_doc",
            composite=True,
        ),
        Tool(
            "assert_claim",
            "document",
            "graph",
            "The user states what should be true; find the sentences that say otherwise or nothing and bring them in line.",
            ("claim",),
            composite=True,
        ),
        Tool(
            "clarify", "document", "doc", "No identifiable change: ask the user what they want.", ()
        ),
    ]
}


# ---------------------------------------------------------------- the rest of the pipeline:
# supporting tools and the chains an edit is made of
@dataclass(frozen=True)
class Step:
    """A supporting tool (not what the user asks for, but what an edit needs): `stage` in LOCATE,
    PLAN, CREATE, LINK, VERIFY, COMMIT."""

    name: str
    stage: str
    summary: str
    takes: str
    gives: str
    status: str  # built | partial | planned
    where: str = ""


STEPS = {
    t.name: t
    for t in [
        # LOCATE: which part of the document is involved
        Step(
            "ground_prompt",
            "LOCATE",
            "Read the prompt for entities, frames, dates, facts, old/new values, new material.",
            "prompt + document",
            "groundings, novel words",
            "built",
            "ground.py",
        ),
        Step(
            "find_sentences",
            "LOCATE",
            "Rank the sentences the request is about (graph evidence + similarity).",
            "groundings + document",
            "sentences with scores and matched nodes",
            "built",
            "router.score_sentences",
        ),
        Step(
            "follow_links",
            "LOCATE",
            "From the targets, reach the sentences linked by coreference / temporal / modal links.",
            "targets + links",
            "linked sentences",
            "partial",
            "doc_graph.py (needs document-level links)",
        ),
        Step(
            "find_anchor",
            "LOCATE",
            "Where does new text go: after which sentence, in which section.",
            "prompt + document",
            "anchor position",
            "partial",
            "router.positional_targets (only explicit positions)",
        ),
        # PLAN: which tools, with which arguments
        Step(
            "select_tools",
            "PLAN",
            "Choose the edit tool(s) the request calls for; split compound requests.",
            "prompt",
            "tool names + confidence",
            "built",
            "tool_select.py, router.py",
        ),
        Step(
            "fill_params",
            "PLAN",
            "Fill the tool's arguments: which node, the old/new value, what new content to bring.",
            "tool + sites + prompt",
            "arguments",
            "planned",
            "planner (small LLM), old/new already in ground.py",
        ),
        # CREATE: new material, sentence first and then graph
        Step(
            "draft_content",
            "CREATE",
            "Turn what the user wants to add (their words, notes, or an elaboration) into the sentence(s) to write.",
            "request + context sentences",
            "new sentence text",
            "planned",
            "light LLM",
        ),
        Step(
            "parse_text",
            "CREATE",
            "Parse new or regenerated text into a sentence graph.",
            "sentence text",
            "sentence graph",
            "built",
            "pipeline/ (python -m pipeline.run, Qwen parser)",
        ),
        Step(
            "align_nodes",
            "CREATE",
            "Align each graph node to the words that realize it (UMR alignment: `node: first-last` over the sentence's words, 0-0 for abstract nodes). Sparse: ~80% of nodes, 93% single words, ~55% of the words.",
            "sentence text + graph",
            "node -> word span",
            "planned",
            "UMR gold has it for 468 sentences (umr_data, 1.5%); our graphs and the parser have none: needs an aligner, measurable on those 468",
        ),
        Step(
            "rewrite_span",
            "CREATE",
            "Rewrite ONLY the words aligned to the changed nodes and keep every other word verbatim (falls back to write_sentence when the node has no words).",
            "edited graph + spans + text",
            "patched sentence text",
            "planned",
            "light LLM; needs align_nodes",
        ),
        Step(
            "write_sentence",
            "CREATE",
            "Regenerate the text of an edited graph, constrained to it and to its neighbours.",
            "edited graph + neighbours",
            "sentence text",
            "planned",
            "light LLM",
        ),
        # LINK: tune the new graph against the rest of the document
        Step(
            "align_entities",
            "LINK",
            "Reuse the document's existing entities in the new graph (same names, coreference) instead of duplicating them.",
            "new graph + document graphs",
            "graph with shared entities + coref links",
            "planned",
            "needs entity index (index.entities) + coref",
        ),
        Step(
            "rename_variables",
            "LINK",
            "Rename the new graph's variables so they do not clash with the document's.",
            "new graph + document",
            "graph",
            "built",
            "graph_ops.add_subgraph",
        ),
        Step(
            "set_doc_links",
            "LINK",
            "Add temporal / modal / coreference links between the new sentence and the others.",
            "new graph + document",
            "links",
            "planned",
            "needs the link predictor",
        ),
        Step(
            "check_redundancy",
            "LINK",
            "Is the information to add already in the document?",
            "new facts + fact index",
            "present / absent",
            "partial",
            "index.facts (frame + participants match)",
        ),
        Step(
            "check_conflict",
            "LINK",
            "Does the new content contradict an existing fact?",
            "new facts + fact index",
            "conflicting sentences",
            "planned",
            "index.facts + polarity/values",
        ),
        # VERIFY
        Step(
            "check_structure",
            "VERIFY",
            "The sentence graph follows our structure contract.",
            "graph",
            "pass / errors",
            "partial",
            "dataset/code/gate/check.py (not wired in)",
        ),
        Step(
            "check_preserved",
            "VERIFY",
            "Every sentence that had to stay is unchanged (text and graph).",
            "document before/after + preserve set",
            "pass / changed ids",
            "planned",
            "trivial given stable ids",
        ),
        Step(
            "check_realization",
            "VERIFY",
            "The new text says what the edited graph says: re-parse and compare (Smatch).",
            "new text + edited graph",
            "score",
            "planned",
            "parser + smatch (parser is ~0.5 Smatch: calibrate)",
        ),
        # COMMIT
        Step(
            "update_index",
            "COMMIT",
            "Add / remove / replace a sentence in the index (frames, entities, dates, facts, embedding, vocabulary).",
            "sentence change",
            "updated index",
            "planned",
            "index.py is built once today",
        ),
        Step(
            "commit_state",
            "COMMIT",
            "New document version with stable sentence ids and history.",
            "edit result",
            "versioned document",
            "planned",
            "",
        ),
        Step(
            "undo",
            "COMMIT",
            "Return to the previous version.",
            "version",
            "document",
            "planned",
            "",
        ),
    ]
}

# the tool is ranked first: grounding drops that tool's operation words
LOCATE_PLAN = [
    "select_tools",
    "ground_prompt",
    "find_sentences",
    "follow_links",
    "fill_params",
]
VERIFY_COMMIT = ["check_structure", "check_preserved", "update_index", "commit_state"]
CHAINS = {
    "graph_edit": LOCATE_PLAN
    + ["align_nodes", "<tool>", "rewrite_span", "parse_text", "check_realization"]
    # change an existing sentence through its graph; only the edited node's words are rewritten
    + VERIFY_COMMIT,
    "text_only": [
        "select_tools",
        "ground_prompt",
        "find_sentences",
        "write_sentence",
        "parse_text",
        "check_realization",
    ]
    + ["check_preserved", "commit_state"],  # tone / emphasis: the graph must come back identical
    "remove": LOCATE_PLAN
    + ["<tool>", "check_structure", "check_preserved", "update_index", "commit_state"],
    "insert": [
        "select_tools",
        "ground_prompt",
        "find_sentences",
        "find_anchor",
        "fill_params",
        "check_redundancy",
        "check_conflict",
        "draft_content",
        "parse_text",
        "align_nodes",
        "align_entities",
        "rename_variables",
        "set_doc_links",
        "check_structure",
        "check_preserved",
        "update_index",
        "commit_state",
    ],  # new sentence, then its graph, then tuned with the others
    "restructure": LOCATE_PLAN + ["<tool>", "check_preserved", "update_index", "commit_state"],
    "claim": [
        "select_tools",
        "ground_prompt",
        "find_sentences",
        "follow_links",
        "check_conflict",
        "fill_params",
        "<primitive tools>",
        "write_sentence",
        "parse_text",
        "check_realization",
    ]
    + VERIFY_COMMIT,
    "ask": ["select_tools", "ground_prompt"],
}
CHAIN_OF = {
    "add_subgraph": "graph_edit",
    "replace_subgraph": "graph_edit",
    "change_frame": "graph_edit",
    "change_concept": "graph_edit",
    "change_name": "graph_edit",
    "set_quantity": "graph_edit",
    "set_polarity": "graph_edit",
    "set_aspect": "graph_edit",
    "set_modality": "graph_edit",
    "set_person_number": "graph_edit",
    "change_role": "graph_edit",
    "remove_subgraph": "remove",
    "delete_sentence": "remove",
    "restyle_text": "text_only",
    "reframe_focus": "text_only",
    "insert_sentence": "insert",
    "resize_document": "insert",
    "split_sentence": "graph_edit",
    "merge_sentences": "graph_edit",
    "reorder_sentences": "restructure",
    "assert_claim": "claim",
    "clarify": "ask",
}


def chain_for(tool_name):
    """The ordered tool calls an edit with this tool is made of (the '<tool>' slot is the edit tool
    itself)."""
    return [tool_name if s == "<tool>" else s for s in CHAINS[CHAIN_OF[tool_name]]]


def steps_markdown():
    rows = [
        "| stage | tool | what it does | takes -> gives | status | where |",
        "|---|---|---|---|---|---|",
    ]
    for s in STEPS.values():
        rows.append(
            f"| {s.stage} | `{s.name}` | {s.summary} | {s.takes} -> {s.gives} | {s.status} | {s.where} |"
        )
    return "\n".join(rows)


def chains_markdown():
    rows = ["| edit tool(s) | chain |", "|---|---|"]
    by = {}
    for t, c in CHAIN_OF.items():
        by.setdefault(c, []).append(t)
    for c, ts in by.items():
        rows.append(
            f"| {', '.join('`' + t + '`' for t in ts)} | "
            + " -> ".join(f"`{x}`" for x in CHAINS[c])
            + " |"
        )
    return "\n".join(rows)


def applicable_nodes(sentence, tool_name, among=None):
    """Variables of the sentence where the node-level tool can act. `among` restricts to some
    variables. Sentence/document tools: [] (no node)."""
    t = TOOLS[tool_name]
    if t.level != "node":
        return []
    return [
        v
        for v in (among if among is not None else sentence.nodes)
        if v in sentence.nodes and t.applies(sentence, v)
    ]


def tools_at(sentence, var):
    """Every node-level tool that can act on this node: what the graph allows, independent of any
    prompt."""
    return [n for n, t in TOOLS.items() if t.level == "node" and t.applies(sentence, var)]


def markdown_table():
    rows = [
        "| tool | level | effect | what it does | applies to | select | status |",
        "|---|---|---|---|---|---|---|",
    ]
    app = {
        "add_subgraph": "any concept node",
        "remove_subgraph": "non-root node",
        "replace_subgraph": "non-root node",
        "change_frame": "frame nodes (`-01`)",
        "change_concept": "non-frame concepts",
        "change_name": "nodes with `:name`",
        "set_quantity": "nodes with `:quant`/`:value`/date attrs",
        "set_polarity": "frame nodes",
        "set_aspect": "frame nodes",
        "set_modality": "frame nodes",
        "set_person_number": "nodes with `:refer-person`/`:refer-number`",
        "change_role": "non-root node (its incoming edge)",
    }
    for t in TOOLS.values():
        status = (
            "executable (graph_ops)"
            if t.executable
            else ("composite" if t.composite else "planned")
        )
        rows.append(
            f"| `{t.name}` | {t.level} | {t.effect} | {t.summary} | {app.get(t.name, '-')} | {t.select} | {status} |"
        )
    return "\n".join(rows)


if __name__ == "__main__":
    print(markdown_table())
    print()
    print(steps_markdown())
    print()
    print(chains_markdown())
