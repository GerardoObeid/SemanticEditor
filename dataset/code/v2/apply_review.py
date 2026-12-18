"""Stage D of the v2 workflow: apply the decisions; keep a monitoring log.

    venv/bin/python dataset/code/v2/apply_review.py SENTENCES.jsonl WORKDIR d0011 d0017 ...

WORKDIR holds packets/, review_a/, review_b/, repair/, verify/ and judge/ (one JSON per document).

A repair goes in ON ITS OWN when its graph passes the v1.1 gate, the verifier said ok, the
repairer was sure and Smatch(old, new) >= 0.6. Every other repair was HELD and the second judge
decided it (judge_items.py lists the same held items): accept (the repairer's graph), fix (the
judge's own graph) or reject (the old graph stays). A judged graph still has to pass the gate.
Restorations and drops follow the same path. Every judged item is written to the monitoring log
(monitor.jsonl), which a person reads when they want to; only items with no judge verdict or a
judged graph that fails the gate go to review_queue.jsonl.

Writes WORKDIR/applied.jsonl, ledger.tsv, monitor.jsonl, review_queue.jsonl and prints the numbers.
"""

import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_v2 import check  # noqa: E402
from judge_items import held_items  # noqa: E402


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except Exception:
        return None


def norm_id(i):
    """Judges sometimes mistype ids (d0045-ss003); compare on a normal form."""
    return re.sub(r"-s+(\d)", r"-s\1", str(i or ""))


def key(f):
    return (f.get("sent_id"), f.get("code"), str(f.get("node")))


