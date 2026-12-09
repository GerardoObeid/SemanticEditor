"""Renumber the corpus documents so the ids are contiguous: d0000 ... d<N-1>, in the order of the
current ids (the first set stays first,
then the long set). Today the ids have gaps (36 removed documents) and a jump (d0419 -> d1000).
Sentence ids keep their number inside the
document (d0007-s012 -> d0006-s012), so only the document part changes.

    venv/bin/python dataset/code/parse/renumber_corpus.py             # DRY RUN (default): prints the plan and checks it, writes nothing
    venv/bin/python dataset/code/parse/renumber_corpus.py --apply     # does it (refused while a parse is running)

What is rewritten (everything that carries a document id of the NEW corpus), under dataset/:
    corpus/raw.jsonl        doc_id -> new id; the old id is kept in `orig_doc_id`
    corpus/removed.jsonl    doc_id -> `orig_doc_id` (these documents have no new id; their old ids
    would now clash with new ones)
    corpus/id_map.json      NEW: old id -> new id, plus the removed ids
    data/parse_v2/splits.jsonl    doc_id, sentence ids          (the text hashes do not change, so
    nothing is parsed again)
    data/parse_v2/ledger.jsonl    doc_id, sent_id, parent, children, flags chunk_of:...
    (`reused_from` points to runs/main and is NOT changed)
    data/parse_v2/docs/*.txt      renamed, and the doc_id / sent_id / chunk_of fields in their
    header lines
    data/parse_v2/log.txt, data/parse_v2/redo.txt   the ids in them
NOT touched on purpose: corpus/downloads/ (the downloaded texts, original ids),
runs/main/ and pipeline/ (the old run: archive),
doc_status.jsonl (describes the first set by its original ids). id_map.json translates between the
two numberings.

Safety (there is no git here):
  * the whole result is built and checked in memory first (bijective and order-preserving map; every
    id resolves; reversing the renaming
    gives back exactly the original records, line by line); any failure stops before a file is
    touched;
  * --apply refuses if data/parse_v2/run.lock exists (a parse is active, or was killed: remove the lock yourself if you are sure none is running);
  * the originals are COPIED (files) or MOVED (docs/) to _backup_renumber/<timestamp>/ before
    anything is replaced; nothing is deleted;
  * it is idempotent: with contiguous ids already, it says "nothing to do".
After --apply, build_corpus.py refuses to overwrite corpus/ (it would bring back the old ids and no longer match data/parse_v2).
"""

import argparse, json, os, re, shutil, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC = re.compile(r"^d(\d+)$")
SENT = re.compile(r"^(d\d+)((?:-s\d+)(?:\.\d+)*)$")
SENT_IN_TEXT = r"d\d+-s\d+(?:\.\d+)*"


def read_jsonl(path, tolerate_partial_last=False):
    """-> list of (record, raw_line). A half-written last line (a parse was killed) is ignored only
    when tolerated."""
    out, warn = [], 0
    data = Path(path).read_text(encoding="utf-8").split("\n")
    ends_clean = data[-1] == ""
    lines = [l for l in data if l.strip()]
    for i, l in enumerate(lines):
        try:
            out.append((json.loads(l), l))
        except json.JSONDecodeError:
            if i == len(lines) - 1 and not ends_clean and tolerate_partial_last:
                warn = 1
                break
            sys.exit(
                f"{path}: line {i + 1} is not valid JSON (a half-written last line? run generate_graphs.py once, it repairs the ledger, or fix it)"
            )
    return out, warn


def dump(rec):
    return json.dumps(rec, ensure_ascii=False)


def tsent(x, m):
    g = SENT.match(x)
    if not g or g.group(1) not in m:
        raise KeyError(f"sentence id {x!r} has no document in the map")
    return m[g.group(1)] + g.group(2)


