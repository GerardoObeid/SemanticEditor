"""Rewrite our export (export_umr.py) so the UFAL validator can read it: drop the two header comment
lines, keep one empty line between blocks,
and end every sentence with two empty lines. Layout changes, plus the relation :poss written as
:possessor (what the validator and the release data use).
usage: python3 to_public_layout.py in.umr out.umr"""

import sys, re

text = open(sys.argv[1]).read()
sents = re.split(r"(?m)^#{80}\n", text)[1:]
out = []
for s in sents:
    blocks = [b.strip("\n") for b in re.split(r"\n\s*\n", s.strip("\n")) if b.strip()]
    out.append("#" * 80 + "\n" + "\n\n".join(blocks) + "\n\n\n")
res = re.sub(
    r"(?<=\s):poss(?=\s)", ":possessor", "".join(out)
)  # official guidelines say :poss, the validator and release data use :possessor
open(sys.argv[2], "w").write(res)
