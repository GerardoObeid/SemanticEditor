"""Rewrite our export (export_umr.py) so the UFAL validator can read it: drop the two header comment
lines, keep one empty line between blocks, and end every sentence with two empty lines. Layout changes,
plus the relation :poss written as :possessor (what the validator and the release data use; the official
guidelines text says :poss).

    venv/bin/python -m evaluation.shared_task.to_public_layout in.umr out.umr
"""

import re
import sys


def convert(text):
    sentences = re.split(r"(?m)^#{80}\n", text)[1:]
    out = []
    for s in sentences:
        blocks = [b.strip("\n") for b in re.split(r"\n\s*\n", s.strip("\n")) if b.strip()]
        out.append("#" * 80 + "\n" + "\n\n".join(blocks) + "\n\n\n")
    return re.sub(r"(?<=\s):poss(?=\s)", ":possessor", "".join(out))


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        converted = convert(f.read())
    with open(sys.argv[2], "w") as f:
        f.write(converted)
