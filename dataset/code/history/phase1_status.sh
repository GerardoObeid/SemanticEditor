#!/bin/bash
# Progress of Phase 1: sentences done per pass and EUR spent (sum of the .cost.json files) against the caps.
cd "$(dirname "$0")/out/growth"
for t in "" 2 3 4; do f=judged${t}_new20.jsonl; [ -f $f ] && echo "pass ${t:-1}: $(wc -l < $f | tr -d ' ') sentences done"; done
python3 - <<'P'
import json,glob
tot=0
for f in sorted(glob.glob('judged*_new20.cost.json')):
    c=json.load(open(f)); tot+=c['eur']; print(f"{f}: EUR {c['eur']}  calls {c['tokens']['calls']}  tokens in {c['tokens']['in']} out {c['tokens']['out']}")
print(f"TOTAL EUR {tot:.2f}  (phase cap 6.5, whole budget 12)")
P
