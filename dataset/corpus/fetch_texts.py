"""Fetch a small, diverse sample of raw texts from open Hugging Face datasets (texts only: labels
are ignored).

    python3 dataset/corpus/fetch_texts.py                 # ~300 docs, seed 0, batch `first_set`
    python3 dataset/corpus/fetch_texts.py --per-source 5  # quick test
    # LONG, COMPLETE, prose-only documents (for document-level work): never truncated, a second
    # batch in the same file, with their own ids
    python3 dataset/corpus/fetch_texts.py --batch long_set --min-sentences 80 --max-sentences 200 --prose-only \
        --sources wikimedia/wikipedia:20231101.en --per-source 40 --id-start 1000

FASTER for a strict filter: download the source's parquet file once and filter it locally (--local key=file, repeatable). The public
rows API is throttled (about 3 s per page) and long documents are rare, so sampling pages can take
an hour; a file is filtered in seconds.
Reading parquet needs `pyarrow`, which is NOT in the project venv: run this mode with a Python that
has it. Example:
    <python with pyarrow> dataset/corpus/fetch_texts.py --batch long_set --min-sentences 80 --max-sentences 200 --prose-only --id-start 1000 \
        --per-source 40 --local wikimedia/wikipedia:20231101.en=/path/0000.parquet --sources wikimedia/wikipedia:20231101.en
(parquet files: https://huggingface.co/datasets/<dataset>/resolve/refs%2Fconvert%2Fparquet/<config>/train/0000.parquet)

With --min-sentences a document is kept WHOLE or not at all (MAX_CHARS is ignored; a document above --max-sentences is skipped, never cut).
Sentences are counted with the project's own splitter (generate_graphs.split_document), so the count
is the one the parser will see.
--prose-only rejects LaTeX/maths, markup, tables, list-heavy and number-heavy texts (reasons are counted in sources.json).

Uses only the standard library and the public datasets-server API (no `datasets`/pyarrow needed, no
token).
Output: corpus/downloads/raw.jsonl, ONE file for every batch (one doc per line: doc_id, domain, source,
config, row, licence_card, text, n_chars_orig, truncated, batch). A rerun replaces only the rows of
its own --batch. corpus/downloads/sources.json has, per batch and per source: the licence read from
the dataset card, requested/kept counts and failures.
Sources that fail (API down, empty) are skipped and listed in sources.json, never silently.
"""

import argparse, ast, json, random, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

API = "https://datasets-server.huggingface.co/rows"
HUB = "https://huggingface.co/api/datasets/"
OUT = Path(__file__).resolve().parent / "downloads"
MAX_CHARS = 4000  # long documents are cut at a paragraph/sentence boundary (flag `truncated`)
MIN_CHARS = 300


def _text_fumika(row):
    t = row.get("text")
    try:
        v = ast.literal_eval(t) if isinstance(t, str) and t.startswith("[") else t
        return "\n\n".join(v) if isinstance(v, list) else v
    except Exception:
        return t


# domain, dataset, config, text getter, row filter, page length to fetch per request
SOURCES = [
    ("stories_synthetic", "roneneldan/TinyStories", "default", lambda r: r["text"], None, 5),
    ("stories_synthetic", "HuggingFaceTB/cosmopedia", "stories", lambda r: r["text"], None, 5),
    ("howto_synthetic", "HuggingFaceTB/cosmopedia", "wikihow", lambda r: r["text"], None, 5),
    (
        "news",
        "Fumika/Wikinews-multilingual",
        "default",
        _text_fumika,
        lambda r: r.get("lang") == "en",
        100,
    ),
    ("news", "kernelmachine/open-license-corpus", "ccby_wikinews", lambda r: r["text"], None, 5),
    ("science", "UniverseTBD/arxiv-abstracts-large", "default", lambda r: r["abstract"], None, 5),
    ("encyclopedia", "wikimedia/wikipedia", "20231101.en", lambda r: r["text"], None, 5),
]


