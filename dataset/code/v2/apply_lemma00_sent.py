"""Merge the sentence-by-sentence lemma-00 fixes (dataset/data/v3/expansion/work/lemma00_sent/out_*.jsonl).

    venv/bin/python dataset/code/v2/apply_lemma00_sent.py [--apply] [--dir=lemma00_sent|lemma00_alias]

expansion rows are written to dataset/data/v3/expansion/work/lemma00_sent_apply/out_00.jsonl ({uid, graph}) for
`apply_expansion_polish.py --dir=lemma00_sent_apply` (same checks, backups, links to removed nodes dropped,
umr_txt re-rendered). v3 rows are merged here with the same checks: the graph decodes, has no loop, no
unknown placeholder, valid variable names and no new gate issue. In the v3 document level, links that
name a removed node are dropped, and temporal/modal links whose event is no longer an event (no :aspect)
are dropped; alignments of removed nodes are dropped. Backups: v3 *.before_lemma00_sent.jsonl.
"""
import json
import logging
import re
import shutil
import sys
from pathlib import Path

import penman

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import fix_loops as L  # noqa: E402

D = ROOT / "dataset/data"
P = D / "v3/expansion/work" / next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--dir=")), "lemma00_sent")


def why_bad(old, new):
    try:
        g = penman.decode(new)
    except Exception as e:
        return f"does not decode: {str(e)[:60]}"
    if L.has_loop(new):
        return "loop"
    if re.search(r"/ (umr|amr)-unknown", new):
        return "unknown placeholder"
    if any(not re.fullmatch(r"s\d+[a-z]+\d*", v) for v, _, _ in g.instances()):
        return "invalid variable name"
    added = set(G.check(new)) - set(G.check(old))
    return f"new gate issues {sorted(added)}" if added else None


def main(apply):
    outs = [json.loads(l) for f in sorted(P.glob("out_*.jsonl")) for l in open(f) if l.strip()]
    exp, v3 = [], {}
    rejected, same = [], 0
    for r in outs:
        if r["src"] == "expansion":
            exp.append({"uid": r["id"], "graph": r["graph"], "changes": r.get("changes")})
        else:
            v3[r["id"]] = r
    path = D / "v3/reviewed/sentences.jsonl"
    rows = [json.loads(l) for l in open(path)]
    removed, nonevent, changed = {}, {}, 0
    for s in rows:
        r = v3.get(s["sent_id"])
        if not r:
            continue
        old, new = s["graph"], (r.get("graph") or "").strip()
        if not new or new == old:
            same += 1
            continue
        why = why_bad(old, new)
        if why:
            rejected.append({"id": s["sent_id"], "why": why})
            continue
        go, gn = penman.decode(old), penman.decode(new)
        vo = {v for v, _, _ in go.instances()}
        vn = {v for v, _, _ in gn.instances()}
        ev = {s_ for s_, ro, _ in gn.attributes() if ro == ":aspect"}
        removed.setdefault(s["doc_id"], set()).update(vo - vn)
        nonevent.setdefault(s["doc_id"], set()).update(vn - ev)
        s["graph"] = penman.format(penman.parse(new), indent=4)
        s["alignment"] = {v: a for v, a in (s.get("alignment") or {}).items() if v in vn}
        ch = s.get("v3_changes") or []
        s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + [f"{P.name} review: " + "; ".join(r.get("changes") or [])]
        changed += 1
    print(f"v3: {changed} changed, {same} unchanged, {len(rejected)} rejected {rejected}")
    print(f"expansion rows for the merge: {len(exp)}")
    dropped = 0
    docs = [json.loads(l) for l in open(D / "v3/reviewed/documents.jsonl")]
    for d in docs:
        gone, ne = removed.get(d["doc_id"], set()), nonevent.get(d["doc_id"], set())
        if not gone and not ne:
            continue
        a = d["doclevel"]
        n0 = sum(len(v) for v in a.values() if isinstance(v, list))
        a["temporal"] = [t for t in a.get("temporal", []) if t["event"] not in gone | ne]  # a lost anchor is re-anchored below (DL2)
        a["modal"] = [m for m in a.get("modal", []) if m["event"] not in gone | ne and m["source"] not in gone]
        a["coref"] = [c for c in ([x for x in ch if x not in gone] for ch in a.get("coref", [])) if len(c) > 1]
        a["same_event"] = [c for c in ([x for x in ch if x not in gone | ne] for ch in a.get("same_event", [])) if len(c) > 1]
        a["relations"] = [x for x in a.get("relations", []) if not ({x["from"], x["to"]} & gone)]
        dropped += n0 - sum(len(v) for v in a.values() if isinstance(v, list))
    print(f"v3 document links dropped: {dropped}")
    # DL2/DL3/DL6 rules on the changed v3 documents, with the new graphs
    import doc_fix_rules as F
    F.V._V2_CACHE.clear()
    for s in rows:
        if s["doc_id"] in removed and s.get("graph"):
            F.V._V2_CACHE.setdefault(s["doc_id"], []).append((int(s["sent_id"].split("-s")[1]), s["text"], s["graph"]))
    logs = {}
    for d in docs:
        if d["doc_id"] in removed:
            d["doclevel"], log = F.fix(d["doc_id"], d["doclevel"])
            for k, v in log.items():
                logs[k] = logs.get(k, 0) + v
    print("v3 document rules:", logs)
    if not apply:
        return
    for name in ("sentences", "documents"):
        Path(D / f"v3/reviewed/history/{name}.before_{P.name}.jsonl").parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(D / f"v3/reviewed/{name}.jsonl", D / f"v3/reviewed/history/{name}.before_{P.name}.jsonl")
    with open(path, "w") as f:
        for s in rows:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    with open(D / "v3/reviewed/documents.jsonl", "w") as f:
        for d in docs:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    out = D / f"v3/expansion/work/{P.name}_apply"
    out.mkdir(exist_ok=True)
    with open(out / "out_00.jsonl", "w") as f:
        for r in exp:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"written; now run apply_expansion_polish.py --dir={P.name}_apply")


if __name__ == "__main__":
    main("--apply" in sys.argv)
