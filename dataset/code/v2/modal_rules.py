"""Flow C: modal strength of embedded events by rule X3 (deterministic).

    venv/bin/python dataset/code/v2/modal_rules.py [--apply]

An event (a node with :aspect) that is the :ARG1 of a modal predicate, the :purpose of an event, or
the :condition of an event gets the X3 value when its graph says full-affirmative:
  plan-01, intend-01, decide-01, expect-01 (:ARG1)      -> partial-affirmative
  want-01, hope-01, fear-01, allow-01 (:ARG1)           -> neutral-affirmative
  :purpose child                                         -> partial-affirmative
  :condition child                                       -> neutral-affirmative
With :polarity - on the event the negative counterpart is used (partial-/neutral-negative). Events
that are also asserted elsewhere are not touched (only full-affirmative is changed). Applied to the
expansion and v3; v3 changes get a line in v3_changes; document-level modal links follow (DL6).
"""

import json
import logging
import re
import shutil
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
D = Path(__file__).resolve().parents[2] / "data"
PARTIAL = {"plan-01", "intend-01", "decide-01", "expect-01"}
NEUTRAL = {"want-01", "hope-01", "fear-01", "allow-01"}
NEG = {"partial-affirmative": "partial-negative", "neutral-affirmative": "neutral-negative"}


def fix(graph):
    t = penman.decode(graph)
    inst = {v: c for v, _, c in t.instances()}
    attrs = {}
    for v, r, x in t.attributes():
        attrs.setdefault(v, {})[r] = str(x)
    target = {}
    for s, r, o in t.edges():
        if o not in attrs or ":aspect" not in attrs.get(o, {}):
            continue
        val = None
        if r == ":ARG1" and inst.get(s) in PARTIAL:
            val = "partial-affirmative"
        elif r == ":ARG1" and inst.get(s) in NEUTRAL:
            val = "neutral-affirmative"
        elif r == ":purpose":
            val = "partial-affirmative"
        elif r == ":condition":
            val = "neutral-affirmative"
        if val and attrs[o].get(":modal-strength") == "full-affirmative":
            if attrs[o].get(":polarity") == "-":
                val = NEG[val]
            target[o] = val
    if not target:
        return graph, {}
    tree = penman.parse(graph)

    def walk(node):
        var, branches = node
        for i, (r, x) in enumerate(branches):
            if r == ":modal-strength" and var in target:
                branches[i] = (r, target[var])
            elif isinstance(x, tuple):
                walk(x)
    walk(tree.node)
    return penman.format(tree, indent=INDENT), target


INDENT = -1


def main(apply):
    global INDENT
    total = {}
    for name, path, key in (("expansion", D / "v3/expansion/model_output/sentences.jsonl", "uid"),
                            ("v3", D / "v3/reviewed/sentences.jsonl", "sent_id")):
        INDENT = 4 if name == "v3" else -1
        rows = [json.loads(l) for l in open(path)]
        n_s = n_e = 0
        changed = {}
        for s in rows:
            if not s.get("graph") or s.get("excluded"):
                continue
            new, tg = fix(s["graph"])
            if tg:
                n_s += 1
                n_e += len(tg)
                changed[s[key]] = tg
                if apply:
                    s["graph"] = new
                    note = "X3 modal rule (flow C): " + ", ".join(f"{v}->{x}" for v, x in tg.items())
                    if name == "v3":
                        ch = s.get("v3_changes") or []
                        s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + [note]
                    else:
                        s["modal_rule"] = note
        print(f"{name}: {n_s} sentences, {n_e} events changed")
        total[name] = changed
        if apply:
            Path(path.parent / "history" / (path.stem + ".before_modal.jsonl")).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, path.parent / "history" / (path.stem + ".before_modal.jsonl"))
            with open(path, "w") as f:
                for s in rows:
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")
    if apply:
        json.dump(total, open(D / "v3/expansion/modal_rule_changes.json", "w"), indent=1)


if __name__ == "__main__":
    main("--apply" in sys.argv)