def t_ledger(r, m):
    r = dict(r)
    r["doc_id"] = m[r["doc_id"]]
    r["sent_id"] = tsent(r["sent_id"], m)
    if "parent" in r:
        r["parent"] = tsent(r["parent"], m)
    if "children" in r:
        r["children"] = [tsent(c, m) for c in r["children"]]
    if "flags" in r:
        r["flags"] = [
            ("chunk_of:" + tsent(f[len("chunk_of:") :], m)) if f.startswith("chunk_of:") else f
            for f in r["flags"]
        ]
    return r  # `reused_from` (runs/main ids) stays as it is


def t_split(r, m):
    r = dict(r)
    r["doc_id"] = m[r["doc_id"]]
    r["sentences"] = [{**s, "id": tsent(s["id"], m)} for s in r["sentences"]]
    return r


def t_docfile(txt, m):
    """Only the header lines carry ids: `# document :: doc_id = ...` and `# meta-info :: sent_id =
    ... :: doc_id = ... :: flags = ...chunk_of:ID`."""
    out = []
    for line in txt.split("\n"):
        if line.startswith("# document ::") or line.startswith("# meta-info ::"):
            line = re.sub(r"\bdoc_id = (\S+)", lambda g: "doc_id = " + m[g.group(1)], line)
            line = re.sub(r"\bsent_id = (\S+)", lambda g: "sent_id = " + tsent(g.group(1), m), line)
            line = re.sub(
                r"chunk_of:(" + SENT_IN_TEXT + ")",
                lambda g: "chunk_of:" + tsent(g.group(1), m),
                line,
            )
        out.append(line)
    return "\n".join(out)


LOG = re.compile(r"^(\[[^\]]*\] )(" + SENT_IN_TEXT + r")(.*)$")


def t_log(txt, m):
    out, skipped = [], 0
    for line in txt.split("\n"):
        g = LOG.match(line)
        if g and SENT.match(g.group(2)).group(1) in m:
            line = g.group(1) + tsent(g.group(2), m) + g.group(3)
        elif g:
            skipped += 1
        out.append(line)
    return "\n".join(out), skipped


def t_redo(txt, m):
    out = []
    for line in txt.split("\n"):
        if line.strip() and not line.startswith("#"):
            a, *rest = line.split("\t")
            line = "\t".join([tsent(a, m)] + rest)
        out.append(line)
    return "\n".join(out)


def inverse(m):
    return {v: k for k, v in m.items()}