def get(url, tries=6, pause=1.5):
    """GET json, throttled; on 429 waits (Retry-After or 30 s * attempt), other errors back off 3 s
    * attempt."""
    err = "unknown"
    for i in range(tries):
        time.sleep(pause)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "umr-dataset-generation"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
            time.sleep(
                float(e.headers.get("Retry-After") or 30 * (i + 1))
                if e.code == 429
                else 3 * (i + 1)
            )
        except Exception as e:
            err = str(e)[:120]
            time.sleep(3 * (i + 1))
    raise RuntimeError(err)


def card_license(ds):
    try:
        lic = (get(HUB + ds, tries=3).get("cardData") or {}).get("license")
        return lic
    except Exception:
        return "unavailable"


def clean(t):
    t = re.sub(r"[ \t]+", " ", t.replace("\r", ""))
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def truncate(t):
    if len(t) <= MAX_CHARS:
        return t, False
    cut = t[:MAX_CHARS]
    k = max(cut.rfind("\n\n"), cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[: k + 1].strip() if k > MIN_CHARS else cut.strip()), True


APPENDIX = re.compile(
    r"^(see also|references|notes|notes and references|footnotes|citations|sources|bibliography|further reading|external links|works cited|gallery|discography|filmography|selected works|publications)\s*:?\s*$",
    re.I,
)


def cut_appendix(t):
    """Wikipedia-style end sections (reference and link lists) are not prose: drop everything from
    the first such heading. -> (text, cut?)"""
    lines = t.split("\n")
    for i, l in enumerate(lines):
        if APPENDIX.match(l.strip()) and i > len(lines) * 0.3:
            return "\n".join(lines[:i]).strip(), True
    return t, False


LATEX = re.compile(r"\\[a-zA-Z]{2,}|\$[^$\n]{1,80}\$|\{\\|[\^_]\{|\\\(|\\\[")
MARKUP = re.compile(r"\{\{|\}\}|\[\[|\]\]|<[a-zA-Z/][^>]{0,40}>|&[a-z]+;|^\s*[|!]|\|-|```", re.M)


def prose_problems(t):
    """Reasons why a text is not clean running prose (empty list = fine). Heuristics: they reject
    too much rather than too little."""
    out = []
    if LATEX.search(t):
        out.append("latex_or_maths")
    if MARKUP.search(t):
        out.append("markup_or_table")
    if len(re.findall(r"https?://|www\.", t)) > 1:
        out.append("urls")
    lines = [l.strip() for l in t.split("\n") if l.strip()]
    short = sum(len(l) for l in lines if len(l.split()) < 8 and l[-1] not in ".!?\"')")
    if short > 0.08 * len(t):
        out.append("list_heavy")
    if sum(c.isdigit() for c in t) > 0.04 * len(t):
        out.append("number_heavy")
    if sum(ord(c) > 591 for c in t) > 0.01 * len(t):
        out.append("non_latin_script")
    if len(re.findall(r"[=+*/<>^~]|\b[a-zA-Z]\s*=\s*", t)) > 0.004 * len(t):
        out.append("formula_like")
    return out


_SPLIT = None


def n_sentences(t):
    global _SPLIT
    if _SPLIT is None:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "code" / "parse"))
        from generate_graphs import split_document  # standard library only at import time

        _SPLIT = split_document
    return len(_SPLIT(t)[0])


