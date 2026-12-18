"""Packets for the conventions of guideline amendment v1.4 (seem-01, involve-01, negation without a
negator word, "can't help but"), for the expansion model output and for v3.

    venv/bin/python dataset/code/v2/convention_packets.py [PER_PART]

Writes dataset/data/v3/expansion/work/conventions/items_NN.jsonl (expansion) and v3_items_NN.jsonl (v3), in
the format of ../lists (uid, text, words, alignment, graph, alerts).
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "data"
OUT = DATA / "v3/expansion/work/conventions"
RULES = [
    ("SEEM", lambda t, g: re.search(r"/ seem-01\b", g),
     "seem-01 (v1.4): :ARG1 = what seems (situation, attribute, clause); :ARG2 ONLY a perceiver ('seems to me'). Move an attribute/clause in :ARG2 to :ARG1."),
    ("INVOLVE", lambda t, g: re.search(r"/ involve-01\b", g),
     "involve-01 (v1.4): :ARG1 = the part/participant included, :ARG2 = the whole/activity/group it is in, :ARG0 = causer. 'X involves Y' = X :ARG2, Y :ARG1; 'X involved in Y' = X :ARG1, Y :ARG2."),
    ("NEG_IMPLICIT", lambda t, g: re.search(r"\binstead of\b|\bfail(s|ed|ing)? to\b|\w-free\b", t, re.I),
     "negation without a negator word (v1.4, A9): no :polarity - for 'instead of X', 'fail to X', 'X-free' (unless the text ALSO has an overt negator for that node). 'instead of X': X under :other-role of the clause it replaces, an event X full-negative. 'fail to X': fail-01 :ARG1 who fails, :ARG2 X (PropBank), X full-negative. 'X-free': lexical (free-04 :ARG2 X)."),
    ("HELP_BUT", lambda t, g: re.search(r"(could ?n[o']t|cannot|can't|can not) help but", t, re.I),
     "'can't help but V' (v1.4): help-02 :polarity - :ARG1 V, help-02 full-negative, V full-affirmative."),
]


def items(rows, uid_key, words_key):
    out = []
    for s in rows:
        g, t = s.get("graph") or "", s["text"]
        if not g or s.get("excluded"):
            continue
        al = [f"{name} {msg}" for name, test, msg in RULES if test(t, g)]
        if al:
            w = s[words_key]
            out.append({"uid": s[uid_key], "doc_id": s["doc_id"], "text": t,
                        "words": eval(w) if isinstance(w, str) else w,
                        "alignment": eval(s["alignment"]) if isinstance(s.get("alignment"), str) else s.get("alignment", {}),
                        "graph": g, "alerts": al})
    return out


def write(prefix, its, per):
    for k in range(0, len(its), per):
        with open(OUT / f"{prefix}{k // per:02d}.jsonl", "w") as f:
            for it in its[k:k + per]:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
    return -(-len(its) // per)


def main(per=30):
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*items_*.jsonl"):
        old.unlink()
    exp = items([json.loads(l) for l in open(DATA / "v3/expansion/model_output/sentences.jsonl")], "uid", "words")
    v3 = items([json.loads(l) for l in open(DATA / "v3/reviewed/sentences.jsonl")], "sent_id", "tokens")
    pe, pv = write("items_", exp, per), write("v3_items_", v3, per)
    for name, its in (("expansion", exp), ("v3", v3)):
        c = {r[0]: sum(1 for i in its if any(a.startswith(r[0] + " ") for a in i["alerts"])) for r in RULES}
        print(name, len(its), "sentences", c)
    print("parts: expansion", pe, "v3", pv)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30)
