"""Put back list items that are real sentences, and rejoin sentences the splitter cut in two.

    venv/bin/python dataset/code/v2/restore_lists.py items   # writes work/lists/items.json
    venv/bin/python dataset/code/v2/restore_lists.py apply   # reads work/lists/result.json

Only the 102 new documents went through split_new_docs.py, which dropped every list line
("1. ...", "* ...", "- ...") and cut sentences after "U.S.C." and after a quote ending in
"!" or "?" ("Let's use me!" / exclaimed Dee.). The old documents were split by hand in v1.

items: one item per new or rejoined sentence, with the neighbouring sentences and, for a
rejoined one, the graphs of its parts. The numbering or bullet is removed from the text; an item
holding several sentences is split into them.
apply: inserts the new sentences after their anchor, replaces each rejoined group with one
sentence, renumbers the changed documents (variables too) and checks every graph with the v1.1
gate. A copy of the old file is kept as sentences.before_lists.jsonl.
"""

import json
import re
import shutil
import sys
from pathlib import Path

import nltk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_v2 import check  # noqa: E402
from judge_items import frames_for  # noqa: E402
from merge import renumber  # noqa: E402
from split_new_docs import END, LIST_ITEM, PREFIX, lines_of  # noqa: E402

ROOT = HERE.parents[2]
V2 = ROOT / "dataset/data/v2"
W = V2 / "work/lists"
SENTS = V2 / "sentences.jsonl"

# List lines that are sentences. Short noun lists (materials, "Day 1: Chest and Triceps") and
# "Label: description" menu lines stay out.
RESTORE = {
    "d0295": r".",          # six numbered steps and four tips, all full sentences
    "d0140": r"^- ",        # four prevention tips; the numbered items are a shopping list
    "d0350": r"^\* ",       # three tips; the numbered items are noun phrases (equipment)
    "d0459": r".",          # the two questions presented to the Court
}
KEEP_WHOLE = {"d0459"}      # one sentence each; nltk would cut them after "U.S.C."

# Sentences cut in two (or three) by the splitter: final ids, in order.
REJOIN = [
    ["d0010-s006", "d0010-s007"],   # line break after a comma
    ["d0077-s006", "d0077-s007"],   # quote + speech tag
    ["d0089-s005", "d0089-s006"],
    ["d0158-s044", "d0158-s045"],
    ["d0187-s019", "d0187-s020"],
    ["d0187-s024", "d0187-s025"],
    ["d0187-s029", "d0187-s030"],
    ["d0187-s036", "d0187-s037"],
    ["d0213-s006", "d0213-s007"],   # programme title "Go Time!"
    ["d0235-s007", "d0235-s008"],
    ["d0275-s007", "d0275-s008"],
    ["d0459-s002", "d0459-s003"],   # cut after "U.S.C."
    ["d0459-s022", "d0459-s023"],
    ["d0459-s027"],                 # "2244(b)." was dropped as a fragment
    ["d0459-s051", "d0459-s052"],
    ["d0459-s054", "d0459-s055"],
    ["d0459-s057", "d0459-s058"],   # plus the dropped "1983."
    ["d0459-s061", "d0459-s062"],
    ["d0459-s064", "d0459-s065"],
]


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


def raw_docs(ids):
    out = {}
    for line in (ROOT / "dataset/corpus/raw.jsonl").open():
        r = json.loads(line)
        if r["doc_id"] in ids:
            out[r["doc_id"]] = r
    return out


def load():
    return [json.loads(l) for l in SENTS.open()]


def rejoined_text(raw, parts):
    """The raw text from the start of the first part to the end of the last, plus a short dropped
    tail such as "2244(b)." or "1983."."""
    first, last = parts[0]["text"], parts[-1]["text"]
    i = raw.find(first)
    j = raw.find(last, i) + len(last)
    if i < 0 or j < len(last):
        raise SystemExit(f"not found in raw: {parts[0]['sent_id']}")
    m = re.match(r" (§ ?)?[0-9][0-9()a-z]*\.", raw[j:])
    if m and last.endswith("U.S.C."):
        j += m.end()
    return raw[i:j]


