"""Append newly downloaded batches to the corpus without rebuilding it.

build_corpus.py refuses to rebuild raw.jsonl because its ids were renumbered (id_map.json). This
script cleans only the documents of the given batches with the SAME steps (cut_appendix, the text
normalisation of guideline S2, the same removal reasons) and appends the kept ones to raw.jsonl with
the next contiguous ids (d0490, d0491, ...). The 490 existing rows are not touched.

    venv/bin/python dataset/corpus/append_batch.py b100_          # every batch whose name starts with b100_
    venv/bin/python dataset/corpus/append_batch.py b100_ --check  # counts only, writes nothing

Also enforced: 4 to 60 sentences after cleaning (the range of the 100-per-source plan,
docs/EXPANSION_PLAN.md). id_map.json gets the new pairs (download id -> corpus id), removed.jsonl
the removed ones. A document already appended (its download id is in id_map) is skipped, so a rerun
appends nothing twice.
"""

import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_corpus as B  # noqa: E402  (also puts code/parse on the path)

MIN_S, MAX_S = 4, 60


def main(prefix, check):
    idmap = json.loads((HERE / "id_map.json").read_text())
    raw = [json.loads(l) for l in open(HERE / "raw.jsonl")]
    nxt = max(int(r["doc_id"][1:]) for r in raw) + 1
    done = set(idmap.get("appended", {}))
    kept, removed = [], []
    for d in B.load():
        if not d["batch"].startswith(prefix) or d["doc_id"] in done:
            continue
        text = B.normalise(B.F.cut_appendix(d["text"])[0]).strip()
        why = B.problems(text)
        n = len(B.split_document(text)[0])
        if not MIN_S <= n <= MAX_S:
            why.append(f"length_{n}")
        bad = [w for w in why if w in B.REMOVE or w.startswith("length_")]
        if bad:
            removed.append({"doc_id": d["doc_id"], "domain": d["domain"], "origin": d["batch"],
                            "reasons": why, "n_sentences": n})
            continue
        kept.append({"orig": d["doc_id"], "domain": d["domain"], "source": d["source"], "config": d["config"],
                     "row": d["row"], "licence_card": d["licence_card"], "text": text, "n_sentences": n,
                     "origin": d["batch"], "notes": why,
                     **{k: d[k] for k in ("url", "title", "licence_url", "categories", "version", "oai_set") if k in d}})
    by = collections.Counter((k["source"], k["config"]) for k in kept)
    print(f"kept {len(kept)}, removed {len(removed)}")
    for k, v in sorted(by.items()):
        print(f"  {k[0]}:{k[1]} {v}")
    print("removed by reason:", dict(collections.Counter(w for r in removed for w in r["reasons"]
                                                          if w in B.REMOVE or w.startswith("length"))))
    if check or not kept:
        return
    app = idmap.setdefault("appended", {})
    with open(HERE / "raw.jsonl", "a") as f:
        for k in kept:
            new = f"d{nxt:04d}"
            nxt += 1
            app[k.pop("orig")] = new
            f.write(json.dumps({"doc_id": new, **k}, ensure_ascii=False) + "\n")
    with open(HERE / "removed.jsonl", "a") as f:
        for r in removed:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    idmap["documents_appended"] = len(app)
    (HERE / "id_map.json").write_text(json.dumps(idmap, indent=1))
    print(f"appended {len(kept)} documents, ids up to d{nxt - 1:04d}")


if __name__ == "__main__":
    main(sys.argv[1], "--check" in sys.argv)
