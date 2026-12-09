"""Parse documents sentence by sentence with the trained UMR parser; write one UMR-notation file per
document. Resumable, easy to monitor.

    # prepare (no model, fast): split every document, write splits + totals
    venv/bin/python dataset/code/parse/generate_graphs.py --run runs/main --split-all
    # look at how a document is split
    venv/bin/python dataset/code/parse/generate_graphs.py --split-only d0003
    # small test with a handful of sentences (4 tiny documents, run it twice to see the resume)
    venv/bin/python dataset/code/parse/generate_graphs.py --test
    # the real run (not started yet): safe to stop (Ctrl-C) and rerun the same command
    venv/bin/python dataset/code/parse/generate_graphs.py --run runs/main
    # monitor from another terminal (no model loaded)
    venv/bin/python dataset/code/parse/generate_graphs.py --run runs/main --status
    tail -f dataset/runs/main/log.txt

Layout of a run folder (dataset/runs/<name>/):
  run_config.json  model, beams, limits, splitter version (a rerun with other settings is refused unless --force)
  splits.jsonl     every document split into sentences ONCE (ids frozen here, so changing the
  splitter later never shifts ids)
  ledger.jsonl     append-only, one line per sentence, fsynced: this is the resume state (the last
  line per sent_id wins)
  docs/<doc_id>.txt  UMR-notation file, written when ALL sentences of the document are resolved
  (atomic write)
  progress.json    live counters (documents, sentences, rate, ETA, per domain); log.txt one line per
  sentence

IDs: doc_id comes from texts/raw.jsonl (d0000...). sent_id = <doc_id>-s<NNN>, numbered from 1 in
reading order (headings are not numbered).
A sentence is skipped on resume when its sent_id is in the ledger with the same text hash. Failures (no valid graph) count as done; --retry-failed redoes them.
Needs (parse step only): torch, transformers, penman; reuses annotation/annotate_docs.py (model
loading, parenthesis constraint, beam parse).
"""

import argparse, hashlib, json, math, os, re, signal, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]  # dataset/
ROOT = DG.parent
# bump if the splitting rules change AFTER a run has started (then use a new --run folder)
SPLITTER_VERSION = "split-v1"
DEFAULT_DOCS = DG / "corpus" / "raw.jsonl"
DEFAULT_MODEL = (
    ROOT / "results" / "umr_a8_large_fp32" / "results" / "umr_a8_large" / "best_model.pt"
)
DEFAULT_INVENTORY = ROOT / "umr_curated" / "data" / "inventory.jsonl"
MIN_WORDS = 2
# BART input tokens the model was trained with (its longest training sentence had 121 words): up to
# here = normal tier
TRAINED_TOKENS = 128
# --max-source-tokens: a longer sentence is tried WHOLE up to here (untested range, flag
# long_input); above it, or if that fails, it is chunked
MAX_TOKENS = 512
# --max-new-tokens for the whole-sentence attempt of a long sentence (BART's decoder holds at most
# 1024 positions)
MAX_NEW_LONG = 1000
CHUNK_TOKENS = 110  # --chunk-tokens: target size of a clause chunk (kept under the trained 128)


# ----------------------------------------------------------------------------------------------------------------------
# Sentence splitting. Rule-based and deterministic (no nltk data needed). Lessons from our texts:
# hard line breaks inside
# sentences (arXiv abstracts), markdown and lists (WikiHow), abbreviations (Dr., U.S., e.g.),
# decimals, ellipses, quotes,
# headings/titles without final punctuation (Wikinews titles, "Title: How to ...").
# ----------------------------------------------------------------------------------------------------------------------
NEVER_END = {
    "mr",
    "mrs",
    "ms",
    "dr",
    "prof",
    "sr",
    "jr",
    "st",
    "mt",
    "vs",
    "cf",
    "e.g",
    "i.e",
    "viz",
    "al",
    "gen",
    "col",
    "capt",
    "lt",
    "sgt",
    "rep",
    "sen",
    "gov",
    "rev",
    "hon",
    "fig",
    "figs",
    "eq",
    "eqs",
    "approx",
    "ca",
}
BEFORE_NUMBER = {
    "no",
    "vol",
    "pp",
    "p",
    "ch",
    "sec",
    "art",
    "jan",
    "feb",
    "mar",
    "apr",
    "jun",
    "jul",
    "aug",
    "sep",
    "sept",
    "oct",
    "nov",
    "dec",
}
MAYBE_END = {"etc", "inc", "ltd", "co", "corp", "u.s", "u.k", "a.m", "p.m", "u.n", "d.c", "ph.d"}
STARTERS = {
    "the",
    "a",
    "an",
    "he",
    "she",
    "it",
    "they",
    "we",
    "i",
    "you",
    "in",
    "on",
    "at",
    "but",
    "and",
    "however",
    "this",
    "that",
    "these",
    "those",
    "there",
    "his",
    "her",
    "their",
    "our",
    "my",
    "if",
    "when",
    "after",
    "before",
    "as",
    "while",
    "for",
    "with",
    "then",
    "so",
    "now",
    "one",
    "some",
    "many",
    "what",
    "who",
    "how",
    "why",
    "where",
    "by",
    "from",
    "to",
    "of",
    "not",
    "no",
    "yes",
    "mr",
    "mrs",
    "ms",
    "dr",
}
CLOSERS = "\"'”’)]»"
BOUNDARY = re.compile(r"([.!?]+)([" + re.escape(CLOSERS) + r"]*)(\s+)")
LIST_MARKER = re.compile(r"^\s*(?:[-*•]\s+|\d{1,2}[.)]\s+)")


