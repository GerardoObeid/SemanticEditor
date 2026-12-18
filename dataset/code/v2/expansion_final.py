"""Packets for the last sentence-level pass on the expansion: what the earlier passes left open.

    venv/bin/python dataset/code/v2/expansion_final.py [PER_PART]

  UNSURE   lists/ and conventions/ REVIEW_LISTS.json "unsure" (an agent asked for another look)
  CLAUSE   lists/ and conventions/ "clause_missing"
  NUM      the TGF scorer's missing quantities on the kept sentences
           (comparison/results/2026-12-13_detectors/expansion_tgf_conventions/missing_quantities.json)
Excluded sentences (source damaged) are left out. NUM-only sentences go to "light" parts.
"""

import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
E = ROOT / "dataset/data/v3/expansion"
OUT = E / "work/final"
NUMF = ROOT / "comparison/results/2026-12-13_detectors/expansion_tgf_conventions/missing_quantities.json"


def main(per=30):
    S = {json.loads(l)["uid"]: json.loads(l) for l in open(E / "model_output/sentences.jsonl")}
    al = collections.defaultdict(list)
    for d in ("lists", "conventions"):
        L = json.load(open(E / "work" / d / "REVIEW_LISTS.json"))
        for x in L["unsure"]:
            al[x["uid"]].append(f"UNSURE ({d}) {x['note']}")
        for x in L["clause_missing"]:
            al[x["uid"]].append(f"CLAUSE part of the sentence may be missing from the graph: {x['note']}")
    for x in json.load(open(NUMF)):
        toks = ", ".join(f"'{m['token']}' (value {m['value']})" for m in x["missing"])
        al[x["sent_id"]].append(f"NUM the metric finds no matching quantity/date/ordinal in the graph for {toks}")
    items = []
    for uid in sorted(al):
        s = S.get(uid)
        if not s or s.get("excluded") or not s.get("graph"):
            continue
        items.append({"uid": uid, "doc_id": s["doc_id"], "text": s["text"], "words": s["words"],
                      "alignment": s.get("alignment", {}), "graph": s["graph"], "alerts": list(dict.fromkeys(al[uid]))})
    light = [i for i in items if all(a.startswith("NUM") for a in i["alerts"])]
    heavy = [i for i in items if i not in light]
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("items_*.jsonl"):
        old.unlink()
    parts, k = {}, 0
    for kind, grp in (("light", light), ("heavy", heavy)):
        for j in range(0, len(grp), per):
            with open(OUT / f"items_{k:02d}.jsonl", "w") as f:
                for it in grp[j:j + per]:
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
            parts[f"{k:02d}"] = kind
            k += 1
    json.dump({"sentences": len(items), "light": len(light), "heavy": len(heavy), "parts": parts}, open(OUT / "targets.json", "w"), indent=1)
    print(len(items), "sentences | light", len(light), "heavy", len(heavy), "| parts", len(parts), parts)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30)
