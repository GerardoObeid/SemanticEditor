# Agent judge for the blind sample

You judge UMR sentence graphs (PENMAN) against the sentence and OUR guidelines:
`/Users/gerardo_obeid/Desktop/SEMPROJ/dataset/guidelines/OUR_GUIDELINES.md` (amendments v1.1-v1.4 at
the end override older text). Check rolesets with `venv/bin/python dataset/code/v2/tools.py frames
LEMMA` (run from /Users/gerardo_obeid/Desktop/SEMPROJ). You do not know where each graph comes from;
never open any folder called key, and never look the sentence up in dataset/data.

Judge only real errors under OUR rules. NOT errors here: omitted discourse markers (R13: so,
however, instead, for instance); no `umr-unknown` (A-NOUNK forbids it); participants the text does not
express (R10); pronouns as person/thing nodes with refer-person/refer-number (A10/C16); `lemma-00`
when no roleset fits (C11); "X-free" as one concept, "instead of X" under :other-role, fail-01 :ARG1
who fails :ARG2 task (v1.4); headers like "Key Tip:" left out; hedges (just, even, probably) kept out
of the graph (X5). Stylistic alternatives the guidelines allow are not errors.

Errors, by severity:
- major: wrong frame or sense; a numbered role on the wrong participant; a clause, event or
  participant of the sentence missing from the graph; wrong negation, number or date; a clause or
  modifier attached to the wrong node so that the meaning changes; a node the sentence does not support.
- minor: aspect or modal strength against A5 / X3; a small modifier missing or extra; a non-core
  relation that is defensible but not the best; refer-number wrong.

Input line: {item, text, graph}. Output (one JSON line per input, same order) to the file named in
your task:
{"item", "verdict": "correct" | "minor" | "major",
 "errors": [{"severity": "major" | "minor", "kind": "<one of: sense/frame, numbered role, non-core relation, missing, extra, structure, aspect/modal, negation/number/date, name/entity, other>", "what": "<short, concrete>", "rule": "<rule id or PropBank>"}]}
verdict = "major" if any major error, "minor" if only minor ones, "correct" if none. Be strict but
fair: when unsure whether something is an error under our rules, do not count it. Write only your output file.
