"""Modal links of the document level, v3/reviewed and v3/expansion, IN PLACE (2026-12-17). Rules DL3 and DL6.

    venv/bin/python dataset/code/v2/fix_modal_links.py [--apply --backup=FOLDER]

  several links   identical copies are dropped; with two different conceivers the one whose content the event belongs
                  to stays (CHOOSE: read one by one; `author` for what is not inside a reported content)
  event source    a source must be an entity, author or null-conceiver: SOURCE gives the speaker
  strength        the sentence graph's value wins (DL6); an event without one gets the document's value written
                  back, or full-affirmative (all plain assertions, read one by one)
  no link         (author, strength of the graph); an event with no temporal link either is anchored by DL2
  conceivers      one link each from author; a conceiver that is the source of nothing is dropped
Links of the excluded sentences (source damaged) stay: those sentences keep their graph and their links.
"""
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
CHOOSE = {  # (doc, event): conceiver; every other pair with author -> author
    ("d0668", "s6d2"): "s6p", ("d0775", "s3e"): "s3p", ("d0012", "s11a2"): "s11o", ("d0012", "s11r2"): "s11o", ("d0374", "s6w"): "s6p",
    ("d0374", "s8s"): "s8p", ("d0211", "s1m2"): "s1p", ("d0038", "s6s2"): "null-conceiver", ("d0491", "s39f3"): "s39p", ("d0893", "s5w"): "s5p",
    ("d1064", "s31e2"): "s31p2", ("d1064", "s31i"): "s31p2", ("d1064", "s31p4"): "s31p2", ("d1064", "s31r"): "s31p2", ("d1064", "s31u"): "s31p2",
    ("d1064", "s31d"): "s31p2", ("d1032", "s3i2"): "s3p", ("d0816", "s3w2"): "s3p", ("d0101", "s7i"): "null-conceiver", ("d0401", "s5c2"): "s5g",
    ("d0434", "s8s2"): "s8p", ("d0452", "s13h2"): "s13p", ("d0452", "s13i2"): "s13p", ("d0452", "s13t"): "s13p", ("d0452", "s13v2"): "s13p",
    ("d0387", "s22s2"): "s22p", ("d0460", "s22d"): "s22u", ("d0460", "s22e2"): "s22u", ("d0460", "s22i"): "s22u", ("d0445", "s35c"): "s35p",
    ("d0394", "s30p5"): "s30p",
}
SOURCE = {("d0087", "s12s"): "s12b", ("d0161", "s21s"): "s18p", ("d0888", "s16s"): "s16p", ("d0764", "s19p2"): "author", ("d0809", "s10p2"): "s10t",
          ("d0044", "s19t4"): "author", ("d0480", "s18w"): "null-conceiver", ("d0447", "s18s3"): "null-conceiver"}
TEMPORAL = {("d0059", "s1b"): "before"}  # born before dying; the rest overlap


def one_link(doc, modal, events, seen, log):
    plain, conc = {}, {}
    order = []
    for m in modal:
        if m.get("conceiver"):
            conc.setdefault(m["event"], m)
            continue
        src = m["source"]
        if src in events and (doc, src) in SOURCE:
            m = {**m, "source": SOURCE[doc, src]}
            log["source was an event"] += 1
        if m["event"] not in plain:
            order.append(m["event"])
        plain.setdefault(m["event"], []).append(m)
    out = []
    for e in order:
        ms = plain[e]
        srcs = {m["source"] for m in ms}
        if len(ms) > 1:
            log["several links"] += 1
        want = ms[0]["source"] if len(srcs) == 1 else CHOOSE.get((doc, e), "author")
        if len(srcs) > 1:
            seen.append((doc, e, sorted(srcs), want))
        out.append({**next((m for m in ms if m["source"] == want), ms[0]), "source": want})
    used = {m["source"] for m in out} - {"author"}
    todo = list(used)
    while todo:  # a conceiver's own parent is used too
        p = conc.get(todo.pop(), {}).get("source", "author")
        if p != "author" and p not in used:
            used.add(p)
            todo.append(p)
    keep = [m for c, m in conc.items() if c in used and c not in events]
    log["conceiver dropped"] += len([m for m in modal if m.get("conceiver")]) - len(keep)
    return out + keep


