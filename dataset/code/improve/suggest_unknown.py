"""Second (third, ...) opinion for the umr-unknown nodes of data/umr_unknown_worksheet.tsv. One call
per sentence with any provider (azure | gemini), the answers go to
data/umr_unknown_suggestions_<provider>.json,
then the table data/umr_unknown_proposals.tsv is rebuilt with one column per provider, an `agree`
flag, and the empty columns `reviewer_comment` (yours, kept on rebuild) and `assignment` (yours).
Nothing is applied: apply_unknown.py only reads the worksheet's assignment column.
    GEMINI_API_KEY=... venv/bin/python -B dataset/code/improve/suggest_unknown.py --provider gemini [--model gemini-3.5-flash-lite]
    venv/bin/python -B dataset/code/improve/suggest_unknown.py --rebuild-only
"""

import argparse, collections, csv, glob, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
sys.path.insert(0, str(HERE))
ap = argparse.ArgumentParser()
ap.add_argument("--provider", default="")
ap.add_argument("--model", default="")
ap.add_argument("--rebuild-only", action="store_true")
A = ap.parse_args()
D = DG / "data"
ws = list(csv.DictReader(open(D / "umr_unknown_worksheet.tsv"), delimiter="\t"))
SYS = """You help a reviewer replace the forbidden placeholder concept `umr-unknown` in UMR sentence graphs. For each listed node choose exactly one assignment:
(a) a concrete concept the sentence supports (a wh-word stands for the node it asks about: person, thing, place, date-entity for a time, or a concrete concept such as a PropBank sense like eat-01 or a noun like genre); the node becomes that concept;
(b) DROP: remove the edge/attribute (and the node) when the sentence does not express it, when the role is empty filler, or for a vague quantity like "many/some" that has no node in this standard;
(c) KEEPMODE: only for a yes/no question where the node is :polarity; drop it and keep :mode interrogative on the event.
Rules: never output umr-unknown or amr-unknown. Prefer DROP over inventing content. A role that is not in the text is omitted. Answer JSON only: {"items":[{"node":"<variable>","assignment":"DROP|KEEPMODE|<concept>","reason":"<one short line>","confidence":"high|medium|low"}]}"""
if not A.rebuild_only:
    import llm_providers as LP

    chat = LP.make_chat(A.provider, A.model or None, "medium", 4000)
    by = collections.defaultdict(list)
    for r in ws:
        by[(r["dataset"], r["sent_id"])].append(r)
    out = []
    for (ds, sid), rs in by.items():
        items = "\n".join(f"- node {r['node']}: role {r['role']} of {r['parent']}" for r in rs)
        try:
            res = json.loads(
                chat(
                    [
                        {"role": "system", "content": SYS},
                        {
                            "role": "user",
                            "content": f"Sentence: {rs[0]['text']}\nGraph: {rs[0]['context']}\nNodes to assign:\n{items}",
                        },
                    ]
                )
            ).get("items", [])
        except Exception as e:
            res = []
        got = {x.get("node"): x for x in res}
        for r in rs:
            x = got.get(r["node"]) or {}
            out.append(
                {
                    "sent_id": sid,
                    "node": r["node"],
                    "proposal": x.get("assignment", ""),
                    "reason": x.get("reason", "no answer"),
                    "confidence": x.get("confidence", "low"),
                }
            )
    json.dump(
        out,
        open(D / f"umr_unknown_suggestions_{A.provider}.json", "w"),
        ensure_ascii=False,
        indent=1,
    )
    print(len(out), "suggestions", A.provider, chat.tok, "EUR", round(chat.usd, 3))
sug = {}
for f in sorted(glob.glob(str(D / "umr_unknown_suggestions_*.json"))):
    sug[Path(f).stem.replace("umr_unknown_suggestions_", "")] = {
        (x["sent_id"], x["node"]): x for x in json.load(open(f))
    }
old_json = D / "umr_unknown_proposals.json"
if old_json.exists() and "azure" not in sug:
    sug["azure"] = {(x["sent_id"], x["node"]): x for x in json.load(open(old_json))}
f_out = D / "umr_unknown_proposals.tsv"
keep = {}
if f_out.exists():
    for r in csv.DictReader(open(f_out), delimiter="\t"):
        keep[(r["sent_id"], r["node"])] = r.get("reviewer_comment", "")
provs = sorted(sug)
order = {"disagree": 0, "single": 1, "agree": 2}
rows = []
for r in ws:
    k = (r["sent_id"], r["node"])
    ps = [(p, sug[p].get(k, {}).get("proposal", "")) for p in provs]
    vals = {v for _, v in ps if v}
    agree = (
        "agree"
        if len(vals) == 1 and len([v for _, v in ps if v]) > 1
        else "disagree" if len(vals) > 1 else "single"
    )
    rows.append(
        (
            order[agree],
            r["sent_id"],
            [agree, r["dataset"], r["sent_id"], r["node"], r["role"], r["parent"]]
            + [v for _, v in ps]
            + [
                " | ".join(f"{p}: {sug[p].get(k, {}).get('reason', '')}" for p in provs),
                r["text"],
                keep.get(k, ""),
                r["assignment"],
            ],
        )
    )
rows.sort(key=lambda x: x[:2])
with open(f_out, "w", newline="") as fh:
    w = csv.writer(fh, delimiter="\t")
    w.writerow(
        ["agree", "dataset", "sent_id", "node", "role", "parent"]
        + [f"proposal_{p}" for p in provs]
        + ["reasons", "text", "reviewer_comment", "assignment"]
    )
    w.writerows(x[2] for x in rows)
print("table:", f_out, collections.Counter(x[2][0] for x in rows), "providers:", provs)