def _prev_token(text, pos):
    m = re.search(r"([A-Za-z][A-Za-z.]*)$", text[:pos])
    return m.group(1) if m else ""


def _next_word(text, pos):
    m = re.match(r"[" + re.escape(CLOSERS + "“‘(") + r"]*([A-Za-z0-9][\w'-]*)", text[pos:])
    return m.group(1) if m else ""


def split_paragraph(par):
    """One paragraph (no blank lines) -> list of sentences."""
    out, start = [], 0
    for m in BOUNDARY.finditer(par):
        punct, closers, ws = m.group(1), m.group(2), m.group(3)
        end, nxt = m.end(1) + len(closers), m.end()
        nw = _next_word(par, nxt)
        after = re.match(r"[" + re.escape(CLOSERS + "“‘(") + r"]*(.)", par[nxt:], re.S)
        nc = after.group(1) if after else ""
        if not nc:
            continue
        if punct[0] in "!?" or len(punct) >= 2 and punct[0] == ".":  # ?  !  ...  ?!
            if nc.islower():  # "What?" she asked / wait... then
                continue
        if punct == ".":
            tok = _prev_token(par, m.start(1)).lower()
            base = tok.rstrip(".")
            if len(base) == 1 and base.isalpha() and par[m.start(1) - 1].isupper() and nc.isupper():
                continue  # initials "J. R. Smith" (limitation: "vitamin C. The" is not split)
            if base in NEVER_END:
                continue
            if base in BEFORE_NUMBER and nc.isdigit():
                continue
            if base in MAYBE_END and nw.lower() not in STARTERS:
                continue
            if nc.islower():
                continue
        elif nc.islower():
            continue
        out.append(par[start:end].strip())
        start = nxt
    tail = par[start:].strip()
    if tail:
        out.append(tail)
    return out


def clean_text(text):
    text = text.replace("\r", "").replace("**", "").replace("__", "").replace(" ", " ")
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(
        r"^\s*[=\-]{3,}\s*$", "", text, flags=re.M
    )  # markdown underline lines under titles
    return re.sub(
        r"[ \t]+[=\-]{3,}[ \t]*$", "", text, flags=re.M
    )  # ... or glued to the end of the title line


def is_heading(par):
    """No final punctuation and short: a title or a section label ('Title: How to Date...',
    'Introduction:', a news headline)."""
    core = par.rstrip(CLOSERS + " ")
    return (not core or core[-1] not in ".!?") and len(par.split()) <= 20


def split_document(text):
    """-> (sentences, headings). Paragraph = block between blank lines (or one list item); single
    newlines inside it are line wraps."""
    text = clean_text(text)
    pars = []
    for block in re.split(r"\n\s*\n", text):
        cur = []
        for line in block.split("\n"):
            if LIST_MARKER.match(line) and cur:
                pars.append(" ".join(cur))
                cur = []
            cur.append(LIST_MARKER.sub("", line).strip())
        if cur:
            pars.append(" ".join(c for c in cur if c))
    sents, heads = [], []
    for par in pars:
        par = re.sub(r"\s+", " ", par).strip()
        if not par:
            continue
        if is_heading(par):
            heads.append(par)
            continue
        sents.extend(s for s in split_paragraph(par) if s)
    return sents, heads


def words(sentence):
    """Same tokenisation as annotation/annotate_docs.py (the parser was trained on tokenised text). Copied so --status needs no torch."""
    return re.findall(r"\w+(?=n't)|n't|'\w+|[\w-]+|[^\w\s]", sentence)


CLITICS = {"n't", "'s", "'re", "'ve", "'d", "'ll", "'m"}


def display_words(sentence):
    """Words for the Index/Words lines of the report: the model's tokens with contractions put back
    together ("do n't" -> "don't", "John 's" -> "John's").
    Only for reporting: the parser still gets `words()` (its training tokenisation). Punctuation
    stays a separate token.
    """
    out = []
    for t in words(sentence):
        if out and t in CLITICS:
            out[-1] += t
        else:
            out.append(t)
    return out


def tok_prob(score):
    """score = mean log-probability per token of the chosen beam -> geometric-mean probability per
    token (1.0 = certain). Not the probability of the whole graph."""
    return None if score is None else round(math.exp(score), 4)


def sha(text, n=8):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:n]


