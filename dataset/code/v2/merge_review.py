"""Merge reviewed graphs into v3/reviewed or v3/expansion IN PLACE and keep the document level valid.

    venv/bin/python dataset/code/v2/merge_review.py FILE.jsonl --note="..." [--apply --backup=FOLDER]

FILE: one {"id", "graph"[, "base"]} per line (ids of v3 and of the expansion can be mixed). With "base" (the graph the
reviewer saw) a sentence that has changed since is refused. A graph must decode, have no loop, no new gate issue and valid
variable names. Alignments of removed nodes are dropped; a new node is aligned to the only free word that starts like
its concept. Document level of each changed document: links of removed events are dropped, every event goes to its DL2
anchor (a new or moved link takes the relation of temporal_relation.py and is listed in `temporal_added` as "classifier"),
a new event takes the conceiver of its anchor when both are in one sentence, and strengths follow DL6.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from apply_lemma00_sent import why_bad  # noqa: E402
import doc_fix_rules as F  # noqa: E402
import doc_skeleton as SK  # noqa: E402
import export_doc_umr as X  # noqa: E402
import temporal_relation as TR  # noqa: E402
from fix_abstract_arg0 import define_first  # noqa: E402

D = HERE.parents[2] / "dataset/data/v3"
FILES = [("v3", D / "reviewed", "sent_id", "doclevel", 4), ("expansion", D / "expansion/model_output", "uid", "annotation", -1)]


def same(a, b):
    return set(penman.decode(a).triples) == set(penman.decode(b).triples)


def align(s, new, added):
    al = {v: x for v, x in (s.get("alignment") or {}).items() if v in new}
    words = s.get("words") or s.get("tokens") or []
    used = {i for x in al.values() if x and x[0] for i in range(x[0], x[1] + 1)}
    for v in added:
        stem = re.sub(r"-\d\d$", "", new[v]).lower()[:5]
        hit = [i for i, w in enumerate(words, 1) if i not in used and len(stem) > 2 and str(w).lower().startswith(stem)]
        al[v] = [hit[0], hit[0]] if len(hit) == 1 else [0, 0]
        used.update(hit if len(hit) == 1 else [])
    return al


def fix_doc(doc, a, N, rel, log):
    events, _ = F.strengths(doc)
    nodes = set(N[doc])
    sk = {x["event"]: x for x in SK.skeleton(doc)}
    over = {o["event"] for o in a.get("anchor_overrides", []) if o.get("reason")}
    old = {t["event"]: t for t in a["temporal"]}
    out, by = [], dict(a.get("temporal_added", {}))
    for e, x in sk.items():
        if not x.get("anchor"):
            continue
        t = old.get(e)
        if t and (t["other"] == x["anchor"] or (e in over and t["other"] in events)):
            out.append(t)
            continue
        r, _ = rel().predict(doc, x, N[doc])
        out.append({"event": e, "rel": r, "other": x["anchor"]})
        by[e] = "classifier"
        log["temporal links moved" if t else "temporal links added"] += 1
    keep = {t["event"]: i for i, t in enumerate(a["temporal"])}
    a["temporal"] = sorted(out, key=lambda t: keep.get(t["event"], 10**6))
    a["anchor_overrides"] = [o for o in a["anchor_overrides"] if o["event"] in {t["event"] for t in out}] if "anchor_overrides" in a else None
    if a["anchor_overrides"] is None:
        del a["anchor_overrides"]
    by = {e: h for e, h in by.items() if e in sk}
    if by:
        a["temporal_added"] = by
    plain = {m["event"]: m for m in a["modal"] if not m.get("conceiver") and m["event"] in events}
    ok = {"author", "null-conceiver"} | (nodes - events)
    for e in sk:
        if e not in plain:
            z = plain.get(sk[e].get("anchor"), {})
            here = z and re.match(r"s\d+", z["event"])[0] == re.match(r"s\d+", e)[0]
            plain[e] = {"source": z["source"] if here else "author", "strength": F.strengths(doc)[1][e] or "full-affirmative", "event": e}
            log["modal links added"] += 1
    for m in plain.values():
        if m["source"] not in ok:
            m["source"] = "author"
    used = {m["source"] for m in plain.values()} - {"author"}
    conc = {m["event"]: m for m in a["modal"] if m.get("conceiver")}
    todo = list(used)
    while todo:
        p = conc.get(todo.pop(), {}).get("source", "author")
        if p != "author" and p not in used:
            used.add(p)
            todo.append(p)
    a["modal"] = list(plain.values()) + [m for c, m in conc.items() if c in used]
    for k, good in (("coref", nodes - events), ("same_event", nodes)):   # a chain may join an event and a noun (intrude-01, incident)
        a[k] = [c for c in ([v for v in c if v in good] for c in a[k]) if len(c) > 1]
    main_of = {}
    for x in sk.values():
        if x["main"]:
            main_of.setdefault(re.match(r"s\d+", x["event"])[0], x["event"])
    for r in a["relations"]:
        for q in ("from", "to"):
            if r[q] not in events:
                r[q] = main_of.get(re.match(r"s\d+", r[q])[0])
    a["relations"] = [r for r in a["relations"] if r["from"] and r["to"]]
    a["modal"] = F.fix(doc, a)[0]["modal"]


def main(path, note, apply, backup):
    todo = {r["id"]: r for r in map(json.loads, open(path))}
    model = []

    def rel():
        if not model:
            model.append(TR.Relations())
        return model[0]
    if apply:
        backup.mkdir(parents=True)
    for name, folder, key, field, indent in FILES:
        S = [json.loads(x) for x in open(folder / "sentences.jsonl")]
        mine = [s for s in S if s[key] in todo]
        if not mine:
            continue
        log, docs_changed, refused = collections.Counter(), set(), []
        for s in mine:
            r, old = todo[s[key]], s["graph"]
            try:
                new = penman.format(penman.parse(define_first(r["graph"])), indent=indent)
            except Exception as e:
                refused.append((s[key], f"does not decode: {e}"))
                continue
            if same(old, new):
                log["already so"] += 1
                continue
            why = "the graph changed since the review" if r.get("base") and not same(r["base"], old) else why_bad(old, new)
            if why:
                refused.append((s[key], why))
                continue
            vo = {v for v, _, _ in penman.decode(old).instances()}
            vn = {v: str(c) for v, _, c in penman.decode(new).instances()}
            s["graph"], s["alignment"] = new, align(s, vn, [v for v in vn if v not in vo])
            if name == "v3":
                ch = s.get("v3_changes") or []
                s["v3_changes"] = ([ch] if isinstance(ch, str) else ch) + [note]
            else:
                s.setdefault("reviews", []).append(note)
            docs_changed.add(s["doc_id"])
            log["graphs changed"] += 1
        F.V._V2_CACHE.clear()
        for s in S:
            if s["doc_id"] in docs_changed:
                F.V._V2_CACHE.setdefault(s["doc_id"], []).append((int(s[key].split("-s")[1]), s["text"], s["graph"]))
        N = TR.nodes_of([s for s in S if s["doc_id"] in docs_changed], key)
        docs = [json.loads(x) for x in open(folder / "documents.jsonl")]
        problems = {}
        for d in docs:
            if d["doc_id"] in docs_changed:
                fix_doc(d["doc_id"], d[field], N, rel, log)
                p = problems[d["doc_id"]] = F.VAL.validate(d["doc_id"], d[field])
                if p:
                    print("  problems", d["doc_id"], p[:4])
        print(name, dict(log), "| refused", len(refused), "| documents", len(docs_changed), "| validator problems", sum(map(len, problems.values())))
        for x in refused:
            print("  refused", *x)
        if not apply:
            continue
        for f in ("sentences", "documents"):
            shutil.copy2(folder / f"{f}.jsonl", backup / f"{name}_{f}.jsonl")
        if name == "expansion":
            al = {}
            for s in S:
                if s["doc_id"] in docs_changed:
                    al.setdefault(s["doc_id"], {})[int(s[key].split("-s")[1])] = (s["words"], {v: tuple(x) for v, x in s["alignment"].items()})
            for d in docs:
                if d["doc_id"] not in docs_changed:
                    continue
                a, p, buf = d[field], problems[d["doc_id"]], io.StringIO()
                with contextlib.redirect_stdout(buf):
                    X.render(d["doc_id"], a, aligned=al[d["doc_id"]])
                d["problems"], d["n_problems"] = p, len(p)
                d["n_links"] = {k: len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked"}
                d["umr_txt"] = (d["umr_txt"].split("\n# validator problems", 1)[0] + f"\n# validator problems of the document-level links: {len(p)}\n"
                                + "".join(f"#   {q}\n" for q in p[:20]) + buf.getvalue())
        for f, R in (("sentences", S), ("documents", docs)):
            with open(folder / f"{f}.jsonl", "w") as h:
                h.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in R)


if __name__ == "__main__":
    opt = {x.split("=", 1)[0][2:]: x.split("=", 1)[1] for x in sys.argv if x.startswith("--") and "=" in x}
    if "--apply" in sys.argv and "backup" not in opt:
        raise SystemExit("--apply needs --backup=FOLDER (outside the repository)")
    main(sys.argv[1], opt["note"], "--apply" in sys.argv, Path(opt.get("backup", ".")).expanduser())
