"""Build OUR gold: a few documents whose sentence graphs share one structure and are checked by a
person.

  prepare  conform (deterministic rules, conform.py) -> corrector gpt-4.1-mini (aspect + repair,
  standardize.process) -> checker gate
           -> judge glm-5.3-flash (notes only, it decides nothing) -> one review file per document:
           out/ours_gold/review/<doc>.txt
  ingest   reads the review files: ACTION ok = accept the graph as it is, ACTION edit = accept the
  graph you edited in the file,
           anything else = still pending. Every accepted graph must pass the gate (checker without
           any issue, aspect included, and
           no say-01 wrapper without a speech cue); one that does not is refused and listed. Writes
           out/ours_gold/ours_gold.jsonl
           (tier "ours_reviewed": reviewed by the user with Gemini's help, not a purely human gold)
           and summary.json.

  venv/bin/python dataset/code/improve/build_ours_gold.py prepare                   # dry run: rules only, nothing sent
  UMR_LLM_LIVE=1 venv/bin/python dataset/code/improve/build_ours_gold.py prepare --live --cap 2     # needs EURECOM_LLM_KEY + Azure env
  venv/bin/python dataset/code/improve/build_ours_gold.py ingest
  venv/bin/python dataset/code/improve/build_ours_gold.py format [--files review/d0333.txt]   # restore indentation/layout after editing; content unchanged

What "gold" means here: the STRUCTURE is guaranteed by the gate for every accepted graph; the
MEANING is what the reviewer accepted.
Review rule of thumb: the sentence and the graph must say the same; do not chase style. A sentence
you cannot fix quickly: write ACTION: skip.
Resumable: prepare skips sentences already in out/ours_gold/prepared.jsonl. Review files are
rewritten from it ONLY if they do not exist
(your edits are never overwritten; delete a review file to rebuild it).
"""

import argparse, collections, json, os, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DG = ROOT / "dataset"
sys.path.insert(0, str(HERE))
import frame_hints as FH  # first: faiss must be imported before torch on macOS
import conform as K
import judge as I

S = K.S
check = K.check
DOCS = [
    "d0163",
    "d0289",
    "d0202",
    "d0333",
    "d0025",
    # encyclopedia, 2 news, story, how-to; 21-30 sentences each, none excluded; chosen by rule-clean
    # rate
]
OUT = HERE.parents[1] / "data" / "work" / "ours_gold"


def load(doc):
    last = {}
    for l in open(DG / "data/parse_v2/ledger.jsonl"):
        r = json.loads(l)
        last[r["sent_id"]] = r
    ex = {json.loads(l)["sent_id"] for l in open(DG / "data/parse_v2/excluded.jsonl")}
    rows = []
    for s, r in last.items():
        if r["doc_id"] != doc or s in ex or not r.get("graph") or r["status"] != "ok":
            continue
        g, acts, iss = K.conform(r["graph"], r["text"], S.C.sent_no(s))
        rows.append(
            {
                "sent_id": s,
                "doc_id": doc,
                "text": r["text"],
                "graph": g,
                "graph_raw": r["graph"],
                "conform": acts,
            }
        )
    return sorted(rows, key=lambda r: r["sent_id"])


def gate(graph, text):
    """-> list of problems; empty = the structure contract holds."""
    p = list(check(graph))
    try:
        import penman

        g = penman.decode(graph)
        inst = {s: t for s, r, t in g.triples if r == ":instance"}
        if inst.get(g.top) == "say-01" and not K.CUE.search(text):
            p.append("say_wrapper_without_cue")
    except Exception:
        p.append("decode_error")
    return p


def prepare(a):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "review").mkdir(exist_ok=True)
    rows = [r for d in a.docs for r in load(d)]
    print(
        f"{len(rows)} sentences in {len(a.docs)} documents; after the rules, with no model: "
        + f"{sum(not gate(r['graph'], r['text']) for r in rows)} pass the gate as they are (aspect is still missing in most)"
    )
    if not a.live:
        print("dry run: add --live (UMR_LLM_LIVE=1) to send")
        return
    path = OUT / "prepared.jsonl"
    done = {d["sent_id"] for d in I.read_jsonl(path)}
    todo = [r for r in rows if r["sent_id"] not in done]
    print(
        f"corrector gpt-4.1-mini + judge {I.GLM_MODEL}: {len(todo)} to do, {len(done)} done, cap ${a.cap}"
    )
    client = S.Client()
    glm = I.Glm(a.glm_reasoning)
    lock = threading.Lock()
    tot = [0.0, 0]

    def work(r):
        if tot[0] >= a.cap:
            return
        try:
            c = S.process(r, client)  # starts from the conformed graph
            final = (
                K.conform(c["graph"], r["text"], S.C.sent_no(r["sent_id"]))[0]
                if c.get("graph")
                else r["graph"]
            )
            rec = {
                "sent_id": r["sent_id"],
                "doc_id": r["doc_id"],
                "text": r["text"],
                "graph_raw": r["graph_raw"],
                "graph_conformed": r["graph"],
                "graph": final,
                "conform": r["conform"],
                "corrector": c.get("status"),
                "corrector_notes": c.get("notes"),
                "usd": c.get("usd", 0),
                "gate": gate(final, r["text"]),
            }
            rec["judge"] = glm.judge(r["text"], final)
        except Exception as e:
            rec = {
                "sent_id": r["sent_id"],
                "doc_id": r["doc_id"],
                "status": "error",
                "error": f"{type(e).__name__}: {str(e)[:150]}",
                "usd": 0,
            }
        with lock:
            tot[0] += rec.get("usd", 0)
            tot[1] += 1
            if rec.get("status") != "error":
                with open(path, "a") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(
                f"  {tot[1]}/{len(todo)} {rec['sent_id']} gate={'PASS' if not rec.get('gate') else rec.get('gate')} judge={rec.get('judge', {}).get('verdict')} ${tot[0]:.3f}"
                + (f" ERROR {rec['error']}" if rec.get("status") == "error" else ""),
                flush=True,
            )

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, todo))
    write_reviews(a.docs)
    print("review files:", OUT / "review")