def split_long(text, ntok, limit):
    """Sentence too long for the parser -> clause chunks of at most `limit` input tokens (ntok =
    token counter). Nothing is dropped.
    Cut points, strongest first: ; : dashes | comma + conjunction/relative word | any comma | (last resort) between words. Small pieces are merged back.
    """
    levels = [
        r"(?<=[;:])\s+|\s+(?=[\u2014\u2013]\s)|(?<=[\u2014\u2013])\s+",
        r"(?<=,)\s+(?=(?:and|but|or|while|whereas|which|who|whom|whose|that|so|because|although|though|since|if|when|where)\b)",
        r"(?<=,)\s+",
    ]

    def rec(t, lvl):
        if ntok(t) <= limit:
            return [t]
        if lvl < len(levels):
            parts = [x.strip() for x in re.split(levels[lvl], t) if x and x.strip()]
            if len(parts) > 1:
                out, cur = [], ""
                for part in parts:
                    if ntok(part) > limit:
                        if cur:
                            out.append(cur)
                            cur = ""
                        out.extend(rec(part, lvl + 1))
                        continue
                    cand = (cur + " " + part).strip()
                    if cur and ntok(cand) > limit:
                        out.append(cur)
                        cur = part
                    else:
                        cur = cand
                if cur:
                    out.append(cur)
                return out
            return rec(t, lvl + 1)
        out, cur = [], []
        for x in t.split():
            if cur and ntok(" ".join(cur + [x])) > limit:
                out.append(" ".join(cur))
                cur = [x]
            else:
                cur.append(x)
        return out + ([" ".join(cur)] if cur else [])

    chunks = rec(text, 0)
    merged = []
    for c in chunks:  # a piece with fewer than MIN_WORDS words is glued to its neighbour
        if merged and len(words(c)) < MIN_WORDS:
            merged[-1] += " " + c
        else:
            merged.append(c)
    return merged


# ----------------------------------------------------------------------------------------------------------------------
# UMR notation (same blocks as umr_data/data/english/*.umr): variables renamed to s<N><first
# letter>, alignment and
# document-level sections left empty for now.
# ----------------------------------------------------------------------------------------------------------------------
def umr_variables(graph, n):
    import penman

    g = penman.decode(graph)
    names, used = {}, set()
    for v, _, c in g.instances():
        base = f"s{n}{c[0].lower() if c[0].isalpha() else 'x'}"
        name, k = base, 1
        while name in used:
            k += 1
            name = f"{base}{k}"
        used.add(name)
        names[v] = name
    edges = {t for t in g.edges()}
    triples = []
    for t in g.triples:
        s, r, o = t
        s2 = names.get(s, s)
        o2 = names.get(o, o) if (t in edges) else o
        triples.append((s2, r, o2))
    return penman.encode(penman.Graph(triples, top=names[g.top]))


def block(rec, n):
    w = rec["words"]
    width = max([len(x) for x in w] + [len(str(len(w)))]) + 1
    graph = rec.get("graph")
    try:
        body = umr_variables(graph, n) if graph else ""
    except Exception:
        body = graph or ""
    meta = f"# meta-info :: sent_id = {rec['sent_id']} :: doc_id = {rec['doc_id']} :: status = {rec['status']} :: tok_prob = {tok_prob(rec.get('score'))} :: logprob = {rec.get('score')} :: model = parser"
    if rec.get("flags"):
        meta += " :: flags = " + ",".join(rec["flags"])
    return "\n".join(
        [
            "#" * 80,
            meta,
            f"# :: snt{n}",
            "Index: " + "".join(str(i + 1).ljust(width) for i in range(len(w))).rstrip(),
            "Words: " + "".join(x.ljust(width) for x in w).rstrip(),
            "",
            "# sentence level graph:",
            body,
            "# alignment:",
            "",
            "# document level annotation:",
            "",
            "",
            "",
        ]
    )


def render_doc(doc, sents, ledger, out_dir):
    parts = [
        f"# document :: doc_id = {doc['doc_id']} :: domain = {doc.get('domain')} :: source = {doc.get('source')} :: licence = {doc.get('licence_card')}\n"
    ]
    i = 0
    for s in sents:
        r = ledger[s["id"]]
        for rec in (
            [ledger[c] for c in r["children"]] if r["status"] == "split" else [r]
        ):  # a chunked sentence becomes consecutive blocks
            i += 1
            parts.append(block(rec, i))
    path = out_dir / "docs" / f"{doc['doc_id']}.txt"
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(parts), encoding="utf-8")
    os.replace(tmp, path)


# ----------------------------------------------------------------------------------------------------------------------
# State: splits, ledger, progress
# ----------------------------------------------------------------------------------------------------------------------
def load_docs(path, limit_docs=None):
    docs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    for d in docs:
        d["hash"] = sha(d["text"], 12)
    return docs[:limit_docs] if limit_docs else docs


def ensure_splits(docs, run):
    """Split each document once; the saved split is reused on every rerun (ids never move)."""
    path = run / "splits.jsonl"
    have = {}
    if path.exists():
        for l in open(path, encoding="utf-8"):
            r = json.loads(l)
            have[r["doc_id"]] = r
    new = []
    for d in docs:
        r = have.get(d["doc_id"])
        if r:
            if r["doc_hash"] != d["hash"]:
                sys.exit(
                    f"document {d['doc_id']} changed since its split was saved (text hash differs): refusing to continue; use a new --run folder"
                )
            continue
        sents, heads = split_document(d["text"])
        r = {
            "doc_id": d["doc_id"],
            "doc_hash": d["hash"],
            "splitter": SPLITTER_VERSION,
            "headings": heads,
            "sentences": [
                {"id": f"{d['doc_id']}-s{i:03d}", "text": s, "hash": sha(s)}
                for i, s in enumerate(sents, 1)
            ],
        }
        have[d["doc_id"]] = r
        new.append(r)
    if new:
        with open(path, "a", encoding="utf-8") as f:
            for r in new:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return have


