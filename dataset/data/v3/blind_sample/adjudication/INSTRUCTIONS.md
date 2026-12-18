# Adjudicating the blind-sample judgments against OUR guidelines

A person (helped by Gemini) judged UMR sentence graphs and wrote notes. Some notes apply general
AMR/UMR habits that our guidelines do not follow. Your job: check every claim in each note against
`/Users/gerardo_obeid/Desktop/SEMPROJ/dataset/guidelines/OUR_GUIDELINES.md` (amendments v1.1-v1.4 at
the end override older text) and PropBank (`venv/bin/python dataset/code/v2/tools.py frames LEMMA`,
run from /Users/gerardo_obeid/Desktop/SEMPROJ). You do not know where each sentence comes from; do
not guess.

Known places where general habits differ from ours (check the rule each time):
- R13: discourse markers (so, however, instead, for instance, well) are omitted, not annotated.
- A-NOUNK: `umr-unknown` / `amr-unknown` are forbidden; a wh-word is a concrete concept.
- R10: participants the text does not express are not added.
- Rolesets: check that a frame "does not exist" before agreeing (earthquake-02 and run-09 exist).
- X3 / A5 / v1.4: modal strength and aspect rules; headers such as "Key Tip:" (check how the data
  writes them before calling it an error).

Input line: {item, text, graph, verdict, kinds, note}. Output (one JSON line per input, same order) to
the file named in your task:
{"item", "claims": [{"claim": "<short>", "valid": true/false, "rule": "<rule id or PropBank>", "why": "<short>"}],
 "adjusted_verdict": "correct" | "minor" | "major", "adjusted_kinds": [...same labels as the input kinds...],
 "fixed_graph": "<the graph with every VALID error fixed, or empty if nothing is valid>"}
Severity: "major" only if a valid error changes what the graph says (wrong frame/sense, a role on the
wrong participant, a missing clause or participant, wrong negation/number, attachment that changes the
meaning); "minor" for valid smaller errors; "correct" if no claim is valid. Any fixed_graph MUST pass
`venv/bin/python dataset/code/v2/tools.py checkfile FILE.jsonl` (lines {"id","text","graph"}); scratch
files only in /private/tmp/claude-501/s/107387257010/scratchpad/adj_NN/. Write only your output file.