def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())[:300]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-source", type=int, default=60)  # 8 sources x 60 ~ 400
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--batch",
        default="first_set",
        help="name of this download in downloads/raw.jsonl (field `batch`); running it again replaces only the documents of this batch",
    )
    ap.add_argument(
        "--min-sentences",
        type=int,
        default=0,
        help="keep only documents with at least this many sentences; they are kept WHOLE (no truncation)",
    )
    ap.add_argument(
        "--max-sentences",
        type=int,
        default=0,
        help="with --min-sentences: skip (never cut) documents above this",
    )
    ap.add_argument(
        "--prose-only",
        action="store_true",
        help="reject LaTeX/maths, markup, tables, list-heavy and number-heavy texts",
    )
    ap.add_argument(
        "--sources", default="", help="comma-separated dataset:config keys to use (default: all)"
    )
    ap.add_argument(
        "--pages-per-doc",
        type=int,
        default=60,
        help="with --min-sentences: give up on a source after per-source x this many pages (long documents are rare in most sources)",
    )
    ap.add_argument(
        "--local",
        action="append",
        default=[],
        metavar="KEY=FILE",
        help="filter a downloaded parquet file of this source instead of sampling the API (needs pyarrow)",
    )
    ap.add_argument(
        "--avoid",
        action="append",
        default=[],
        metavar="RAW_JSONL",
        help="skip documents already present in this raw.jsonl (e.g. downloads/raw.jsonl)",
    )
    ap.add_argument(
        "--id-start",
        type=int,
        default=0,
        help="first document number (d<NNNN>); use a range that does not collide with the ids already in downloads/raw.jsonl",
    )
    a = ap.parse_args()
    rng = random.Random(a.seed)
    global OUT
    OUT = Path(__file__).resolve().parent / "downloads"
    whole = a.min_sentences > 0
    tag = (f"_min{a.min_sentences}_max{a.max_sentences}" if whole else "") + (
        "_prose" if a.prose_only else ""
    )
    want = {x.strip() for x in a.sources.split(",") if x.strip()}
    local = dict(x.split("=", 1) for x in a.local)
    OUT.mkdir(parents=True, exist_ok=True)
    seen, docs, report = set(), [], {}
    full = (
        []
        # normalised full texts kept so far: the same article can come from two sources with a different
        # first line
    )

    def nfull(t):
        return re.sub(r"[^a-z0-9]", "", t.lower())

    def is_dup(t):
        x = nfull(t)
        probe = x[len(x) // 2 : len(x) // 2 + 160]
        return bool(probe) and any(
            probe in y or y[len(y) // 2 : len(y) // 2 + 160] in x for y in full
        )

    for f in a.avoid:
        for l in open(f):
            full.append(nfull(json.loads(l)["text"]))
    parts = OUT / "_cache" / a.batch
    parts.mkdir(
        parents=True, exist_ok=True
    )  # one file per finished source: a rerun resumes, never refetches
    for domain, ds, cfg, getter, keep, plen in SOURCES:
        key = f"{ds}:{cfg}"
        if want and key not in want:
            continue
        pf = parts / (re.sub(r"[^A-Za-z0-9]+", "_", key) + f"_s{a.seed}_n{a.per_source}{tag}.json")
        if pf.exists():
            saved = json.load(open(pf))
            report[key] = saved["report"]
            for g in saved["docs"]:
                seen.add(norm(g["text"]))
                docs.append(g)
                full.append(nfull(g["text"]))
            print(f"{key}: loaded {len(saved['docs'])} from cache", flush=True)
            continue
        rep = report[key] = {
            "domain": domain,
            "licence_card": card_license(ds),
            "requested": a.per_source,
            "kept": 0,
            "error": None,
        }
        try:
            if key in local:  # a downloaded file: every row is a candidate, in seeded random order
                import pyarrow.parquet as pq

                rows = pq.read_table(local[key]).to_pylist()
                total = len(rows)
                order = list(range(total))
                rng.shuffle(order)
                pages = ([{"row": rows[i], "row_idx": i}] for i in order)
                max_attempts = total
                rep["mode"] = "local file " + Path(local[key]).name
            else:
                if whole:
                    plen = max(plen, 20)  # long documents are rare: look at more rows per page
                q = lambda off, n: get(
                    f"{API}?dataset={urllib.parse.quote(ds)}&config={cfg}&split=train&offset={off}&length={n}"
                )
                total = q(0, 1).get("num_rows_total") or 0
                pages = (
                    q(rng.randrange(0, max(1, total - plen)), plen).get("rows", [])
                    for _ in iter(int, 1)
                )
                max_attempts = a.per_source * (a.pages_per_doc if whole else 8)
            if not total:
                raise RuntimeError("no rows returned")
            rep["rows_total"] = total
            got, attempts, rejected = [], 0, rep.setdefault("rejected", {})

            def reject(why):
                rejected[why] = rejected.get(why, 0) + 1

            for page in pages:
                if len(got) >= a.per_source or attempts >= max_attempts:
                    break
                attempts += 1
                for item in page:
                    row = item["row"]
                    if keep and not keep(row):
                        continue
                    try:
                        t = getter(row)
                    except Exception:
                        continue
                    if not isinstance(t, str):
                        continue
                    t = clean(t)
                    if len(t) < MIN_CHARS or norm(t) in seen:
                        continue
                    seen.add(norm(t))
                    n0 = len(t)
                    extra = {}
                    if (
                        whole
                        # complete documents only: measured with the parser's own splitter, never cut
                    ):
                        if n0 < a.min_sentences * 60:
                            reject("too_short")
                            continue  # cheap pre-filter (a sentence is rarely under 60 characters)
                        t, cut = cut_appendix(t)
                        ns = n_sentences(t)
                        if ns < a.min_sentences:
                            reject("too_short")
                            continue
                        if a.max_sentences and ns > a.max_sentences:
                            reject("too_long")
                            continue
                        trunc, extra = False, {"n_sentences": ns, "appendix_cut": cut}
                    if a.prose_only:
                        why = prose_problems(t)
                        if why:
                            for w in why:
                                reject(w)
                            continue
                    if whole and is_dup(t):
                        reject("duplicate")
                        continue
                    if not whole:
                        t, trunc = truncate(t)
                    full.append(nfull(t))
                    got.append(
                        {
                            "domain": domain,
                            "source": ds,
                            "config": cfg,
                            "row": item["row_idx"],
                            "licence_card": rep["licence_card"],
                            "text": t,
                            "n_chars_orig": n0,
                            "truncated": trunc,
                            **extra,
                        }
                    )
                    print(
                        f"  {key}: {len(got)}/{a.per_source} (pages tried {attempts})", flush=True
                    )
                    break  # at most one doc per random page, for diversity
            for g in got[: a.per_source]:
                docs.append(g)
            rep["kept"] = min(len(got), a.per_source)
        except Exception as e:
            rep["error"] = str(e)
        if rep["kept"] and not rep["error"] and (rep["kept"] == a.per_source or not whole):
            json.dump(
                {"report": rep, "docs": docs[len(docs) - rep["kept"] :]},
                open(pf, "w"),
                ensure_ascii=False,
            )
        print(
            f"{key}: kept {rep['kept']}/{a.per_source} licence={rep['licence_card']} {('ERROR ' + rep['error']) if rep['error'] else ''}",
            flush=True,
        )
    if not docs:
        sys.exit(
            "no documents fetched (rate limit or API down?): raw.jsonl NOT overwritten; rerun later, finished sources are cached"
        )
    rng.shuffle(docs)
    for i, d in enumerate(docs):
        d["doc_id"] = f"d{i + a.id_start:04d}"
    raw, src = OUT / "raw.jsonl", OUT / "sources.json"
    old = [json.loads(l) for l in open(raw)] if raw.exists() else []
    old_src = json.load(open(src)) if src.exists() else {}
    with open(raw, "w") as f:  # one file for every batch: only the rows of this batch are replaced
        for d in [x for x in old if x.get("batch") != a.batch]:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
        for d in docs:
            row = {"doc_id": d.pop("doc_id"), **d, "batch": a.batch}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    old_src[a.batch] = {"seed": a.seed, "total_docs": len(docs), "sources": report}
    json.dump(old_src, open(src, "w"), indent=1)
    print("wrote", len(docs), "docs to", OUT)


if __name__ == "__main__":
    main()
