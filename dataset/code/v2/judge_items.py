"""Second judge of the v2 workflow: the small input for one document.

    venv/bin/python dataset/code/v2/judge_items.py WORKDIR DOC_ID

Prints (JSON) every item that does not go in on its own: repairs the repairer marked unsure,
repairs the verifier objected to, repairs that change the graph a lot (Smatch(old, new) < 0.6),
unsure or objected restorations and drops, and sentences that fail the gate with no repair
(kind "gate": the judge must write the fixed graph). For each: the sentence text, the old and the new
graph, the list of changes, the verifier's objection if any ("concern"), and the rolesets of the
lemmas in both graphs. The judge does not see the reviewers' findings or the repairer's
reasoning. It decides accept, fix (with its own graph) or reject (keep the old graph).
"""

import json
import re
import sys
from pathlib import Path

import smatch

ROOT = Path(__file__).resolve().parents[3]
MIN_SMATCH = 0.6
FRAMES = {}


def frames_for(graphs):
    if not FRAMES:
        for line in open(ROOT / "propbank/data/frames.jsonl"):
            r = json.loads(line)
            FRAMES.setdefault(r["lemma"], []).append(
                f"{r['frame_id']} ({r['name']}): " + "; ".join(f"{k} {v}" for k, v in r["roles_detail"].items()))
    lemmas = {c for g in graphs for c in re.findall(r"/ ([a-z][a-z_\-]*?)-\d\d\b", g)}
    return {lem: FRAMES[lem] for lem in sorted(lemmas) if lem in FRAMES}


def f1(a, b):
    try:
        smatch.match_triple_dict.clear()
        m, t, g = smatch.get_amr_match(" ".join(a.split()), " ".join(b.split()), sent_num=1)
        return smatch.compute_f(m, t, g)[2] if t and g else 0.0
    except Exception:
        return 0.0


def _gate(graph):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_v2 import check

    return check(graph)


def held_items(W, doc):
    """The items of one document that need the judge, with the reason they were held."""
    packet = json.loads((W / "packets" / f"{doc}.json").read_text())
    rep = json.loads((W / "repair" / f"{doc}.json").read_text())
    try:
        ver = json.loads((W / "verify" / f"{doc}.json").read_text())
    except Exception:
        ver = {}
    concern = {(v.get("kind"), v.get("sent_id")): v.get("problem", "") for v in ver.get("verdicts", []) if not v.get("ok", True)}
    old = {s["sent_id"]: s for s in packet["sentences"]}
    items = []
    for x in rep.get("repairs", []):
        sid = x.get("sent_id")
        if sid not in old:
            continue
        sm = f1(old[sid]["graph"], x.get("graph", ""))
        why = []
        if x.get("unsure"):
            why.append("unsure")
        if ("repair", sid) in concern:
            why.append("verifier objected")
        if sm < MIN_SMATCH:
            why.append(f"large change (Smatch {sm:.2f})")
        if why:
            items.append({"kind": "repair", "id": sid, "held": why, "text": old[sid]["text"],
                          "old": old[sid]["graph"], "new": x.get("graph", ""),
                          "fixes": [f"{f.get('code')}: {f.get('from')} -> {f.get('to')}" for f in x.get("fixes", [])],
                          "concern": concern.get(("repair", sid), ""),
                          "old_fails_gate": _gate(old[sid]["graph"]),
                          "frames": frames_for([old[sid]["graph"], x.get("graph", "")])})
    repaired = {x.get("sent_id") for x in rep.get("repairs", [])}
    dropped = {x.get("sent_id") for x in rep.get("dropped", [])}
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_v2 import check

    for sid, s in old.items():
        if sid in repaired or sid in dropped:
            continue
        issues = check(s["graph"])
        if issues:
            items.append({"kind": "gate", "id": sid, "held": ["fails the gate, no repair proposed"],
                          "text": s["text"], "old": s["graph"], "new": "",
                          "fixes": ["gate: " + ", ".join(issues)], "concern": "",
                          "frames": frames_for([s["graph"]])})
    for n, x in enumerate(rep.get("restored", []), 1):
        rid = f"after:{x.get('after')}#{n}"  # #n: several sentences can be restored after the same one
        if x.get("unsure") or ("restored", rid) in concern:
            items.append({"kind": "restored", "id": rid, "held": ["unsure" if x.get("unsure") else "verifier objected"],
                          "text": x.get("text", ""), "old": "", "new": x.get("graph", ""), "fixes": ["new sentence"],
                          "concern": concern.get(("restored", rid), ""), "frames": frames_for([x.get("graph", "")])})
    for x in rep.get("dropped", []):
        sid = x.get("sent_id")
        if x.get("unsure") or ("dropped", sid) in concern:
            items.append({"kind": "dropped", "id": sid, "held": ["unsure" if x.get("unsure") else "verifier objected"],
                          "text": old.get(sid, {}).get("text", ""), "old": old.get(sid, {}).get("graph", ""), "new": "",
                          "fixes": [f"drop: {x.get('reason')}"], "concern": concern.get(("dropped", sid), ""), "frames": {}})
    return items


if __name__ == "__main__":
    W, doc = Path(sys.argv[1]), sys.argv[2]
    print(json.dumps({"doc_id": doc, "items": held_items(W, doc)}, ensure_ascii=False, indent=1))
