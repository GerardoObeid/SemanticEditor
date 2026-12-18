"""Phase 0 of v2: the deterministic changes of guidelines v1.1. No model.

    venv/bin/python dataset/code/v2/renames.py IN.jsonl OUT.jsonl

For each row ("text", "graph"): `:poss` -> `:possessor`; `nationality` -> `country`; `city` ->
`human-settlement`; `:refer-number singular` removed from common nouns; lower-case articles
removed from names; a name word that differs from the text only by accents takes the text's
spelling; abstract predicates with a known right name are renamed (`have-org-role-91` ->
`have-org-role-92`, `have-rel-role-91` -> `have-rel-role-92`, `have-role-92` -> `have-role-91`).
Variables are not renamed. Each row gets "phase0" (the list of changes); a change log is written
next to OUT as OUT.phase0.tsv. Rows whose graph does not decode are copied unchanged.
"""

import json
import re
import sys
import unicodedata

import penman

ABSTRACT_RENAME = {
    "have-org-role-91": "have-org-role-92",
    "have-rel-role-91": "have-rel-role-92",
    "have-role-92": "have-role-91",
}
TYPE_RENAME = {"nationality": "country", "city": "human-settlement"}
GENERIC = {"person", "thing"}


def plain(s):
    return "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")


def edit_tree(node, text_words, log):
    var, branches = node
    concept = next((t for r, t in branches if r == "/"), None)
    new = []
    for role, target in branches:
        if role == "/" and target in TYPE_RENAME:
            log.append(f"type:{target}->{TYPE_RENAME[target]}")
            target = TYPE_RENAME[target]
        elif role == "/" and target in ABSTRACT_RENAME:
            log.append(f"abstract:{target}->{ABSTRACT_RENAME[target]}")
            target = ABSTRACT_RENAME[target]
        if role == ":poss":
            role = ":possessor"
            log.append("role:poss->possessor")
        if role == ":refer-number" and target == "singular" and concept not in GENERIC:
            log.append(f"singular_removed:{concept}")
            continue
        if concept == "name" and role.startswith(":op") and isinstance(target, str):
            w = target.strip('"')
            if w in {"the", "a", "an"}:
                log.append(f"name_article_removed:{w}")
                continue
            if w and w not in text_words:
                cands = [t for t in text_words if plain(t) == w and t != w]
                if len(set(cands)) == 1:
                    log.append(f"name_accent:{w}->{cands[0]}")
                    target = f'"{cands[0]}"'
        if isinstance(target, tuple):
            target = edit_tree(target, text_words, log)
        new.append((role, target))
    if concept == "name":
        k = 0
        for i, (role, target) in enumerate(new):
            if role.startswith(":op"):
                k += 1
                new[i] = (f":op{k}", target)
    return (var, new)


def run(graph, text):
    log = []
    try:
        tree = penman.parse(graph)
    except Exception:
        return graph, ["parse_error"]
    words = set(re.findall(r"[\w'.-]+", text))
    tree.node = edit_tree(tree.node, words, log)
    if not log:
        return graph, []
    return penman.format(tree, indent=4), log


def main(inp, out):
    rows = [json.loads(line) for line in open(inp)]
    changed = 0
    with open(out, "w") as f, open(out + ".phase0.tsv", "w") as t:
        t.write("sent_id\tchange\n")
        for r in rows:
            if r.get("graph"):
                r["graph"], log = run(r["graph"], r.get("text", ""))
                r["phase0"] = log
                changed += bool(log)
                for x in log:
                    t.write(f"{r.get('sent_id', r.get('uid'))}\t{x}\n")
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{changed} of {len(rows)} graphs changed -> {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