def main(src, workdir, docs):
    W = Path(workdir)
    rows = [json.loads(line) for line in open(src)]
    out_rows, ledger, monitor, queue = [], [], [], []
    S = collections.Counter()
    by_code = collections.Counter()
    for d in docs:
        sents = [dict(r) for r in rows if r["doc_id"] == d]
        by_id = {r["sent_id"]: r for r in sents}
        rep = load(W / "repair" / f"{d}.json") or {}
        ra = load(W / "review_a" / f"{d}.json") or {}
        rb = load(W / "review_b" / f"{d}.json") or {}
        fa = {key(f) for f in ra.get("findings", [])}
        fb = {key(f) for f in rb.get("findings", [])}
        S["findings_a"] += len(fa)
        S["findings_b"] += len(fb)
        S["findings_both"] += len(fa & fb)
        S["sentences"] += len(sents)
        held = {(h["kind"], norm_id(h["id"])): h for h in (held_items(W, d) if rep else [])}
        jud = load(W / "judge" / f"{d}.json") or {}
        judged = {(j.get("kind"), norm_id(j.get("id"))): j for j in jud.get("verdicts", [])}

        def decide(kind, ident, proposed, old_graph):
            """(graph to use or None for 'no change', how, judge verdict). Graph '' = remove."""
            h = held.get((kind, norm_id(ident)))
            if not h:
                return proposed, "auto", None
            j = judged.get((kind, norm_id(ident)))
            if not j:
                return None, "no verdict", None
            dec = j.get("decision") or ("accept" if j.get("accept") else "reject")
            if dec == "accept":
                return proposed, "judge accept", j
            if dec == "fix" and kind != "dropped":
                return j.get("graph", ""), "judge fix", j
            return None, "judge reject", j

        for x in rep.get("repairs", []):
            sid = x.get("sent_id")
            if sid not in by_id:
                continue
            S["repairs"] += 1
            old = by_id[sid]["graph"]
            graph, how, j = decide("repair", sid, x.get("graph", ""), old)
            S[f"repair:{how}"] += 1
            if graph is not None and check(graph):
                queue.append({"doc_id": d, "sent_id": sid, "kind": "repair", "text": by_id[sid]["text"], "old": old,
                              "new": graph, "reason": [f"{how} graph fails the gate: " + ", ".join(check(graph))]})
                S["repair:gate_fail"] += 1
                continue
            if how == "no verdict":
                queue.append({"doc_id": d, "sent_id": sid, "kind": "repair", "text": by_id[sid]["text"], "old": old,
                              "new": x.get("graph", ""), "reason": ["held, no judge verdict"]})
                continue
            if j is not None:
                monitor.append({"doc_id": d, "sent_id": sid, "kind": "repair", "decision": how,
                                "held": held[("repair", norm_id(sid))]["held"], "judge_reason": j.get("reason", ""),
                                "text": by_id[sid]["text"], "old": old, "repairer": x.get("graph", ""),
                                "final": graph if graph is not None else old})
            if graph is None:
                continue
            for fx in x.get("fixes", []):
                by_code[fx.get("code")] += 1
            by_id[sid]["graph"] = graph
            by_id[sid].setdefault("v2_changes", []).append(how)
            for fx in x.get("fixes", []):
                ledger.append((d, sid, fx.get("code"), fx.get("from"), fx.get("to"), how))

        for (kind, sid), h in held.items():
            if kind != "gate" or sid not in by_id:
                continue
            j = judged.get(("gate", sid))
            g = (j or {}).get("graph", "")
            if j and (j.get("decision") == "fix") and g and not check(g):
                monitor.append({"doc_id": d, "sent_id": sid, "kind": "gate", "decision": "judge fix",
                                "held": h["held"], "judge_reason": j.get("reason", ""), "text": by_id[sid]["text"],
                                "old": by_id[sid]["graph"], "repairer": "", "final": g})
                by_id[sid]["graph"] = g
                by_id[sid].setdefault("v2_changes", []).append("judge fix (gate)")
                ledger.append((d, sid, "GATE", "", h["fixes"][0], "judge fix"))
                S["gate:judge fix"] += 1
            else:
                queue.append({"doc_id": d, "sent_id": sid, "kind": "gate", "text": by_id[sid]["text"],
                              "old": by_id[sid]["graph"], "new": g, "reason": h["fixes"] + ["no valid judge fix"]})
        drops = set()
        for x in rep.get("dropped", []):
            sid = x.get("sent_id")
            S["drops"] += 1
            graph, how, j = decide("dropped", sid, "", None)
            if j is not None:
                monitor.append({"doc_id": d, "sent_id": sid, "kind": "drop", "decision": how,
                                "judge_reason": j.get("reason", ""), "text": by_id.get(sid, {}).get("text")})
            if how == "no verdict":
                queue.append({"doc_id": d, "sent_id": sid, "kind": "drop", "text": by_id.get(sid, {}).get("text"),
                              "reason": ["held, no judge verdict"]})
            elif graph is not None:
                drops.add(sid)
                S["drops_applied"] += 1
                ledger.append((d, sid, "DROP", "", x.get("reason", ""), how))

        restored_after = collections.defaultdict(list)
        for i, x in enumerate(rep.get("restored", [])):
            S["restored"] += 1
            rid = f"after:{x.get('after')}#{i + 1}"  # unique even when several follow the same sentence
            graph, how, j = decide("restored", rid, x.get("graph", ""), None)
            if j is not None:
                monitor.append({"doc_id": d, "kind": "restore", "after": x.get("after"), "decision": how,
                                "judge_reason": j.get("reason", ""), "text": x.get("text"), "final": graph})
            if graph is None or how == "no verdict" or check(graph):
                if how == "no verdict" or (graph is not None and check(graph)):
                    queue.append({"doc_id": d, "kind": "restore", "after": x.get("after"), "text": x.get("text"),
                                  "new": graph or x.get("graph"), "reason": [how] + (check(graph) if graph else [])})
                continue
            S["restored_applied"] += 1
            new_id = f"{d}-r{i + 1}"
            restored_after[x.get("after")].append({
                "doc_id": d, "sent_id": new_id, "text": x["text"], "graph": graph, "set": sents[0].get("set"),
                "text_changes": ["restored_from_raw"], "v2_changes": ["restored", how]})
            ledger.append((d, new_id, "RESTORE", "", x["text"][:80], how))

        doc_rows = list(restored_after.get(None, []))
        for r in sents:
            if r["sent_id"] not in drops:
                doc_rows.append(r)
            doc_rows.extend(restored_after.get(r["sent_id"], []))
        out_rows.extend(doc_rows)
        S["gate_fail_after"] += sum(bool(check(r["graph"])) for r in doc_rows)

    (W / "applied.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out_rows))
    (W / "monitor.jsonl").write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in monitor))
    (W / "review_queue.jsonl").write_text("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queue))
    with open(W / "ledger.tsv", "w") as f:
        f.write("doc_id\tsent_id\tcode\tfrom\tto\thow\n")
        for row in ledger:
            f.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n")
    print(dict(S))
    print("fix codes (applied):", dict(by_code.most_common()))
    print(f"monitoring log: {len(monitor)} judged items; blocking queue: {len(queue)} items")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
