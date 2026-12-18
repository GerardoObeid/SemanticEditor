"""Apply a fix-up result (fixup_result.json, written by one focused agent) to a wave.

    venv/bin/python dataset/code/v2/apply_fixup.py WORKDIR

- "judge" items become verdicts in judge/<doc>.json (then run apply_review.py again);
- "rebuild" items (sentences a splitter had cut at an abbreviation) replace the first piece with
  the full sentence and its new graph and remove the absorbed pieces ("removes");
- "retext" items change the text (and the graph if one is given).
Run it AFTER apply_review.py; it edits WORKDIR/applied.jsonl in place and logs to ledger.tsv.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_v2 import check  # noqa: E402


def main(workdir, stage):
    W = Path(workdir)
    items = {x["id"]: x for x in json.loads((W / "fixup_items.json").read_text())}
    res = json.loads((W / "fixup_result.json").read_text())["items"]
    if stage == "judge":
        for r in res:
            if r["kind"] != "judge":
                continue
            doc = r["id"].split("-")[0]
            p = W / "judge" / f"{doc}.json"
            j = json.loads(p.read_text()) if p.exists() else {"doc_id": doc, "verdicts": []}
            kind = items[r["id"]].get("kind_original", "repair")
            j["verdicts"].append({"kind": kind, "id": r["id"], "decision": r["decision"],
                                  "graph": r.get("graph", ""), "reason": r.get("reason", "")})
            p.write_text(json.dumps(j, ensure_ascii=False, indent=1))
        print("judge verdicts added")
        return
    rows = [json.loads(line) for line in open(W / "applied.jsonl")]
    order = [json.loads(line)["sent_id"] for line in open(Path(sys.argv[3]))] if len(sys.argv) > 3 else []
    by_id = {r["sent_id"]: r for r in rows}
    remove = set()
    log = []
    for r in res:
        it = items[r["id"]]
        if it["kind"] == "rebuild":
            g = r["graph"]
            assert not check(g), (r["id"], check(g))
            doc = r["id"].split("-")[0]
            by_id[r["id"]] = {"doc_id": doc, "sent_id": r["id"], "set": "new102", "text": it["text"], "graph": g,
                              "text_changes": ["rebuilt: splitter had cut at an abbreviation"], "v2_changes": ["rebuilt"]}
            remove |= set(it["removes"])
            log.append((doc, r["id"], "REBUILD", "", it["text"][:80], "fixup agent"))
        elif it["kind"] == "retext":
            by_id[r["id"]]["text"] = it["text"]
            if r.get("graph"):
                by_id[r["id"]]["graph"] = r["graph"]
            log.append((r["id"].split("-")[0], r["id"], "RETEXT", "", it["text"][:80], "fixup agent"))
    # keep the document order: original order of sent_ids, restored rows stay after their anchor
    out, seen = [], set()
    anchors = {}
    for r in rows:
        anchors.setdefault(r["doc_id"], []).append(r["sent_id"])
    for sid in order:
        if sid in remove or sid not in by_id or sid in seen:
            continue
        out.append(by_id[sid]); seen.add(sid)
        for r in rows:
            if r["sent_id"].startswith(sid.split("-")[0] + "-r") and r.get("_after") == sid:
                out.append(r)
    for r in rows:  # restored rows and anything not in the original order, after their document
        if r["sent_id"] not in seen and r["sent_id"] not in remove:
            # put after the last row of the same document already in out
            idx = max((i for i, x in enumerate(out) if x["doc_id"] == r["doc_id"]), default=len(out) - 1)
            out.insert(idx + 1, by_id.get(r["sent_id"], r)); seen.add(r["sent_id"])
    (W / "applied.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
    with open(W / "ledger.tsv", "a") as f:
        for row in log:
            f.write("\t".join(row) + "\n")
    print(f"{len(log)} fix-ups applied, {len(remove)} pieces removed; {len(out)} rows; "
          f"gate failures: {sum(bool(check(r['graph'])) for r in out)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
