"""Last clean-up of the v2 sentence file before it is called final.

    venv/bin/python dataset/code/v2/finalize.py items  WORKDIR   # collect the open warnings as items
    venv/bin/python dataset/code/v2/finalize.py apply  WORKDIR   # apply text fixes + the judge's decisions

items: every sentence whose graph still raises a v1.1 flag (a name not spelled as in the text, a
name that starts with "The", a speech cue with no speech event) becomes an item for the judge,
grouped by document in WORKDIR/items/<doc>.json, with the rolesets of the lemmas used.
apply: applies TEXT_FIXES (texts only, listed below with the reason) and the judge's decisions
(WORKDIR/judge/<doc>.json: keep, or fix with a new graph that must pass the gate), keeps a copy of
the previous file as sentences.before_finalize.jsonl and logs every change to WORKDIR/ledger.tsv.
"""

import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from check_v2 import check, flags  # noqa: E402
from judge_items import frames_for  # noqa: E402

SENTS = ROOT / "dataset/data/v2/sentences.jsonl"
TEXT_FIXES = {
    # sent_id: (old prefix to remove, reason)
    "d0130-s015": ("Develop a Minimum Viable Product (MVP) ", "heading glued to the sentence (raw had it on the same line)"),
}


def items(W):
    rows = [json.loads(line) for line in open(SENTS)]
    by_doc = {}
    for r in rows:
        f = flags(r["graph"], r["text"])
        if f:
            by_doc.setdefault(r["doc_id"], []).append({
                "id": r["sent_id"], "text": r["text"], "graph": r["graph"], "flags": f,
                "frames": frames_for([r["graph"]])})
    (W / "items").mkdir(parents=True, exist_ok=True)
    for d, its in by_doc.items():
        (W / "items" / f"{d}.json").write_text(json.dumps({"doc_id": d, "items": its}, ensure_ascii=False, indent=1))
    n = sum(len(v) for v in by_doc.values())
    print(f"{n} sentences with flags in {len(by_doc)} documents -> {W / 'items'}")
    (W / "docs.json").write_text(json.dumps(sorted(by_doc)))


def apply(W):
    rows = [json.loads(line) for line in open(SENTS)]
    shutil.copy(SENTS, SENTS.with_name("sentences.before_finalize.jsonl"))
    by_id = {r["sent_id"]: r for r in rows}
    log = []
    for sid, (prefix, why) in TEXT_FIXES.items():
        r = by_id[sid]
        if r["text"].startswith(prefix):
            r["text"] = r["text"][len(prefix):]
            r.setdefault("text_changes", []).append("final: " + why)
            log.append((sid, "TEXT", prefix.strip(), why))
    kept = fixed = bad = 0
    for p in sorted((W / "judge").glob("*.json")):
        for v in json.loads(p.read_text()).get("verdicts", []):
            sid = re.sub(r"-s+(\d)", r"-s\1", v.get("id", ""))
            if sid not in by_id:
                continue
            if v.get("decision") == "fix" and v.get("graph"):
                if check(v["graph"]):
                    bad += 1
                    log.append((sid, "REFUSED", ", ".join(check(v["graph"])), v.get("reason", "")))
                    continue
                by_id[sid]["graph"] = v["graph"]
                by_id[sid].setdefault("v2_changes", []).append("final judge fix")
                fixed += 1
                log.append((sid, "FIX", "", v.get("reason", "")))
            else:
                kept += 1
                log.append((sid, "KEEP", "", v.get("reason", "")))
    SENTS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    with open(W / "ledger.tsv", "w") as f:
        f.write("sent_id\taction\tdetail\treason\n")
        for row in log:
            f.write("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in row) + "\n")
    fails = sum(bool(check(r["graph"])) for r in rows)
    left = sum(bool(flags(r["graph"], r["text"])) for r in rows)
    print(f"text fixes {len(TEXT_FIXES)}; judge: kept {kept}, fixed {fixed}, refused (gate) {bad}; "
          f"gate failures now {fails}; sentences still flagged {left}")


if __name__ == "__main__":
    {"items": items, "apply": apply}[sys.argv[1]](Path(sys.argv[2]))