def load_ledger(run):
    led = {}
    p = run / "ledger.jsonl"
    if p.exists():
        for l in open(p, encoding="utf-8"):
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                # a half-written last line after a hard kill: that sentence is simply redone
                continue
            led[r["sent_id"]] = r
    return led


def repair_ledger(run):
    """After a hard kill the last line may be half written: cut the file back to the last complete
    line so the next record starts cleanly."""
    p = run / "ledger.jsonl"
    if not p.exists() or p.stat().st_size == 0:
        return 0
    data = p.read_bytes()
    if data.endswith(b"\n"):
        return 0
    cut = data.rfind(b"\n") + 1
    p.write_bytes(data[:cut])
    return len(data) - cut


def degenerate(graph):
    """True for the parser's typical runaway output: the same concept 4 or more times on one path
    from the root, in a graph of more than 8 nodes
    (same test as pipeline/4_finish/consolidate.py, flag structure:repeated_nesting)."""
    import penman, logging

    logging.getLogger("penman").setLevel(
        logging.ERROR
    )  # an odd model output makes penman warn; it is not an error here

    def rec(node, chain):
        c = next((t for r, t in node[1] if r == "/"), "")
        chain = chain + (c,)
        return max([chain.count(c)] + [rec(t, chain) for r, t in node[1] if isinstance(t, tuple)])

    try:
        return graph.count("(") > 8 and rec(penman.parse(graph).node, ()) >= 4
    except Exception:
        return False


def apply_reuse(run, docs, splits, led, old_run, cfg, skip, force=False):
    """Copy, from another run folder, the result of every sentence whose TEXT is identical (same
    hash, same string) and that this run does not
    have yet. Nothing is parsed. Only results the parser would produce again are copied (status ok /
    skipped_short / split with all its chunks);
    a sentence without a graph is NOT copied, so it is parsed again here. The two runs must have the
    same settings (run_config.json).
    -> number of sentences copied."""
    cp = old_run / "run_config.json"
    if not cp.exists():
        sys.exit(f"--reuse: {old_run} has no run_config.json")
    if json.loads(cp.read_text()) != cfg and not force:
        sys.exit(
            f"--reuse: {old_run} was produced with other settings (model/beams/limits); its graphs are not what this run would produce. Use --force to copy anyway"
        )
    old = load_ledger(old_run)
    by_hash = {}
    for r in old.values():
        if r["status"] in ("ok", "skipped_short", "split") and "parent" not in r:
            by_hash.setdefault(r["text_hash"], r)
    n = 0
    with open(run / "ledger.jsonl", "a", encoding="utf-8") as fh:
        for d in docs:
            for x in splits[d["doc_id"]]["sentences"]:
                cur = led.get(x["id"])
                if x["id"] in skip or (cur and cur.get("text_hash") == x["hash"]):
                    continue
                r = by_hash.get(x["hash"])
                if not r or r["text"] != x["text"]:
                    continue
                src = f"{old_run.name}:{r['sent_id']}"
                new = {**r, "sent_id": x["id"], "doc_id": d["doc_id"], "reused_from": src}
                if r["status"] == "split":
                    kids = [old.get(c) for c in r["children"]]
                    if not all(kids):
                        continue
                    new["children"] = []
                    for k, c in enumerate(kids, 1):
                        cid = f"{x['id']}.{k}"
                        c2 = {
                            **c,
                            "sent_id": cid,
                            "doc_id": d["doc_id"],
                            "parent": x["id"],
                            "reused_from": f"{old_run.name}:{c['sent_id']}",
                            "flags": [
                                f"chunk_of:{x['id']}" if f.startswith("chunk_of:") else f
                                for f in c.get("flags") or []
                            ],
                        }
                        append_ledger(fh, c2)
                        led[cid] = c2
                        new["children"].append(cid)
                append_ledger(fh, new)
                led[x["id"]] = new
                n += 1
    return n


def read_ids(path):
    return {
        l.split()[0] for l in open(path, encoding="utf-8") if l.strip() and not l.startswith("#")
    }


def append_ledger(fh, rec):
    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    fh.flush()
    os.fsync(fh.fileno())


