"""Concordance sheets: every occurrence of each ambiguous lemma (2+ PropBank rolesets) in the expansion,
one line each, so a reviewer sees all uses of a word together and spots the wrong sense or roles.

    venv/bin/python dataset/code/v2/sense_concordance.py [LINES_PER_PART]

Line: `ID | concept | ... left [WORD] right ... | ARG0: filler words (concept) | ARG1: ...`
ID = uid#var. A sheet per lemma lists its rolesets with their roles first. Lemmas are packed whole
into parts of about LINES_PER_PART lines: dataset/data/v3/expansion/work/senses/part_NN.txt. Index:
senses/index.json {id: {uid, var, concept}}.
"""

import json
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
ROOT = Path(__file__).resolve().parents[3]
MO = ROOT / "dataset/data/v3/expansion/model_output"
OUT = ROOT / "dataset/data/v3/expansion/work/senses"
MONO = "--mono" in sys.argv  # single-roleset lemmas, only nodes with numbered roles (role review)
if MONO:
    OUT = ROOT / "dataset/data/v3/expansion/work/roles_mono"
FR = defaultdict(list)
for line in open(ROOT / "propbank/data/frames.jsonl"):
    r = json.loads(line)
    FR[r["lemma"]].append(r)


def words(toks, a):
    return " ".join(toks[a[0] - 1:a[1]]) if a and a[0] > 0 and a[1] <= len(toks) else ""


def main(per=600):
    lines = defaultdict(list)
    index = {}
    for l in open(MO / "sentences.jsonl"):
        s = json.loads(l)
        if not s["graph"]:
            continue
        toks, al = s["words"], s.get("alignment") or {}
        g = penman.decode(s["graph"])
        inst = {v: c for v, _, c in g.instances()}
        args = defaultdict(list)
        for src, role, tgt in g.edges():
            if re.fullmatch(r":ARG\d", role):
                args[src].append((role, tgt))
        for v, c in inst.items():
            m = re.fullmatch(r"(.+)-(\d{2,3})", str(c))
            if not m or m.group(2) in ("91", "92", "00") or (len(FR.get(m.group(1), [])) != 1 if MONO else len(FR.get(m.group(1), [])) < 2) or (MONO and not args[v]):
                continue
            a = al.get(v)
            if a and a[0] > 0:
                lo, hi = max(0, a[0] - 9), min(len(toks), a[1] + 8)
                snip = " ".join(toks[lo:a[0] - 1]) + " [" + words(toks, a) + "] " + " ".join(toks[a[1]:hi])
            else:
                snip = " ".join(toks[:18]) + " [?]"
            fill = " | ".join(f"{r[1:]}={t}: {words(toks, al.get(t)) or '-'} ({inst.get(t)})" for r, t in sorted(args[v]))
            iid = f"{s['uid']}#{v}"
            index[iid] = {"uid": s["uid"], "var": v, "concept": c}
            lines[m.group(1)].append((c, f"{iid} | {c} | {snip.strip()} | {fill}"))
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("part_*.txt"):
        f.unlink()
    part, buf, n_lines = 0, [], 0
    for lem in sorted(lines, key=lambda k: -len(lines[k])):
        sheet = [f"=== {lem} ({len(lines[lem])} occurrences)"]
        for r in FR[lem]:
            roles = "; ".join(f"{k}: {d}" for k, d in r["roles_detail"].items())
            sheet.append(f"  {r['frame_id']} ({r['name']}): {roles}")
        sheet += [ln for _, ln in sorted(lines[lem])]
        buf += sheet
        n_lines += len(lines[lem])
        if n_lines >= per:
            (OUT / f"part_{part:02d}.txt").write_text("\n".join(buf) + "\n")
            part, buf, n_lines = part + 1, [], 0
    if buf:
        (OUT / f"part_{part:02d}.txt").write_text("\n".join(buf) + "\n")
        part += 1
    json.dump(index, open(OUT / "index.json", "w"))
    print(f"{len(lines)} ambiguous lemmas, {len(index)} occurrences, {part} parts")


if __name__ == "__main__":
    nums = [a for a in sys.argv[1:] if a.isdigit()]
    main(int(nums[0]) if nums else 600)
