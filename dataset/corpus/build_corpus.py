"""Build the ONE corpus that every later step uses (sentence level and document level): complete
documents, clean prose, no maths.
No network, no model, deterministic. Run from the repo root:

    venv/bin/python dataset/corpus/build_corpus.py            # writes dataset/corpus/
    venv/bin/python dataset/corpus/build_corpus.py --check    # prints the counts, writes nothing

Input (never modified): downloads/raw.jsonl, ONE file with every downloaded document and a `batch`
field: first_set (the first fetch, 355 documents), first_set_refetched_whole (65 documents that the
old fetcher had cut at 4,000 characters, fetched again WHOLE: the whole text is what is stored) and
long_set (106 whole documents of 80-198 sentences, ids d1000...).

Per document, in this order:
    1. a document that is still cut (never fetched whole) is removed;
    2. reference/link sections at the end are dropped (fetch_texts.cut_appendix);
    3. the text is normalised as guideline S2 asks (one kind of quote and dash: code/gate TEXT_MAP),
       so the parser reads
       the same text the graphs are later checked against;
    4. the document is REMOVED if it contains LaTeX, formulas, markup or tables (reasons in
       removed.jsonl), or if it is still incomplete;
    5. other doubts (list-heavy, number-heavy, several URLs) do not remove it: they are written in
       `notes`.

Outputs in corpus/:
    raw.jsonl       the documents to parse and use: doc_id, domain, source, config, row,
    licence_card, text, n_sentences, origin, notes
    removed.jsonl   every document that was left out, with the reasons (the text is not copied; it
    stays in the input files)
    summary.json    counts by origin, domain, length band and removal reason
The parser reuses the graphs of sentences whose text did not change: see README section "Parsing the
corpus".
"""

import argparse, collections, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent  # dataset/corpus
PARENT = HERE.parent / "code" / "parse"  # generate_graphs.py
sys.path.insert(0, str(PARENT))
import fetch_texts as F
from generate_graphs import split_document, clean_text

TEXT_MAP = {
    "‘": "'",
    "’": "'",
    "“": '"',
    "”": '"',
    "–": "-",
    "—": "-",
    "…": "...",
    " ": " ",
}  # same table as code/gate/canonicalize.py
REMOVE = {
    "latex_or_maths",
    "formula_like",
    "markup_or_table",
}  # "contains LaTeX and this type of things"
LATEX = re.compile(
    r"\\[a-zA-Z]{2,}|\$[^$\s\d][^$\n]{0,80}\$|\{\\|[\^_]\{|\\\(|\\\["
)  # a dollar amount ("$5 ... $3") is not maths
BANDS = [(1, 9, "under 10"), (10, 29, "10-29"), (30, 79, "30-79"), (80, 10**6, "80 and more")]


def normalise(t):
    for a, b in TEXT_MAP.items():
        t = t.replace(a, b)
    return re.sub(r"[ \t]+", " ", t)


def problems(text):
    """Reasons a text is not clean prose. Judged on the text the parser will see (markdown marks and
    list bullets already stripped)."""
    t = re.sub(r"^\s*(?:[-*•]\s+|\d{1,2}[.)]\s+)", "", clean_text(text), flags=re.M)
    out = []
    if LATEX.search(t):
        out.append("latex_or_maths")
    if len(re.findall(r"[=^~<>|]|\w[ \t]*[+*][ \t]*\w", t)) > max(3, 0.002 * len(t)):
        out.append("formula_like")
    if F.MARKUP.search(t):
        out.append("markup_or_table")
    if len(re.findall(r"https?://|www\.", t)) > 1:
        out.append("urls")
    lines = [l.strip() for l in t.split("\n") if l.strip()]
    if sum(len(l) for l in lines if len(l.split()) < 8 and l[-1] not in ".!?\"')") > 0.08 * len(t):
        out.append("list_heavy")
    if sum(c.isdigit() for c in t) > 0.04 * len(t):
        out.append("number_heavy")
    if sum(ord(c) > 591 for c in t) > 0.01 * len(t):
        out.append("non_latin_script")
    return out


def load():
    """every downloaded document, once (downloads/raw.jsonl; `batch` says where it came from)"""
    p = HERE / "downloads" / "raw.jsonl"
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="print the counts, write nothing")
    ap.add_argument(
        "--force",
        action="store_true",
        help="write even if corpus/ was renumbered (see renumber_corpus.py): the ids will go back to the original ones",
    )
    a = ap.parse_args()
    kept, removed = [], []
    for d in load():
        org = d["batch"]  # first_set | first_set_refetched_whole | long_set
        if d.get("truncated"):  # cut by the fetcher and never fetched whole
            removed.append(
                {
                    "doc_id": d["doc_id"],
                    "domain": d["domain"],
                    "origin": org,
                    "reasons": ["text_incomplete"],
                }
            )
            continue
        text = normalise(F.cut_appendix(d["text"])[0]).strip()
        why = problems(text)
        n = len(split_document(text)[0])
        if n == 0:
            why.append("no_sentence")
        bad = [w for w in why if w in REMOVE or w == "no_sentence"]
        if bad:
            removed.append(
                {
                    "doc_id": d["doc_id"],
                    "domain": d["domain"],
                    "origin": org,
                    "reasons": why,
                    "n_sentences": n,
                }
            )
            continue
        kept.append(
            {
                "doc_id": d["doc_id"],
                "domain": d["domain"],
                "source": d["source"],
                "config": d["config"],
                "row": d["row"],
                "licence_card": d["licence_card"],
                "text": text,
                "n_sentences": n,
                "origin": org,
                "notes": why,
            }
        )
    ids = [d["doc_id"] for d in kept]
    assert len(ids) == len(set(ids)), "duplicate doc_id"
    band = lambda n: next(b for lo, hi, b in BANDS if lo <= n <= hi)
    summary = {
        "documents": len(kept),
        "sentences": sum(d["n_sentences"] for d in kept),
        "removed": len(removed),
        "by_origin": dict(collections.Counter(d["origin"] for d in kept)),
        "by_domain": {
            k: {
                "documents": v,
                "sentences": sum(d["n_sentences"] for d in kept if d["domain"] == k),
            }
            for k, v in sorted(collections.Counter(d["domain"] for d in kept).items())
        },
        "by_length": {b: sum(band(d["n_sentences"]) == b for d in kept) for _, _, b in BANDS},
        "kept_with_notes": dict(collections.Counter(w for d in kept for w in d["notes"])),
        "removed_by_reason": dict(
            collections.Counter(
                w
                for r in removed
                for w in r["reasons"]
                if w in REMOVE or w in ("text_incomplete", "no_sentence")
            )
        ),
        "removed_by_domain": dict(collections.Counter(r["domain"] for r in removed)),
    }
    print(json.dumps(summary, indent=1))
    if a.check:
        return
    out = HERE
    if (out / "id_map.json").exists() and not a.force:
        sys.exit(
            "corpus/ was renumbered (corpus/id_map.json exists): rebuilding would bring back the original ids and no longer match data/parse_v2. Move corpus/ and the run aside first, or use --force"
        )
    out.mkdir(exist_ok=True)
    with open(out / "raw.jsonl", "w", encoding="utf-8") as f:
        for d in sorted(kept, key=lambda x: x["doc_id"]):
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(out / "removed.jsonl", "w", encoding="utf-8") as f:
        for r in sorted(removed, key=lambda x: x["doc_id"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
