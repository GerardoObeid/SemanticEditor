"""Keep the derived fields of v3 in step with its graphs, IN PLACE (no graph is changed).

    venv/bin/python dataset/code/v2/tidy_records.py [--apply --backup=FOLDER]

- alignment: exactly the variables of the graph. A missing `name` node is aligned to its words, another missing node to the only
  free word that starts like its concept, the rest to [0, 0] (no word). Entries of variables that no longer exist are dropped.
- expansion: n_nodes, n_unaligned_nodes, gate_issues, gate_v2 and flags_v2 are computed again; the UMR text of a document whose
  alignment changed is written again.
"""
import collections
import contextlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

import penman

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_v2 as G  # noqa: E402
import merge_review as M  # noqa: E402


def fill(s):
    g = penman.decode(s["graph"])
    inst = {v: str(c) for v, _, c in g.instances()}
    old = s.get("alignment") or {}
    words = [str(w) for w in (s.get("words") or s.get("tokens") or [])]
    al, log = {v: x for v, x in old.items() if v in inst}, collections.Counter()
    log["dropped"] = len(old) - len(al)
    used = {i for x in al.values() if x and x[0] for i in range(x[0], x[1] + 1)}
    for v, c in inst.items():
        if v in al:
            continue
        al[v] = [0, 0]
        if c == "name":
            ops = [t.strip('"') for _, _, t in sorted((a for a in g.attributes(v) if a[1].startswith(":op")), key=lambda a: int(a[1][3:]))]
            hit = [i for i in range(len(words) - len(ops) + 1) if ops and words[i:i + len(ops)] == ops]
            if len(hit) == 1:
                al[v] = [hit[0] + 1, hit[0] + len(ops)]
        else:
            stem = re.sub(r"-\d\d$", "", c).lower()[:5]
            hit = [i for i, w in enumerate(words, 1) if i not in used and len(stem) > 2 and w.lower().startswith(stem)]
            if len(hit) == 1:
                al[v] = [hit[0], hit[0]]
                used.add(hit[0])
        log["aligned to words" if al[v][0] else "no word"] += 1
    return al, log


def main(apply, backup):
    for name, folder, key, field, _ in M.FILES:
        S = [json.loads(x) for x in open(folder / "sentences.jsonl")]
        log, docs = collections.Counter(), set()
        for s in S:
            al, n = fill(s)
            log.update(n)
            if al != s.get("alignment"):
                s["alignment"] = al
                docs.add(s["doc_id"])
                log["sentences with a changed alignment"] += 1
            if name == "expansion":
                new = {"n_nodes": len(al), "n_unaligned_nodes": sum(not x[0] for x in al.values()), "gate_issues": G.check(s["graph"]),
                       "gate_v2": G.check(s["graph"]), "flags_v2": G.flags(s["graph"], s["text"])}
                log["records with stale counts"] += any(s[k] != v for k, v in new.items())
                s.update(new)
        print(name, dict(log), "documents", len(docs))
        if not apply:
            continue
        backup.mkdir(parents=True, exist_ok=True)
        for f in ("sentences", "documents"):
            shutil.copy2(folder / f"{f}.jsonl", backup / f"{name}_{f}.jsonl")
        if name == "expansion":
            M.F.V._V2_CACHE.clear()
            by = {}
            for s in S:
                n = int(s[key].split("-s")[1])
                M.F.V._V2_CACHE.setdefault(s["doc_id"], []).append((n, s["text"], s["graph"]))
                by.setdefault(s["doc_id"], {})[n] = (s["words"], {v: tuple(x) for v, x in s["alignment"].items()})
            D = [json.loads(x) for x in open(folder / "documents.jsonl")]
            for d in D:
                if d["doc_id"] in docs:
                    buf = io.StringIO()
                    with contextlib.redirect_stdout(buf):
                        M.X.render(d["doc_id"], d[field], aligned=by[d["doc_id"]])
                    p = d["problems"]
                    d["umr_txt"] = (d["umr_txt"].split("\n# validator problems", 1)[0] + f"\n# validator problems of the document-level links: {len(p)}\n"
                                    + "".join(f"#   {q}\n" for q in p[:20]) + buf.getvalue())
            with open(folder / "documents.jsonl", "w") as h:
                h.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in D)
        with open(folder / "sentences.jsonl", "w") as h:
            h.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in S)


if __name__ == "__main__":
    b = next((x.split("=", 1)[1] for x in sys.argv if x.startswith("--backup=")), None)
    if "--apply" in sys.argv and not b:
        raise SystemExit("--apply needs --backup=FOLDER (outside the repository)")
    main("--apply" in sys.argv, Path(b or ".").expanduser())
