"""Apply the concordance review (dataset/data/v3/expansion/work/senses/out_NN.jsonl) to the expansion's model output.

    venv/bin/python dataset/code/v2/apply_sense_review.py [--dry-run]

Each output line: {"id": "uid#var", "concept", "relabel": [{"role", "target", "to"}], "why"}. All lines
of a sentence are applied together with glm_fix.apply (concept change + edge relabels, no node or edge
added or removed). A sentence's changes are accepted only if the graph adds no v2-gate issue and has no
loop; otherwise they are listed as rejected. Accepted changes are logged in `sense_review` per sentence;
umr_txt of the document gets the new graph text. Backups *.before_senses.jsonl.
"""

import json
import shutil
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import fix_loops as L  # noqa: E402
import glm_fix as GF  # noqa: E402

ROOT = HERE.parents[2]
MO = ROOT / "dataset/data/v3/expansion/model_output"
SE = ROOT / "dataset/data/v3/expansion/work" / next((a for a in sys.argv[1:] if not a.startswith("-")), "senses")


def main(dry):
    by_uid = defaultdict(list)
    for f in sorted(x for x in SE.glob("out_*.jsonl") if "wrongnode" not in x.name):
        for line in open(f):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
                uid, var = r["id"].split("#")
            except Exception:
                continue
            by_uid[uid].append((var, r))
    S = [json.loads(line) for line in open(MO / "sentences.jsonl")]
    D = {json.loads(line)["doc_id"]: json.loads(line) for line in open(MO / "documents.jsonl")}
    stats = defaultdict(int)
    rejected = []
    for s in S:
        items = by_uid.get(s["uid"])
        if not items or not s["graph"]:
            continue
        edits, log = [], []
        for var, r in items:
            if r.get("concept"):
                edits.append({"op": "concept", "var": var, "to": r["concept"]})
            for x in r.get("relabel") or []:
                edits.append({"op": "relabel", "source": var, "role": x["role"], "target": x["target"], "to": x["to"]})
            log.append({"var": var, "concept": r.get("concept"), "relabel": r.get("relabel") or [], "why": r.get("why", "")})
        try:
            new, _ = GF.apply(s["graph"], edits)
        except Exception as e:
            rejected.append({"uid": s["uid"], "why": f"could not apply: {str(e)[:100]}"})
            continue
        added = set(G.check(new)) - set(G.check(s["graph"]))
        if added or L.has_loop(new):
            rejected.append({"uid": s["uid"], "why": f"new gate issues {sorted(added)}" if added else "loop"})
            continue
        if new == s["graph"]:
            continue
        d = D[s["doc_id"]]
        if s["graph"] in d["umr_txt"]:
            d["umr_txt"] = d["umr_txt"].replace(s["graph"], new)
        s["graph"] = new
        s.setdefault("sense_review", []).extend(log)
        s["graph_source"] = "model + rule fixes + agent polish + sense review (not reviewed)"
        stats["sentences"] += 1
        stats["sense changes"] += sum(1 for x in log if x["concept"])
        stats["role relabels"] += sum(len(x["relabel"]) for x in log)
    print(dict(stats), "| rejected", len(rejected))
    if dry:
        return
    for name in ("sentences", "documents"):
        Path(MO / "history" / f"{name}.before_{SE.name}.jsonl").parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(MO / f"{name}.jsonl", MO / "history" / f"{name}.before_{SE.name}.jsonl")
    with open(MO / "sentences.jsonl", "w") as f:
        for s in S:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    with open(MO / "documents.jsonl", "w") as f:
        for d in D.values():
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    json.dump(rejected, open(SE / "rejected.json", "w"), indent=1)


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
