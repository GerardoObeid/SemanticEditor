"""Release graph -> our conventions (only what is documented and testable today).

What is converted (the same two rewrites as training/umr_training/metrics.prepare(release=True)):
  - `:wiki` triples are dropped (we never write :wiki);
  - `:poss` is the relation of our guidelines; the release writes `:possessor`, and `to_ours` maps it back.
What is NOT converted, on purpose, because the release and our data disagree in ways that need a
decision, not a regex: :actor/:theme vs :ARGn, say-91 with :quote, `document-creation-time`,
`:modal-strength` placement. The comparison reports these as a convention gap (experiment 08).
"""

import re

WIKI = re.compile(r"\s*:wiki\s+(?:\"[^\"]*\"|-|\S+)")
POSSESSOR = re.compile(r"(?<=\s):possessor(?=[\s)])")


def to_ours(graph):
    graph = WIKI.sub("", graph)
    return POSSESSOR.sub(":poss", graph)