def main(apply, backup):
    files = [("v3", D / "reviewed", "sent_id", "doclevel"), ("expansion", D / "expansion/model_output", "uid", "annotation")]
    if apply:
        backup.mkdir(parents=True)
    for name, folder, key, field in files:
        S = [json.loads(x) for x in open(folder / "sentences.jsonl")]
        docs = [json.loads(x) for x in open(folder / "documents.jsonl")]
        log = {k: 0 for k in ("source was an event", "several links", "conceiver dropped", "strength written in graph", "strength set from graph",
                              "modal link added", "temporal link added")}
        seen, changed, rows = [], set(), {}
        doc_value = {(d["doc_id"], m["event"]): m["strength"] for d in docs for m in reversed(d[field]["modal"]) if not m.get("conceiver")}

        def cache():
            F.V._V2_CACHE.clear()
            for s in S:
                rows[s[key]] = s
                F.V._V2_CACHE.setdefault(s["doc_id"], []).append((int(s[key].split("-s")[1]), s["text"], s["graph"]))
        cache()
        for d in docs:
            for e, st in F.strengths(d["doc_id"])[1].items():
                if st:
                    continue
                n = int(re.match(r"s(\d+)", e)[1])
                s = rows[f"{d['doc_id']}-s{n:03d}"]
                if s.get("excluded"):
                    continue
                v = doc_value.get((d["doc_id"], e), "full-affirmative")
                # right after the :aspect of this node: the first one at its own depth
                i = s["graph"].index(f"({e} / ")
                depth, j, quoted = 0, i, False
                while True:
                    c = s["graph"][j]
                    quoted ^= c == '"'
                    if not quoted:
                        depth += (c == "(") - (c == ")")
                        if depth == 1 and s["graph"].startswith(":aspect ", j):
                            break
                    j += 1
                    assert depth > 0, (s[key], e)
                end = re.compile(r":aspect [a-z]+").match(s["graph"], j).end()
                lead = re.search(r"\s+$", s["graph"][:j])[0]
                s["graph"] = s["graph"][:end] + f"{lead}:modal-strength {v}" + s["graph"][end:]
                log["strength written in graph"] += 1
                print("  graph strength", s[key], e, v)
        cache()
        for d in docs:
            doc, a = d["doc_id"], d[field]
            before, modal0 = json.dumps(a, sort_keys=True), a["modal"]
            events, st = F.strengths(doc)
            a["modal"] = one_link(doc, a["modal"], events, seen, log)
            fixed, fl = F.fix(doc, a)
            a["modal"] = fixed["modal"]
            log["strength set from graph"] += fl["dl6_strength_set"]
            log["modal link added"] += fl["dl3_missing_added"]
            if fl["dl3_missing_added"]:
                have = {t["event"] for t in a["temporal"]}
                new = {m["event"] for m in a["modal"][-fl["dl3_missing_added"] - fl["dl3_conceiver_linked"]:]}
                for x in SK.skeleton(doc):
                    if x["event"] in new - have and x.get("anchor"):
                        a["temporal"].append({"event": x["event"], "rel": TEMPORAL.get((doc, x["event"]), "overlap"), "other": x["anchor"]})
                        log["temporal link added"] += 1
                        print("  temporal", doc, a["temporal"][-1])
            if sorted(json.dumps(m, sort_keys=True) for m in a["modal"]) == sorted(json.dumps(m, sort_keys=True) for m in modal0):
                a["modal"] = modal0  # same links: keep the order
            if json.dumps(a, sort_keys=True) != before:
                changed.add(doc)
        print(name, "documents changed", len(changed), log)
        for x in seen:
            print("   chosen", *x)
        assert not (name == "expansion" and set(CHOOSE) - {x[:2] for x in seen}), set(CHOOSE) - {x[:2] for x in seen}
        if not apply:
            continue
        for f in ("sentences", "documents"):
            shutil.copy2(folder / f"{f}.jsonl", backup / f"{name}_{f}.jsonl")
        if name == "expansion":
            al = {}
            for s in S:
                al.setdefault(s["doc_id"], {})[int(s[key].split("-s")[1])] = (s["words"], {v: tuple(x) for v, x in s["alignment"].items()})
            for d in docs:
                if d["doc_id"] not in changed and not log["strength written in graph"]:
                    continue
                a = d[field]
                P = F.VAL.validate(d["doc_id"], a)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    X.render(d["doc_id"], a, aligned=al[d["doc_id"]])
                d["problems"], d["n_problems"] = P, len(P)
                d["n_links"] = {k: len(v) for k, v in a.items() if isinstance(v, list) and k != "rel_unchecked"}
                head = [x for x in d["umr_txt"].split("\n# validator problems", 1)[0].split("\n")]
                d["umr_txt"] = "\n".join(head) + f"\n# validator problems of the document-level links: {len(P)}\n" + "".join(f"#   {p}\n" for p in P[:20]) + buf.getvalue()
        for f, R in (("sentences", S), ("documents", docs)):
            with open(folder / f"{f}.jsonl", "w") as h:
                h.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in R)


if __name__ == "__main__":
    bk = next((Path(x.split("=", 1)[1]).expanduser() for x in sys.argv if x.startswith("--backup=")), None)
    if "--apply" in sys.argv and not bk:
        raise SystemExit("--apply needs --backup=FOLDER (outside the repository)")
    main("--apply" in sys.argv, bk)