def list_items(rows, raws):
    """New sentences from list lines, each with the final id of the sentence before it."""
    by_source = {r["source_id"]: r["sent_id"] for r in rows if r["set"] == "new102"}
    out = []
    for doc_id, pattern in RESTORE.items():
        kept, anchor = 0, None
        lines = lines_of(raws[doc_id])
        first = next(i for i, line in enumerate(lines) if line)
        for i, line in enumerate(lines):
            if not line or line.startswith("#"):
                continue
            if LIST_ITEM.match(line):
                if re.search(pattern, line):
                    body = LIST_ITEM.sub("", line)
                    pieces = [body] if doc_id in KEEP_WHOLE else nltk.sent_tokenize(body)
                    for p in pieces:
                        out.append({"doc_id": doc_id, "after": anchor, "text": p.strip(), "kind": "list item"})
                continue
            if (i == first and not line.endswith(END)) or (not line.endswith(END) and len(line.split()) < 12):
                continue
            for piece in nltk.sent_tokenize(PREFIX.sub("", line)):
                if len(piece.split()) >= 2 and re.search(r"[A-Za-z]{2}", piece):
                    kept += 1
                    anchor = by_source.get(f"{doc_id}-s{kept:03d}", anchor)
    return out


def items():
    rows = load()
    by_id = {r["sent_id"]: r for r in rows}
    docs = {r["doc_id"]: [x for x in rows if x["doc_id"] == r["doc_id"]] for r in rows}
    raws = raw_docs(set(RESTORE) | {g[0][:5] for g in REJOIN})
    out = []
    for n, it in enumerate(list_items(rows, raws), 1):
        doc = docs[it["doc_id"]]
        k = next((i for i, r in enumerate(doc) if r["sent_id"] == it["after"]), -1)
        it.update(id=f"{it['doc_id']}-L{n}", before=doc[k]["text"] if k >= 0 else None,
                  next=doc[k + 1]["text"] if k + 1 < len(doc) else None)
        out.append(it)
    for n, group in enumerate(REJOIN, 1):
        parts = [by_id[s] for s in group]
        doc = docs[parts[0]["doc_id"]]
        k = doc.index(parts[0])
        text = norm(rejoined_text(norm(raws[parts[0]["doc_id"]]["text"]), parts))
        out.append({"id": f"{parts[0]['doc_id']}-J{n}", "doc_id": parts[0]["doc_id"], "kind": "rejoined",
                    "replaces": group, "text": text, "part_graphs": [p["graph"] for p in parts],
                    "before": doc[k - 1]["text"] if k else None,
                    "next": doc[k + len(group)]["text"] if k + len(group) < len(doc) else None})
    for it in out:
        it["frames"] = frames_for(it.get("part_graphs", []))
    W.mkdir(parents=True, exist_ok=True)
    (W / "items.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    for it in out:
        print(f"{it['id']:12} {it['kind']:9} {it['text'][:110]}")
    print(len(out), "items")


def apply():
    rows = load()
    its = {i["id"]: i for i in json.loads((W / "items.json").read_text())}
    res = {r["id"]: r for r in json.loads((W / "result.json").read_text())["items"]}
    missing = set(its) - set(res)
    if missing:
        raise SystemExit(f"no result for {sorted(missing)}")
    gone, replace_at, insert_after = set(), {}, {}
    for iid, it in its.items():
        r = res[iid]
        if r["decision"] == "drop":
            continue
        new = {"doc_id": it["doc_id"], "set": "new102", "text": it["text"], "graph": r["graph"],
               "v2_changes": [f"{it['kind']} restored"], "source_id": iid, "wave": "lists"}
        if it["kind"] == "rejoined":
            gone |= set(it["replaces"])
            replace_at[it["replaces"][0]] = new
            new["text_changes"] = ["rejoined " + "+".join(it["replaces"])]
        else:
            insert_after.setdefault((it["doc_id"], it["after"]), []).append(new)
    out = []
    for r in rows:
        if (r["doc_id"], None) in insert_after and not any(x["doc_id"] == r["doc_id"] for x in out):
            out += insert_after.pop((r["doc_id"], None))
        if r["sent_id"] in replace_at:
            out.append(replace_at[r["sent_id"]])
        elif r["sent_id"] not in gone:
            out.append(r)
        out += insert_after.pop((r["doc_id"], r["sent_id"]), [])
    if insert_after:
        raise SystemExit(f"anchors not found: {list(insert_after)}")
    changed = {i["doc_id"] for i in its.values()}
    k, prev, bad = 0, None, []
    for r in out:
        k = k + 1 if r["doc_id"] == prev else 1
        prev = r["doc_id"]
        if r["doc_id"] in changed:
            r["sent_id"] = f"{r['doc_id']}-s{k:03d}"
            r["graph"] = renumber(r["graph"], k)
        issues = check(r["graph"])
        if issues:
            bad.append((r["sent_id"], issues))
    if bad:
        raise SystemExit(f"gate failures, nothing written: {bad}")
    shutil.copy(SENTS, V2 / "sentences.before_lists.jsonl")
    with SENTS.open("w") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(rows)} -> {len(out)} sentences; documents changed: {sorted(changed)}")


if __name__ == "__main__":
    {"items": items, "apply": apply}[sys.argv[1]]()