FRAMES_TITLE = "FRAMES (PropBank index, local; regenerated from the graph by the format command):"


def block(r):
    j = r.get("judge") or {}
    notes = (
        "\n".join(
            f"  - {e.get('type')}: {e.get('where')}: {e.get('detail')} -> {e.get('fix')}"
            for e in j.get("errors", [])
        )
        or "  (none)"
    )
    g = r["gate"]
    return (
        f"=== {r['sent_id']} | gate: {'PASS' if not g else 'FAIL ' + ','.join(g)} | judge: {j.get('verdict')} ({len(j.get('errors', []))})\n"
        f"TEXT: {r['text']}\nJUDGE NOTES (an opinion, may be wrong):\n{notes}\n{FRAMES_TITLE}\n"
        + "\n".join(FH.hints(r["graph"]))
        + f"\nACTION: pending\nGRAPH:\n{r['graph']}\n---\n"
    )


def write_reviews(docs):
    prep = {d["sent_id"]: d for d in I.read_jsonl(OUT / "prepared.jsonl")}
    for doc in docs:
        p = OUT / "review" / f"{doc}.txt"
        if p.exists():
            print(f"  {p.name} exists: not overwritten")
            continue
        rs = sorted((v for v in prep.values() if v["doc_id"] == doc), key=lambda r: r["sent_id"])
        if rs:
            p.write_text(
                f"# {doc}: review file. For each block set ACTION to ok (graph is right), edit (you changed the graph below) or skip.\n"
                "# Keep the line 'GRAPH:' and the '---' separator. Then run: build_ours_gold.py ingest\n\n"
                + "".join(block(r) for r in rs)
            )


HEADER = re.compile(
    r"^[# \t]*=== (\S+) \|", re.M
)  # tolerant: a block starts at its header line (a leading '#' is ignored); '---' is not required


def parse_review(text):
    """-> list of dicts {sid, head, notes, action, graph}. A block runs from its header to the next
    header (or the end)."""
    ms = list(HEADER.finditer(text))
    out = []
    for i, m in enumerate(ms):
        blk = text[m.start() : ms[i + 1].start() if i + 1 < len(ms) else len(text)]
        head = re.search(r"=== [^\n]*", blk).group(
            0
        )  # the header line itself (the pattern may start on a blank line before it)
        act = re.search(r"^ACTION:\s*(\S*)", blk, re.M)
        act = act.group(1).lower() if act else ""
        graph = ""
        if "\nGRAPH:\n" in blk:
            graph = re.split(r"\n---\s*(?:\n|$)", blk.split("\nGRAPH:\n", 1)[1])[0].strip()
        nm = re.search(r"^JUDGE NOTES[^\n]*\n(.*?)^(?:FRAMES|ACTION):", blk, re.M | re.S)
        notes = [
            re.sub(r"^\s*[-*]\s*", "", l).strip()
            for l in (nm.group(1).splitlines() if nm else [])
            if l.strip() and l.strip() != "(none)"
        ]
        out.append(
            {
                "sid": m.group(1),
                "head": head,
                "text": (re.search(r"^TEXT: (.*)$", blk, re.M) or [None, ""])[1],
                "notes": notes,
                "action": act,
                "graph": graph,
            }
        )
    return out


