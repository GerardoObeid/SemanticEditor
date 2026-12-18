"""Repair of an apply-step bug (fixed in apply_review.py and judge_items.py on 2026-12-10).

Restored sentences were identified by the sentence they follow ("after:<sent_id>"). When two were
restored after the same sentence, the judge's decision for one was applied to both, so 17 restored
sentences in 7 documents (d0091, d0068, d0076, d0180, d0240, d0309, d0341) got another sentence's
graph. A judge re-decided each with its own id (work/final_restore/result.json); this script puts
those graphs into v2/sentences.jsonl (gate-checked) and logs the change.

    venv/bin/python dataset/code/v2/fix_restored.py
"""

import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_v2 import check  # noqa: E402

V2 = HERE.parents[2] / "dataset/data/v2"
W = V2 / "work/final_restore"

rows = [json.loads(line) for line in open(V2 / "sentences.jsonl")]
res = json.loads((W / "result.json").read_text())["items"]
by_id = {r["sent_id"]: r for r in rows}
shutil.copy(V2 / "sentences.jsonl", V2 / "sentences.before_fix_restored.jsonl")
log, refused = [], []
for x in res:
    r = by_id[x["final_sent_id"]]
    assert r["source_id"] == x["id"], (r["source_id"], x["id"])
    if check(x["graph"]):
        refused.append((x["final_sent_id"], check(x["graph"])))
        continue
    r["graph"] = x["graph"]
    r.setdefault("v2_changes", []).append("restored graph re-judged (id collision fix)")
    log.append(f"{x['final_sent_id']}\t{x['id']}\t{x['decision']}\t{x.get('reason', '')}\n")
(V2 / "sentences.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
(W / "ledger.tsv").write_text("sent_id\tsource_id\tdecision\treason\n" + "".join(log))
print(f"{len(log)} graphs replaced, refused {refused}; gate failures now {sum(bool(check(r['graph'])) for r in rows)}")