def build(base, run_rel, tolerate_partial):
    """-> dict with the plan, the new content of every file (in memory) and the notes. Raises
    SystemExit on any inconsistency."""
    corpus, rd = base / "corpus", base / run_rel
    rows, _ = read_jsonl(corpus / "raw.jsonl")
    ids = sorted((r["doc_id"] for r, _ in rows), key=lambda x: int(DOC.match(x).group(1)))
    if len(ids) != len(set(ids)):
        sys.exit("corpus/raw.jsonl has duplicate doc_id")
    width = max(4, len(str(len(ids) - 1)))
    new_ids = [f"d{i:0{width}d}" for i in range(len(ids))]
    m = dict(zip(ids, new_ids))
    plan = {
        "documents": len(ids),
        "changed": sum(a != b for a, b in m.items()),
        "first_changed": next(((a, b) for a, b in m.items() if a != b), None),
        "map": m,
    }
    if not plan["changed"]:
        return {"plan": plan, "nothing": True}
    inv = inverse(m)
    files, notes = {}, []  # files: relative path -> new text ; docs handled separately

    # corpus/raw.jsonl: new id first, old id kept
    raw_new = []
    for r, _ in rows:
        orig = r.get("orig_doc_id", r["doc_id"])
        rest = {k: v for k, v in r.items() if k not in ("doc_id", "orig_doc_id")}
        raw_new.append({"doc_id": m[r["doc_id"]], "orig_doc_id": orig, **rest})
    raw_new.sort(key=lambda r: r["doc_id"])
    files["corpus/raw.jsonl"] = "\n".join(dump(r) for r in raw_new) + "\n"
    orig_of = {r["doc_id"]: r["orig_doc_id"] for r in raw_new}

    removed = []
    if (corpus / "removed.jsonl").exists():
        rem, _ = read_jsonl(corpus / "removed.jsonl")
        for r, _ in rem:
            removed.append(
                {"orig_doc_id": r["doc_id"], **{k: v for k, v in r.items() if k != "doc_id"}}
                if "doc_id" in r
                else r
            )
        files["corpus/removed.jsonl"] = "\n".join(dump(r) for r in removed) + "\n"
    files["corpus/id_map.json"] = (
        json.dumps(
            {
                "scheme": "contiguous d0000..d<N-1> in the order of the previous ids; sentence ids keep their number (d0007-s012 -> d0006-s012)",
                "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                "documents": len(ids),
                "map": {orig_of[new]: new for new in new_ids},
                "removed": [r["orig_doc_id"] for r in removed],
            },
            indent=1,
        )
        + "\n"
    )

    docs = {}
    if rd.exists():
        sp, _ = read_jsonl(rd / "splits.jsonl")
        sp_new = [t_split(r, m) for r, _ in sp]
        for (r, _), n in zip(sp, sp_new):
            assert t_split(n, inv) == r, "splits round trip"
        files[f"{run_rel}/splits.jsonl"] = (
            "\n".join(dump(r) for r in sorted(sp_new, key=lambda r: r["doc_id"])) + "\n"
        )
        led, warn = read_jsonl(rd / "ledger.jsonl", tolerate_partial)
        if warn:
            notes.append(
                "ledger: a half-written last line was ignored in this dry run (a parse is writing); --apply would refuse"
            )
        fmt_noise = sum(dump(r) != raw for r, raw in led)
        if fmt_noise:
            notes.append(
                f"ledger: {fmt_noise} lines would be re-formatted besides the ids (harmless, but unexpected)"
            )
        led_new = [t_ledger(r, m) for r, _ in led]
        for (r, _), n in zip(led, led_new):
            assert t_ledger(n, inv) == r, "ledger round trip"
        known = {s["id"] for d in sp_new for s in d["sentences"]}
        kids = {c for n in led_new for c in n.get("children", [])}
        for n in led_new:
            assert n["sent_id"].startswith(n["doc_id"] + "-s"), n["sent_id"]
            assert (
                n["sent_id"] in known or n.get("parent") in known
            ), f"ledger id {n['sent_id']} is not in the splits"
            assert "parent" not in n or n["parent"] in known
        assert all(c.rsplit(".", 1)[0] in known for c in kids)
        files[f"{run_rel}/ledger.jsonl"] = "\n".join(dump(n) for n in led_new) + "\n"
        for name in ("log.txt", "redo.txt"):
            p = rd / name
            if p.exists():
                txt = p.read_text(encoding="utf-8")
                new, skipped = t_log(txt, m) if name == "log.txt" else (t_redo(txt, m), 0)
                inv_txt = t_log(new, inv)[0] if name == "log.txt" else t_redo(new, inv)
                assert inv_txt == txt or skipped, f"{name} round trip"
                if skipped:
                    notes.append(
                        f"log.txt: {skipped} lines name a document that is not in the corpus; left unchanged"
                    )
                files[f"{run_rel}/{name}"] = new
        if (rd / "docs").exists():
            for p in sorted((rd / "docs").glob("*.txt")):
                if p.stem not in m:
                    sys.exit(f"{p} is a document file of an id that is not in corpus/raw.jsonl")
                txt = p.read_text(encoding="utf-8")
                new = t_docfile(txt, m)
                assert t_docfile(new, inv) == txt, f"{p.name} round trip"
                head = new.split("\n", 1)[0]
                assert (
                    f"doc_id = {m[p.stem]} " in head + " "
                ), f"{p.name}: header does not carry the new id"
                docs[m[p.stem] + ".txt"] = new
    assert (
        len(set(m.values())) == len(m) and list(m.values()) == new_ids
    ), "map is not bijective / order-preserving"
    return {
        "plan": plan,
        "files": files,
        "docs": docs,
        "notes": notes,
        "run_rel": run_rel,
        "lock": (rd / "run.lock") if rd.exists() else None,
    }


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--apply", action="store_true", help="do it (default: dry run)")
    ap.add_argument(
        "--run",
        default="data/parse_v2",
        help="run folder to renumber with the corpus, relative to dataset/",
    )
    ap.add_argument(
        "--base", default=str(HERE.parents[1]), help="dataset folder (only for testing on a copy)"
    )
    a = ap.parse_args()
    base = Path(a.base).resolve()
    b = build(base, a.run, tolerate_partial=not a.apply)
    p = b["plan"]
    if b.get("nothing"):
        print(f"nothing to do: the {p['documents']} document ids are already contiguous")
        return
    ex = [(k, v) for k, v in p["map"].items() if k != v]
    print(
        f"{p['documents']} documents -> d0000 ... {list(p['map'].values())[-1]} | {p['changed']} ids change (first: {ex[0][0]} -> {ex[0][1]})"
    )
    for k, v in ex[:3] + [x for x in ex if x[0] in ("d0419", "d1000", "d1105")]:
        print(f"   {k} -> {v}")
    print(
        "checks passed: map bijective and order-preserving; every id resolves; the reverse renaming restores every record exactly"
    )
    print(
        f"files to rewrite: {len(b['files'])} ({', '.join(sorted(b['files']))}) + {len(b['docs'])} document files in {a.run}/docs"
    )
    for n in b["notes"]:
        print("note:", n)
    lock = b["lock"]
    if lock is not None and lock.exists():
        print(
            f"BLOCKED for --apply: {lock} exists (a parse is running, or was killed; remove it only if you are sure none is running)"
        )
    if not a.apply:
        print("dry run: nothing was written. Run again with --apply to do it.")
        return
    if lock is not None and lock.exists():
        sys.exit(1)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    stage, backup = base / "_renumber_staging", base / "_backup_renumber" / stamp
    if stage.exists():
        sys.exit(f"{stage} exists from an earlier attempt: look at it and move it away, then rerun")
    for rel, txt in b["files"].items():  # 1. everything is written next to its target first
        (stage / rel).parent.mkdir(parents=True, exist_ok=True)
        (stage / rel).write_text(txt, encoding="utf-8")
    if b["docs"]:
        (stage / a.run / "docs").mkdir(parents=True, exist_ok=True)
        for name, txt in b["docs"].items():
            (stage / a.run / "docs" / name).write_text(txt, encoding="utf-8")
    for rel in b["files"]:  # 2. originals are copied / moved to the backup, never deleted
        src = base / rel
        if src.exists():
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, backup / rel)
    docs_dir = base / a.run / "docs"
    if b["docs"] and docs_dir.exists():
        (backup / a.run).mkdir(parents=True, exist_ok=True)
        os.replace(docs_dir, backup / a.run / "docs")
    for rel in b["files"]:  # 3. swap
        os.replace(stage / rel, base / rel)
    if b["docs"]:
        os.replace(stage / a.run / "docs", docs_dir)
    for d in sorted(
        stage.rglob("*"), key=lambda x: -len(x.parts)
    ):  # staging is empty now: remove the empty folders only
        if d.is_dir():
            d.rmdir()
    stage.rmdir()
    print(
        f"done. Originals are in {backup} (copied files, and the old docs/ folder moved). Translation old -> new: corpus/id_map.json"
    )
    print(
        f"To go back: copy the files of {backup} over their places and move {backup / a.run / 'docs'} back to {a.run}/docs (the new docs/ must be moved away first)."
    )


if __name__ == "__main__":
    main()
