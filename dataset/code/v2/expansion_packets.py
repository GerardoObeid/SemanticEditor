"""Review packets for the targeted polish of the expansion (one line per flagged sentence).

    venv/bin/python dataset/code/v2/expansion_packets.py [PER_PART]

Signals (current model output after the rule and mechanical fixes):
  GATE      v2 gate issues (invalid role, unknown frame, missing aspect...), or no valid graph
  VAL       official UFAL validator, sentence level, without its cycle messages and without the types
            the mechanical pass fixed (comparison/results/2026-12-10/03_validator/
            ours_sentence_level_messages_expansion.txt, run before the mechanical pass)
  LOOP      a loop in meaning direction left by the mechanical pass (three or more nodes)
  TGF_NUM   a number or date of the text with no matching value in the graph
  TGF_NEG   negation cues of the text and :polarity - of the graph do not match in number
  DET       detectors D3 negation, D9 hedge / habitual / progressive (dataset/code/v2/detectors.py)
  SENSE     a sense never used in v3 for a lemma v3 uses at least 3 times
Writes dataset/data/v3/expansion/work/polish/items_NN.jsonl and targets.json.
"""

import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import expansion_mechanical as EM  # noqa: E402
import fix_loops as L  # noqa: E402

MO = ROOT / "dataset/data/v3/expansion/model_output"
E = ROOT / "comparison/results/2026-12-13_detectors"
OUT = ROOT / "dataset/data/v3/expansion/work/polish"
VALF = ROOT / "comparison/results/2026-12-10/03_validator/ours_sentence_level_messages_expansion.txt"
MECHANICAL = {"cycle", "unknown-node-id", "skipped-op-relation"}


def main(per_part=60):
    S = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    by = {s["uid"]: s for s in S}
    alerts = collections.defaultdict(list)
    docs = collections.defaultdict(list)
    for s in S:
        if s["graph"] and s["valid"]:
            docs[s["doc_id"]].append(s["uid"])
    for d in docs:
        docs[d].sort()
    for s in S:
        if not s["graph"] or not s["valid"]:
            alerts[s["uid"]].append("GATE no_valid_graph: the parser gave no valid graph; write one following the guidelines")
            continue
        for i in G.check(s["graph"]):
            alerts[s["uid"]].append(f"GATE {i}")
        if L.has_loop(s["graph"]):
            cyc = EM.cycle_edges(s["graph"])
            alerts[s["uid"]].append("LOOP " + " ; ".join(" ".join(e) for e in cyc) if cyc else "LOOP")
    for line in open(VALF):
        d, rest = line.split("\t", 1)
        m = re.search(r"Sent snt(\d+)\]: \[\w+ \w+ ([\w-]+)\] (.*)", rest)
        if not m or m.group(2) in MECHANICAL:
            continue
        uid = docs[d][int(m.group(1)) - 1]
        alerts[uid].append(f"VAL {m.group(2)}: {m.group(3)[:200]}")
    for x in json.load(open(E / "expansion_tgf/missing_quantities.json")):
        for mm in x["missing"]:
            alerts[x["sent_id"]].append(f"TGF_NUM '{mm['token']}' (value {mm['value']}) has no matching quantity/date in the graph")
    for line in open(E / "expansion_tgf/sentence_scores.jsonl"):
        r = json.loads(line)
        n = r["counts"]["NEG"]
        if n[1] < n[0] or n[3] < n[2]:
            alerts[r["id"]].append(f"TGF_NEG the text has {n[0]} negation cue(s), the graph {n[2]} :polarity -")
    for line in open(E / "expansion_alerts.jsonl"):
        a = json.loads(line)
        if a["detector"] in ("D3_negation", "D9_hedge", "D9_habitual", "D9_progressive"):
            alerts[a["id"]].append(f"DET {a['detector']}: node {a['var']} ({a['concept']}) on '{a['words']}': {a['what']}")
    gold = collections.defaultdict(collections.Counter)
    for line in open(ROOT / "dataset/data/v3/reviewed/sentences.jsonl"):
        for lem, sn in re.findall(r"/ ([a-z][\w-]*?)-(\d\d)\b", json.loads(line)["graph"]):
            if sn not in ("91", "92", "00"):
                gold[lem][sn] += 1
    for s in S:
        for lem, sn in re.findall(r"/ ([a-z][\w-]*?)-(\d\d)\b", s.get("graph") or ""):
            g = gold.get(lem)
            if sn not in ("91", "92", "00") and g and g[sn] == 0 and sum(g.values()) >= 3:
                top = ", ".join(f"{lem}-{k} x{v}" for k, v in g.most_common(3))
                alerts[s["uid"]].append(f"SENSE {lem}-{sn} is never used in the reviewed data, which uses {top}")
    items = []
    for uid in sorted(alerts, key=lambda u: (by[u]["doc_id"], u)):
        s = by[uid]
        items.append({"uid": uid, "doc_id": s["doc_id"], "text": s["text"], "words": s["words"],
                      "alignment": s.get("alignment", {}), "graph": s["graph"] or "", "alerts": list(dict.fromkeys(alerts[uid]))})
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("items_*.jsonl"):
        old.unlink()
    for k in range(0, len(items), per_part):
        with open(OUT / f"items_{k // per_part:02d}.jsonl", "w") as f:
            for it in items[k:k + per_part]:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")
    kinds = collections.Counter(a.split()[0] for it in items for a in it["alerts"])
    json.dump({"sentences": len(items), "alerts": dict(kinds), "parts": -(-len(items) // per_part)}, open(OUT / "targets.json", "w"), indent=1)
    print(len(items), "sentences,", sum(kinds.values()), "alerts", dict(kinds), "parts", -(-len(items) // per_part))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 60)