def write_json_atomic(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def fmt_t(s):
    s = int(s)
    return f"{s // 3600}h{s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m{s % 60:02d}s"


def progress(docs, splits, led, run, t_start=None):
    """Counters for progress.json and --status (no model needed)."""
    dom = {}
    tot = done = ok = bad = skipped = docs_done = split = bad_chunks = 0
    secs = []
    todo_parse = 0
    for d in docs:
        sp = splits.get(d["doc_id"])
        if not sp:
            continue
        sents = sp["sentences"]
        d_done = True
        dm = dom.setdefault(
            d.get("domain", "?"), {"docs": 0, "docs_done": 0, "sentences": 0, "done": 0}
        )
        dm["docs"] += 1
        dm["sentences"] += len(sents)
        for s in sents:
            tot += 1
            r = led.get(s["id"])
            if r and r.get("text_hash") == s["hash"]:
                done += 1
                dm["done"] += 1
                ok += r["status"] == "ok"
                bad += r["status"] == "no_graph"
                skipped += r["status"].startswith("skipped")
                if r["status"] == "split":
                    split += 1
                    bad_chunks += sum(
                        1 for c in r["children"] if led.get(c, {}).get("status") == "no_graph"
                    )
                if r["status"] in ("ok", "no_graph", "split") and r.get("sec"):
                    secs.append(r["sec"])
            else:
                d_done = False
                n = len(words(s["text"]))
                todo_parse += n >= MIN_WORDS
        docs_done += d_done
        dm["docs_done"] += d_done
    avg = sum(secs) / len(secs) if secs else None
    return {
        "documents": len(docs),
        "documents_done": docs_done,
        "sentences_total": tot,
        "sentences_done": done,
        "ok": ok,
        "no_valid_graph": bad,
        "split_into_chunks": split,
        "chunks_no_graph": bad_chunks,
        "skipped_short": skipped,
        "avg_sec_per_sentence": round(avg, 2) if avg else None,
        "eta": fmt_t(avg * todo_parse) if avg else None,
        "sentences_left_to_parse": todo_parse,
        "by_domain": dom,
        "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def print_status(p):
    pct = 100 * p["sentences_done"] / p["sentences_total"] if p["sentences_total"] else 0
    print(
        f"documents {p['documents_done']}/{p['documents']} | sentences {p['sentences_done']}/{p['sentences_total']} ({pct:.1f}%) | ok {p['ok']} "
        f"no_graph {p['no_valid_graph']} chunked {p['split_into_chunks']} (chunks without graph {p['chunks_no_graph']}) skipped_short {p['skipped_short']} | {p['avg_sec_per_sentence']} s/sentence | ETA {p['eta']} | updated {p['updated']}"
    )
    for k, v in sorted(p["by_domain"].items()):
        print(
            f"   {k:20s} docs {v['docs_done']}/{v['docs']}  sentences {v['done']}/{v['sentences']}"
        )


# ----------------------------------------------------------------------------------------------------------------------
TEST_DOCS = [
    {
        "doc_id": "t0000",
        "domain": "test",
        "source": "hand-written",
        "licence_card": "n/a",
        "text": 'Dr. Smith lives in the U.S. He paid 3.5 million dollars for the house. "Is it big?" she asked.\n\nThe garden is large.',
    },
    {
        "doc_id": "t0001",
        "domain": "test",
        "source": "hand-written",
        "licence_card": "n/a",
        "text": "Title: A Short Test\n\nI don't want to go home. I want to go home. The cat sat on the mat and the dog barked at it.",
    },
    {
        "doc_id": "t0002",
        "domain": "test",
        "source": "hand-written",
        "licence_card": "n/a",
        "text": "Lindsay left to eat lunch. Alana watered the plants.\nMaria was not happy.",
    },
    {
        "doc_id": "t0003",
        "domain": "test",
        "source": "hand-written",
        "licence_card": "n/a",
        "text": "The company, Acme Inc. reported growth in 2020... Analysts were surprised. See Fig. 2 for details.",
    },
]


def main():
    global MAX_TOKENS, MAX_NEW_LONG, CHUNK_TOKENS
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--docs",
        default=str(DEFAULT_DOCS),
        help="jsonl with doc_id, text (+ domain, source, licence_card)",
    )
    ap.add_argument("--run", default="data/parse_v2", help="run folder, relative to dataset/")
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    ap.add_argument("--inventory", default=str(DEFAULT_INVENTORY))
    ap.add_argument("--beams", type=int, default=5)
    ap.add_argument(
        "--max-source-tokens",
        type=int,
        default=MAX_TOKENS,
        help="longest sentence (BART input tokens) tried whole; the model was trained up to 128, so 129..this is untested (flag long_input); longer or failed -> clause chunks",
    )
    ap.add_argument(
        "--max-new-tokens",
        type=int,
        default=MAX_NEW_LONG,
        help="output limit for the whole-sentence attempt of a long sentence (the decoder holds 1024 at most)",
    )
    ap.add_argument(
        "--batch-size",
        type=int,
        default=8,
        help="normal sentences parsed per model call, within one document (1 = one by one). Does not change the outputs (checked), only the speed",
    )
    ap.add_argument(
        "--chunk-tokens",
        type=int,
        default=CHUNK_TOKENS,
        help="target size of a clause chunk, in input tokens",
    )
    ap.add_argument("--limit-docs", type=int, default=None)
    ap.add_argument(
        "--split-all",
        action="store_true",
        help="only split + count (no model); writes splits.jsonl and progress.json",
    )
    ap.add_argument(
        "--split-only", metavar="DOC_ID", help="print how one document is split and exit"
    )
    ap.add_argument(
        "--status", action="store_true", help="print progress of the run folder and exit"
    )
    ap.add_argument(
        "--test",
        action="store_true",
        help="4 tiny hand-written documents into runs/test (rerun to see the resume)",
    )
    ap.add_argument(
        "--retry-failed", action="store_true", help="redo sentences whose status is no_graph"
    )
    ap.add_argument(
        "--reuse",
        metavar="RUN",
        help="another run folder (relative to dataset/): sentences with identical text are copied from it instead of parsed. Use it for a NEW run on a changed corpus (new documents, longer documents, removed documents)",
    )
    ap.add_argument(
        "--redo",
        metavar="FILE",
        help="file with one sent_id per line (of THIS run's ids): these sentences are parsed again, one by one, even if a result exists or could be reused",
    )
    ap.add_argument(
        "--redo-beams",
        type=int,
        default=None,
        help="beam size for the --redo sentences and for --retry-failed (default: --beams). A larger beam gives more candidates to find a valid graph",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="accept a run_config.json that differs from the current settings",
    )
    a = ap.parse_args()
    MAX_TOKENS, MAX_NEW_LONG, CHUNK_TOKENS = a.max_source_tokens, a.max_new_tokens, a.chunk_tokens

    if a.split_only:
        d = next((x for x in load_docs(a.docs) if x["doc_id"] == a.split_only), None)
        if not d:
            sys.exit("no such doc_id")
        sents, heads = split_document(d["text"])
        print("HEADINGS (not parsed):", heads)
        for i, s in enumerate(sents, 1):
            print(f"{d['doc_id']}-s{i:03d} [{len(words(s))}w] {s}")
        return

    run = (DG / a.run) if not a.test else DG / "data" / "parse_test"
    docs = TEST_DOCS if a.test else load_docs(a.docs, a.limit_docs)
    for d in docs:
        d.setdefault("hash", sha(d["text"], 12))
    run.mkdir(parents=True, exist_ok=True)
    (run / "docs").mkdir(exist_ok=True)

    if a.status:
        splits = (
            ensure_splits(docs, run)
            if not (run / "splits.jsonl").exists()
            else {json.loads(l)["doc_id"]: json.loads(l) for l in open(run / "splits.jsonl")}
        )
        print_status(progress(docs, splits, load_ledger(run), run))
        return

    splits = ensure_splits(docs, run)
    cfg = {
        "model": str(a.model),
        "model_bytes": Path(a.model).stat().st_size,
        "beams": a.beams,
        "trained_tokens": TRAINED_TOKENS,
        "max_source_tokens": MAX_TOKENS,
        "max_new_long": MAX_NEW_LONG,
        "chunk_tokens": CHUNK_TOKENS,
        "min_words": MIN_WORDS,
        "splitter": SPLITTER_VERSION,
        "words_format": "display-v1",
        "long_policy": "whole-then-chunks-v1",
    }
    redo = read_ids(a.redo) if a.redo else set()
    known = {x["id"] for d in docs for x in splits[d["doc_id"]]["sentences"]}
    if redo - known:
        sys.exit(
            f"--redo: {len(redo - known)} ids are not sentences of this run, e.g. {sorted(redo - known)[:3]}"
        )
    if a.reuse:
        if (run / "run.lock").exists():
            sys.exit(
                f"--reuse: {run} has a run.lock (a run is active or was killed); remove it if no run is active"
            )
        n = apply_reuse(run, docs, splits, load_ledger(run), DG / a.reuse, cfg, redo, a.force)
        print(f"reuse: {n} sentences copied from {a.reuse} (identical text)", flush=True)
    if a.split_all:
        p = progress(docs, splits, load_ledger(run), run)
        n = [len(s["sentences"]) for s in splits.values()]
        from transformers import AutoTokenizer

        tk = AutoTokenizer.from_pretrained("facebook/bart-large", add_prefix_space=True)
        nt = [
            len(tk(words(x["text"]), is_split_into_words=True)["input_ids"])
            for sp_ in splits.values()
            for x in sp_["sentences"]
        ]
        shorts = sum(
            1
            for sp_ in splits.values()
            for x in sp_["sentences"]
            if len(words(x["text"])) < MIN_WORDS
        )
        write_json_atomic(run / "progress.json", p)
        print(
            f"{len(splits)} documents, {sum(n)} sentences (min {min(n)}, median {sorted(n)[len(n) // 2]}, max {max(n)} per document); headings not parsed: {sum(len(s['headings']) for s in splits.values())}"
        )
        print(
            f"input tokens: <= {TRAINED_TOKENS} (normal): {sum(t <= TRAINED_TOKENS for t in nt)} | {TRAINED_TOKENS + 1}..{MAX_TOKENS} (whole attempt, then chunks if it fails): "
            f"{sum(TRAINED_TOKENS < t <= MAX_TOKENS for t in nt)} | > {MAX_TOKENS} (chunked directly): {sum(t > MAX_TOKENS for t in nt)} | too short to parse (< {MIN_WORDS} words): {shorts}"
        )
        print_status(p)
        return

    # ---- run: lock, config check, model
    lock = run / "run.lock"
    if lock.exists():
        try:
            os.kill(int(lock.read_text()), 0)
            sys.exit(f"another run is active on {run} (pid {lock.read_text()})")
        except (ProcessLookupError, ValueError):
            pass
    lock.write_text(str(os.getpid()))
    cfg_path = run / "run_config.json"
    if cfg_path.exists() and json.loads(cfg_path.read_text()) != cfg and not a.force:
        lock.unlink()
        sys.exit(
            f"{cfg_path} differs from the current settings (model/beams/limits): outputs would be inconsistent. Use a new --run or --force"
        )
    write_json_atomic(cfg_path, cfg)

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "annotation"))
    import torch
    from annotate_docs import Balanced, flags_for, load, parse

    device = torch.device(
        "mps"
        if torch.backends.mps.is_available()
        else "cuda" if torch.cuda.is_available() else "cpu"
    )
    inventory = (
        {json.loads(l)["concept"] for l in open(a.inventory, encoding="utf-8") if l.strip()}
        if Path(a.inventory).exists()
        else None
    )
    tok, model = load(a.model, device)
    balanced = Balanced(tok, device)

    stop = {"now": False}

    def _stop(sig, frm):
        stop["now"] = True
        print(
            "\nstop requested: finishing the current batch, then exiting (rerun the same command to resume)",
            flush=True,
        )

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    dropped = repair_ledger(run)
    if dropped:
        print(
            f"ledger: dropped a half-written last line ({dropped} bytes); that sentence will be redone",
            flush=True,
        )
    led = load_ledger(run)
    again = set(redo)  # sentences parsed one by one with --redo-beams
    if a.retry_failed:
        again |= {
            k
            for k, v in led.items()
            if v["status"] == "no_graph" and "parent" not in v and not v.get("redo")
        }
    led = {
        k: v for k, v in led.items() if not (k in again and not v.get("redo"))
    }  # a sentence already redone (flag in its record) is not redone on resume
    again = {k for k in again if k not in led}
    rb = a.redo_beams or a.beams
    if again:
        print(
            f"redo: {len(again)} sentences will be parsed again, one by one, beams {rb}", flush=True
        )
    p0 = progress(docs, splits, led, run)
    print(
        f"model on {device} | resuming: {p0['sentences_done']}/{p0['sentences_total']} sentences already in the ledger",
        flush=True,
    )
    log = open(run / "log.txt", "a", encoding="utf-8")
    fl = open(run / "ledger.jsonl", "a", encoding="utf-8")
    t0, cnt = time.time(), {"n_run": 0}
    ntok = lambda t: len(tok(words(t), is_split_into_words=True)["input_ids"])
    from transformers import LogitsProcessorList
    import penman

    def parse_pick(t, max_len, max_new, beams):
        """Redo: same beam search with `beams` candidates; take the best VALID graph that is not
        degenerate (else the best valid one)."""
        enc = tok(
            words(t),
            is_split_into_words=True,
            truncation=True,
            max_length=max_len,
            return_tensors="pt",
        ).to(device)
        with torch.no_grad():
            out = model.generate(
                **enc,
                num_beams=beams,
                num_return_sequences=beams,
                max_new_tokens=max_new,
                no_repeat_ngram_size=0,
                early_stopping=True,
                logits_processor=LogitsProcessorList([balanced]),
                return_dict_in_generate=True,
                output_scores=True,
            )
        valid = []
        for text, c in zip(
            tok.batch_decode(out.sequences, skip_special_tokens=True), out.sequences_scores.tolist()
        ):
            try:
                valid.append((penman.encode(penman.decode(text.strip())), round(c, 4)))
            except Exception:
                continue
        return next((v for v in valid if not degenerate(v[0])), valid[0] if valid else (None, None))

    def run_parse(t, max_len, max_new, beams=None):
        try:
            g, sc = (
                parse_pick(t, max_len, max_new, beams)
                if beams
                else parse(
                    t, tok, model, balanced, device, a.beams, max_len=max_len, max_new=max_new
                )
            )
            return (
                g,
                sc,
                flags_for(g, inventory)
                + (["math"] if "$" in t else [])
                + (["degenerate"] if g and degenerate(g) else []),
            )
        except (
            Exception
        ) as e:  # one bad sentence must not stop the run; it is recorded and can be retried
            return None, None, [f"error:{type(e).__name__}"]

    def parse_batch(texts):
        """Several normal-tier sentences in ONE model call (same beam search, same constraint).
        Checked: identical graphs and scores to one-by-one."""
        enc = tok(
            [words(t) for t in texts],
            is_split_into_words=True,
            truncation=True,
            max_length=TRAINED_TOKENS,
            padding=True,
            return_tensors="pt",
        ).to(device)
        with torch.no_grad():
            out = model.generate(
                **enc,
                num_beams=a.beams,
                num_return_sequences=a.beams,
                max_new_tokens=768,
                no_repeat_ngram_size=0,
                early_stopping=True,
                logits_processor=LogitsProcessorList([balanced]),
                return_dict_in_generate=True,
                output_scores=True,
            )
        dec, sc = (
            tok.batch_decode(out.sequences, skip_special_tokens=True),
            out.sequences_scores.tolist(),
        )
        res = []
        for i in range(len(texts)):
            g = score = None
            for text, c in zip(
                dec[i * a.beams : (i + 1) * a.beams], sc[i * a.beams : (i + 1) * a.beams]
            ):
                try:
                    g, score = penman.encode(penman.decode(text.strip())), round(c, 4)
                    break
                except Exception:
                    continue
            res.append(
                (
                    g,
                    score,
                    flags_for(g, inventory)
                    + (["math"] if "$" in texts[i] else [])
                    + (["degenerate"] if g and degenerate(g) else []),
                )
            )
        return res

    def mk(d, sid, t, h, graph, score, flags, status, sec, **extra):
        return {
            "graph": graph,
            "score": score,
            "flags": flags,
            "status": status,
            "sent_id": sid,
            "doc_id": d["doc_id"],
            "text": t,
            "text_hash": h,
            "words": display_words(t),
            "tok_prob": tok_prob(score),
            "sec": round(sec, 2),
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            **extra,
        }

    def emit(rec):
        append_ledger(fl, rec)
        led[rec["sent_id"]] = rec
        cnt["n_run"] += 1
        p = progress(docs, splits, led, run)
        line = f"[{p['sentences_done']}/{p['sentences_total']} {100 * p['sentences_done'] / p['sentences_total']:.1f}%] {rec['sent_id']} {rec['status']} {rec['sec']}s p={tok_prob(rec['score'])} ETA {p['eta']}"
        print(line, flush=True)
        log.write(line + "\n")
        log.flush()
        write_json_atomic(run / "progress.json", p)

    def handle_single(d, s):
        """Sentences that are not batched: too short, long tier (whole attempt, then clause
        chunks)."""
        t1 = time.time()
        text = s["text"]
        n_tok = ntok(text)
        if len(words(text)) < MIN_WORDS:
            return mk(
                d, s["id"], text, s["hash"], None, None, ["skipped:too short"], "skipped_short", 0.0
            )
        graph = None
        is_redo = s["id"] in again
        beams = rb if is_redo else None
        extra = {"redo": True, "beams": rb} if is_redo else {}
        if n_tok <= TRAINED_TOKENS:
            graph, score, flags = run_parse(text, TRAINED_TOKENS, 768, beams)
        elif n_tok <= MAX_TOKENS:  # long tier: the whole sentence first (untested range)
            graph, score, flags = run_parse(text, MAX_TOKENS, MAX_NEW_LONG, beams)
            flags = flags + ["long_input"]
        if n_tok <= TRAINED_TOKENS or graph:
            return mk(
                d,
                s["id"],
                text,
                s["hash"],
                graph,
                score,
                flags,
                "ok" if graph else "no_graph",
                time.time() - t1,
                **extra,
            )
        kids = []  # whole attempt failed or too long: clause chunks, nothing is dropped
        for k, piece in enumerate(split_long(text, ntok, a.chunk_tokens), 1):
            cid, ch = f"{s['id']}.{k}", sha(piece)
            c = led.get(cid)
            if not (c and c.get("text_hash") == ch):
                t2 = time.time()
                g2, sc2, fl2 = run_parse(piece, TRAINED_TOKENS, 768)
                c = mk(
                    d,
                    cid,
                    piece,
                    ch,
                    g2,
                    sc2,
                    fl2 + [f"chunk_of:{s['id']}"],
                    "ok" if g2 else "no_graph",
                    time.time() - t2,
                    parent=s["id"],
                )
                append_ledger(fl, c)
                led[cid] = c
            kids.append(cid)
        return mk(
            d,
            s["id"],
            text,
            s["hash"],
            None,
            None,
            [f"split:{len(kids)}_chunks", f"input_tokens:{n_tok}"],
            "split",
            time.time() - t1,
            children=kids,
            **extra,
        )

    try:
        for d in docs:
            sents = splits[d["doc_id"]]["sentences"]
            pending = [
                s
                for s in sents
                if not (led.get(s["id"]) and led[s["id"]].get("text_hash") == s["hash"])
            ]
            # Why per document: the document is the unit of resume and output (its file is written
            # when all its sentences are done), so batches never
            # cross documents; a document has ~18 sentences, enough to fill batches. Normal-tier
            # sentences go through the model in length-sorted batches.
            normal = sorted(
                (
                    (ntok(s["text"]), s)
                    for s in pending
                    if s["id"] not in again
                    and len(words(s["text"])) >= MIN_WORDS
                    and ntok(s["text"]) <= TRAINED_TOKENS
                ),
                key=lambda x: x[0],
            )
            batched = {s["id"] for _, s in normal}
            for k in range(0, len(normal), max(1, a.batch_size)):
                if stop["now"]:
                    break
                group = [s for _, s in normal[k : k + max(1, a.batch_size)]]
                t1 = time.time()
                try:
                    res = (
                        parse_batch([s["text"] for s in group])
                        if len(group) > 1
                        else [run_parse(group[0]["text"], TRAINED_TOKENS, 768)]
                    )
                except Exception:  # e.g. out of memory: fall back to one by one for this group
                    res = [run_parse(s["text"], TRAINED_TOKENS, 768) for s in group]
                per = (time.time() - t1) / len(group)
                for s, (g, sc, flg) in zip(group, res):
                    emit(
                        mk(
                            d,
                            s["id"],
                            s["text"],
                            s["hash"],
                            g,
                            sc,
                            flg,
                            "ok" if g else "no_graph",
                            per,
                        )
                    )
            for s in pending:
                if stop["now"]:
                    break
                if s["id"] not in batched:
                    emit(handle_single(d, s))
            if (
                all(s["id"] in led and led[s["id"]].get("text_hash") == s["hash"] for s in sents)
                and sents
            ):
                if pending or not (run / "docs" / f"{d['doc_id']}.txt").exists():
                    render_doc(d, sents, led, run)
            if stop["now"]:
                break
    finally:
        fl.close()
        log.close()
        lock.unlink(missing_ok=True)
        p = progress(docs, splits, led, run)
        write_json_atomic(run / "progress.json", p)
        print(
            "\nfinished" if not stop["now"] else "\nstopped",
            f"({cnt['n_run']} sentences this session, {fmt_t(time.time() - t0)})",
        )
        print_status(p)


if __name__ == "__main__":
    main()
