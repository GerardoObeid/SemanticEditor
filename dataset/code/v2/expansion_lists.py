"""Packets for closing the open lists of the expansion model output (agents that edit the whole graph).

    venv/bin/python dataset/code/v2/expansion_lists.py [PER_PART]

Sources (each becomes an alert on the sentence):
  WRONG_NODE  polish/wrong_node_fillers.json (role review parts 11-24) and the role agents' reports
              for parts 02-09 (lists/raw/role_reports_wrongnode_02_09.txt, every line with an id after
              the report's first "wrong node" mention);
  CLAUSE      polish/REVIEW_LISTS.json clause_missing;
  UNSURE      polish/REVIEW_LISTS.json unsure;
  WORD        roles_mono/held_word_changes.json (a proposed concept change that changes the word);
  GATE        sentences that still fail check_v2.
Sentences in source_damaged are left out (a person decides whether to remove them).
Parts whose sentences have only WRONG_NODE / WORD / GATE alerts are marked "light" in lists/targets.json.
"""

import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402

E = HERE.parents[1] / "data/v3/expansion"
MO, OUT = E / "model_output", E / "work/lists"
ID = re.compile(r"\b(d\d{4}-s\d{3})(#s\d+[a-z]+\d*)?")


def main(per_part=30):
    S = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    by = {s["uid"]: s for s in S}
    L = json.load(open(E / "work/polish/REVIEW_LISTS.json"))
    damaged = {x["uid"] for x in L["source_damaged"]}
    al = collections.defaultdict(list)
    for w in json.load(open(E / "work/polish/wrong_node_fillers.json")):
        uid, var = w["id"].split("#")
        al[uid].append(f"WRONG_NODE node {var}: {w['role']} points to {w['filler']}, should be '{w['should_be']}' ({w['why']})")
    rep = (OUT / "raw/role_reports_wrongnode_02_09.txt").read_text()
    for part in rep.split("===== part ")[1:]:
        i = re.search(r"wrong[ -]node", part, re.I)
        for line in part[i.start():].split("|") if i else []:
            line = line.strip(" -*\n")
            for m in ID.finditer(line):
                al[m.group(1)].append(f"WRONG_NODE (role reviewer's note, may be partly wrong): {line[:300]}")
    for x in L["clause_missing"]:
        al[x["uid"]].append(f"CLAUSE part of the sentence is not in the graph: {x['note'] or 'see the polish note'}")
    for x in L["unsure"]:
        al[x["uid"]].append(f"UNSURE a previous agent asked for a second look: {x['note']}")
    for w in json.load(open(E / "work/roles_mono/held_word_changes.json")):
        uid, var = w["id"].split("#")
        al[uid].append(f"WORD node {var} is {w['old']}; a reviewer proposed {w['new']} ({w['why']}). Check which concept the aligned word really is")
    for s in S:
        if s["graph"] and s["valid"]:
            for i in G.check(s["graph"]):
                al[s["uid"]].append(f"GATE {i}")
    items = []
    for uid in sorted(al):
        if uid in damaged or uid not in by:
            continue
        s = by[uid]
        items.append({"uid": uid, "doc_id": s["doc_id"], "text": s["text"], "words": s["words"],
                      "alignment": s.get("alignment", {}), "graph": s["graph"] or "",
                      "previous_note": (s.get("polish") or {}).get("unsure") or "",
                      "alerts": list(dict.fromkeys(al[uid]))})
    light = [it for it in items if all(a.split()[0] in ("WRONG_NODE", "WORD", "GATE") for a in it["alerts"])]
    heavy = [it for it in items if it not in light]
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("items_*.jsonl"):
        old.unlink()
    parts = {}
    k = 0
    for kind, group in (("light", light), ("heavy", heavy)):
        for j in range(0, len(group), per_part):
            with open(OUT / f"items_{k:02d}.jsonl", "w") as f:
                for it in group[j:j + per_part]:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
            parts[f"{k:02d}"] = kind
            k += 1
    kinds = collections.Counter(a.split()[0] for it in items for a in it["alerts"])
    json.dump({"sentences": len(items), "light": len(light), "heavy": len(heavy), "alerts": dict(kinds), "parts": parts},
              open(OUT / "targets.json", "w"), indent=1)
    print(len(items), "sentences | light", len(light), "heavy", len(heavy), "|", dict(kinds), "| parts", parts)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30)
