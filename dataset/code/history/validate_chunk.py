"""validate_chunk.py <chunk.json> <graphs.json {uid: graph}> -> gate problems per sentence
(structure checker + rules_check flags + possessive hint). Used by the review agents."""

import json, sys

sys.path.insert(0, "/Users/gerardo_obeid/Desktop/SEMPROJ/dataset/code/improve")
import build_ours_gold as B, judge as J, rules_check as RC

S = B.S
text = {x["uid"]: x["text"] for x in json.load(open(sys.argv[1]))}
g = json.load(open(sys.argv[2]))
bad = 0
for u, graph in g.items():
    try:
        sn = S.C.sent_no(u)
        c = S.C.canonicalise(graph, sn)[0]
        c = B.K.add_abstract_aspect(c, sn)[0]
    except Exception as e:
        print(u, "PARSE ERROR", str(e)[:120])
        bad += 1
        continue
    p = B.gate(c, text[u])
    f = RC.flags(text[u], c)
    h = J.possessive_hints(text[u], c)
    if p or f or h:
        print(u, "GATE", p, "| FLAGS", [x.split(":")[0] for x in f], "| POSS-HINT" if h else "")
        bad += bool(p)
print("checked", len(g), "| gate failures", bad)
