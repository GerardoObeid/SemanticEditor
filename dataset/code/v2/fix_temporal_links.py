"""Complete and clean the temporal links (DL2) of v3/reviewed and v3/expansion, IN PLACE (2026-12-17).

    venv/bin/python dataset/code/v2/fix_temporal_links.py --decisions=FILE [--apply --backup=FOLDER]

FILE: {"v3": [...], "expansion": [...]} with {doc, event, anchor, rel, how}. The anchor is doc_skeleton.py's; the relation comes
from a classifier trained on v3 when it was at least 0.8 sure (89% right on v3 by cross-validation), from a Sonnet
agent otherwise. `how` is kept in annotation["temporal_added"]. Also: links of nodes that are not events, links of the
root, and repeated links are dropped, and the few DL4, DL7 and DL8 leftovers are cleaned.
"""
import collections
import contextlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doc_fix_rules as F  # noqa: E402
import doc_skeleton as SK  # noqa: E402
import export_doc_umr as X  # noqa: E402

D = HERE.parents[2] / "dataset/data/v3"
REPEATED = {("d1043", "s12c2"): "after", ("d0442", "s21m3"): "overlap", ("d0339", "s8u"): "overlap"}  # two relations given
DL7_TO = {("d0683", "s5e"): "s5", ("d0392", "s36f2"): "s36"}  # cause/contrast links of a non-event: the sentence's main event


def arg(name):
    return next((Path(x.split("=", 1)[1]).expanduser() for x in sys.argv if x.startswith(f"--{name}=")), None)


def main(apply, decisions, backup):
    todo = json.load(open(decisions))
    if apply:
        backup.mkdir(parents=True)
    for name, folder, key, field in (("v3", D / "reviewed", "sent_id", "doclevel"), ("expansion", D / "expansion/model_output", "uid", "annotation")):
        S = [json.loads(x) for x in open(folder / "sentences.jsonl")]
        docs = [json.loads(x) for x in open(folder / "documents.jsonl")]
        F.V._V2_CACHE.clear()
        for s in S:
            F.V._V2_CACHE.setdefault(s["doc_id"], []).append((int(s[key].split("-s")[1]), s["text"], s["graph"]))
        new = collections.defaultdict(dict)
        for x in todo[name]:
            new[x["doc"]][x["event"]] = x
        log, p0, p1, changed = collections.Counter(), 0, 0, 0
        for d in docs:
            doc, a = d["doc_id"], d[field]
            before = json.dumps(a, sort_keys=True)
            p0 += len(F.VAL.validate(doc, a))
            sk = {x["event"]: x for x in SK.skeleton(doc)}
            main_of = {}
            for x in sk.values():
                if x["main"]:
                    main_of.setdefault(re.match(r"s\d+", x["event"])[0], x["event"])
            out, seen = [], set()
            for t in a["temporal"]:
                e = t["event"]
                if e not in sk:
                    log["not an event"] += 1
                elif sk[e].get("anchor") is None and name == "expansion":
                    log["link of the root"] += 1
                elif e in seen:
                    log["repeated"] += 1
                else:
                    seen.add(e)
                    if e in new[doc]:
                        x = new[doc].pop(e)
                        log["re-anchored"] += 1
                        t = {**t, "rel": x["rel"], "other": x["anchor"]}
                    elif (doc, e) in REPEATED:
                        t = {**t, "rel": REPEATED[doc, e]}
                    out.append(t)
            added = {}
            for e, x in new[doc].items():
                assert sk[e]["anchor"] == x["anchor"], (doc, e)
                out.append({"event": e, "rel": x["rel"], "other": x["anchor"]})
                added[e] = x["how"]
            log["added"] += len(added)
            a["temporal"] = out
            if added:
                a["temporal_added"] = added
            if name == "expansion":
                events, _ = F.strengths(doc)
                nodes = {n[0] for _, _, g in F.V.load_doc(doc) for n in F.V.nodes_of(g)}
                for k, ok in (("coref", lambda v: v in nodes and v not in events), ("same_event", lambda v: v in events)):
                    bad = sum(not ok(v) for c in a[k] for v in c)
                    if bad:
                        log[k + " members dropped"] += bad
                        a[k] = [c for c in ([v for v in c if ok(v)] for c in a[k]) if len(c) > 1]
                for r in a["relations"]:
                    for q in ("from", "to"):
                        if (doc, r[q]) in DL7_TO:
                            r[q] = main_of[DL7_TO[doc, r[q]]]
                            log["relation moved to the main event"] += 1
            p = F.VAL.validate(doc, a)
            p1 += len(p)
            if p and name == "expansion":
                print("  left", doc, p[:3])
            changed += json.dumps(a, sort_keys=True) != before
            d["_p"] = p
        print(name, "documents changed", changed, dict(log), "| validator", p0, "->", p1)
        if not apply:
            continue
        shutil.copy2(folder / "documents.jsonl", backup / f"{name}_documents.jsonl")
        if name == "expansion":
            al = {}
            for s in S:
                al.setdefault(s["doc_id"], {})[int(s[key].split("-s")[1])] = (s["words"], {v: tuple(x) for v, x in s["alignment"].items()})
            for d in docs:
                a, p = d[field], d["_p"]
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    X.render(d["doc_id"], a, aligned=al[d["doc_id"]])
                d["problems"], d["n_problems"] = p, len(p)
                d["n_links"] = {k: len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked"}
                d["umr_txt"] = (d["umr_txt"].split("\n# validator problems", 1)[0] + f"\n# validator problems of the document-level links: {len(p)}\n"
                                + "".join(f"#   {q}\n" for q in p[:20]) + buf.getvalue())
        with open(folder / "documents.jsonl", "w") as h:
            h.writelines(json.dumps({k: v for k, v in d.items() if k != "_p"}, ensure_ascii=False) + "\n" for d in docs)


if __name__ == "__main__":
    if "--apply" in sys.argv and not arg("backup"):
        raise SystemExit("--apply needs --backup=FOLDER (outside the repository)")
    main("--apply" in sys.argv, arg("decisions"), arg("backup"))