def fmt_block(b):
    try:
        gr = re.sub(
            r":accompanier\b", ":companion", b["graph"]
        )  # spelling: the release and our closed list use :companion
        if gr != b["graph"]:
            print(f"  {b['sid']}: :accompanier -> :companion")
        g = S.C.canonicalise(gr, S.C.sent_no(b["sid"]))[0] if gr else gr
        if g:
            g, n = K.add_abstract_aspect(
                g, S.C.sent_no(b["sid"])
            )  # deterministic (A5 step 3): abstract predicates are states
            if n:
                print(f"  {b['sid']}: added :aspect state to {n} abstract predicate(s)")
            g, ch = K.consistency(
                g, b["text"], S.C.sent_no(b["sid"])
            )  # deterministic convention rules (number, nominal aspect); every change is logged
            if ch:
                print(f"  {b['sid']}: " + "; ".join(ch))
                with open(OUT / "consistency_changes.jsonl", "a") as f:
                    f.write(json.dumps({"sid": b["sid"], "changes": ch}, ensure_ascii=False) + "\n")
    except Exception:
        g = b["graph"]
        print(f"  {b['sid']}: graph does not parse, left as it is")
    if g:
        b["head"] = re.sub(
            r"\| gate: [^|]*\|",
            lambda m: "| gate: "
            + ("PASS" if not gate(g, b["text"]) else "FAIL " + ",".join(gate(g, b["text"])))
            + " |",
            b["head"],
            count=1,
        )  # the header shows the gate of the CURRENT graph
    notes = "\n".join(f"  - {n}" for n in b["notes"]) or "  (none)"
    fr = "\n".join(FH.hints(g)) if g else "  (no graph)"
    return f"{b['head']}\nTEXT: {b['text']}\nJUDGE NOTES (an opinion, may be wrong):\n{notes}\n{FRAMES_TITLE}\n{fr}\nACTION: {b['action'] or 'pending'}\nGRAPH:\n{g}\n---\n"


def format_reviews(a):
    """Rewrite review files in the standard layout (indentation from the canonical form, '- ' notes,
    one '---' per block). Content is not changed."""
    files = [Path(f) for f in a.files] if a.files else sorted((OUT / "review").glob("*.txt"))
    for p in files:
        bs = parse_review(p.read_text())
        head = "".join(l + "\n" for l in p.read_text().splitlines() if l.startswith("# "))
        p.write_text(head + "\n" + "".join(fmt_block(b) + "\n" for b in bs))
        print(f"{p.name}: {len(bs)} blocks formatted")


def export_graphs(a):
    """Graph-only view of out/ours_gold/ours_gold.jsonl: graphs/all.penman (blank line between
    graphs), one file per document, and all.ids (same order). No text, no notes."""
    rows = I.read_jsonl(OUT / "ours_gold.jsonl")
    d = OUT / "graphs"
    d.mkdir(exist_ok=True)
    rows.sort(key=lambda r: (r["doc_id"], r["uid"]))
    (d / "all.penman").write_text("\n\n".join(r["graph"].strip() for r in rows) + "\n")
    (d / "all.ids").write_text("\n".join(r["uid"] for r in rows) + "\n")
    for doc in sorted({r["doc_id"] for r in rows}):
        (d / f"{doc}.penman").write_text(
            "\n\n".join(r["graph"].strip() for r in rows if r["doc_id"] == doc) + "\n"
        )
    print(f"{len(rows)} graphs written to {d}")


def ingest(a):
    prep = {d["sent_id"]: d for d in I.read_jsonl(OUT / "prepared.jsonl")}
    acc, refused, st = [], [], collections.Counter()
    for p in sorted((OUT / "review").glob("*.txt")):
        for b in parse_review(p.read_text()):
            sid, act = b["sid"], b["action"]
            st[act or "pending"] += 1
            if act not in ("ok", "edit"):
                continue
            g = b["graph"]
            text = prep[sid]["text"]
            prob = gate(g, text)
            if prob:
                refused.append((sid, prob))
                continue
            acc.append(
                {
                    "uid": sid,
                    "doc_id": prep[sid]["doc_id"],
                    "text": text,
                    "graph": g,
                    "tier": "ours_reviewed",
                    "reviewer": "user + Gemini-assisted",
                    "edited": act == "edit" or g != prep[sid]["graph"].strip(),
                    "judge_errors_shown": len(prep[sid]["judge"].get("errors", [])),
                }
            )
    with open(OUT / "ours_gold.jsonl", "w") as f:
        for r in acc:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    S_ = {
        "review_actions": dict(st),
        "accepted": len(acc),
        "accepted_edited": sum(r["edited"] for r in acc),
        "refused_by_gate": refused,
        "by_doc": dict(collections.Counter(r["doc_id"] for r in acc)),
    }
    json.dump(S_, open(OUT / "summary.json", "w"), indent=1)
    print(json.dumps(S_, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["prepare", "ingest", "format", "graphs"])
    ap.add_argument("--docs", nargs="*", default=DOCS)
    ap.add_argument("--files", nargs="*", help="format: review files (default: all)")
    ap.add_argument("--live", action="store_true")
    ap.add_argument(
        "--cap",
        type=float,
        default=2.0,
        help="dollar cap for the Azure corrector (123 sentences cost about $0.25)",
    )
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--glm-reasoning", default="low")
    a = ap.parse_args()
    {"prepare": prepare, "ingest": ingest, "format": format_reviews, "graphs": export_graphs}[
        a.cmd
    ](a)


if __name__ == "__main__":
    main()
