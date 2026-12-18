"""Fetch open-licence arXiv papers (abstract + introduction) and clean them into prose for UMR.

Why: arXiv abstracts alone are about 6 sentences, too short for the document level and too few
sentences for a balanced source (docs/EXPANSION_PLAN.md, option B, 2026-12-12). A paper's abstract
plus its introduction gives 15-40 sentences of academic prose, the genre where the parser was weak.

Licences: only papers whose own arXiv licence is CC BY 4.0, CC BY-SA 4.0 or CC0 1.0 (read from the
arXiv OAI-PMH record of each paper). arXiv's default licence and every NC / ND licence are skipped.
The licence URL, the paper id, version and title are stored for attribution.

Text: the HTML rendering of the paper (arxiv.org/html/<id>, LaTeXML). Kept: the abstract and the
paragraphs that sit directly in the section titled "Introduction" (not its subsections, which are
mostly related work). Cleaning, per sentence, every step counted in the output:
  - citations: a parenthetical citation (citep, numeric [12]) is removed; a narrative citation keeps
    the author names and loses the year or number ("Smith et al. (2020) show" -> "Smith et al. show");
    a sentence that STARTS with a parenthetical citation (used as its subject) is dropped;
  - footnotes, figures, tables, equations, algorithms, lists and code blocks are removed;
  - inline maths: a formula that is only a number or a short plain word ("10", "5%") is replaced by
    its text; any other formula marks its sentence, and the sentence is dropped (no [MATH] placeholders
    in the data);
  - sentences with URLs, leftover LaTeX or markup characters, or unbalanced brackets are dropped;
  - whitespace and the quote/dash characters are normalised later by append_batch.py, which also
    applies the corpus's own prose checks (build_corpus.problems).
A paper is kept if at least MIN_SENT sentences survive and at most 60 (longer ones are capped later,
at a paragraph boundary, by the sentence splitter).

    venv/bin/python dataset/corpus/fetch_arxiv_papers.py --per-set 20 --seed 102 --batch bal_arxiv_papers --id-start 2300

Stages the rows in downloads/_BATCH.jsonl and a report (counts per set, licences, every drop reason);
`--merge` then moves them into downloads/raw.jsonl and sources.json (rows of the same batch replaced).
Polite: one request every 3 seconds, as arXiv asks.
"""

import argparse
import json
import random
import re
import time
import urllib.request
from collections import Counter
from pathlib import Path

import nltk
from bs4 import BeautifulSoup

HERE = Path(__file__).resolve().parent
OUT = HERE / "downloads"
OAI = "https://oaipmh.arxiv.org/oai?verb=ListRecords&metadataPrefix=arXiv&set={set}&from={day}&until={day}"
UA = {"User-Agent": "umr-dataset-builder/1.0 (research corpus; polite, 1 request per 3 s)"}
OPEN = {
    "http://creativecommons.org/licenses/by/4.0/": "cc-by-4.0",
    "http://creativecommons.org/licenses/by-sa/4.0/": "cc-by-sa-4.0",
    "http://creativecommons.org/publicdomain/zero/1.0/": "cc0-1.0",
}
# sets and the days whose records we list (a weekday gives about 300-1,300 records per set)
SETS = ["cs", "stat", "eess", "q-bio", "econ", "q-fin", "physics"]
DAYS = ["2025-03-04", "2025-04-08", "2025-05-13", "2025-06-10"]
MIN_SENT = 12
SIMPLE_MATH = re.compile(r"^\s*[\d.,]+\s*\\?%?\s*$|^\s*[A-Za-z]{2,12}\s*$")
BAD_CHARS = re.compile(r"[\\{}$^_|<>=]|https?://|www\.")
_last = [0.0]


def get(url, binary=False):
    wait = 3.0 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                _last[0] = time.time()
                data = r.read()
                return data if binary else data.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            _last[0] = time.time()
            if getattr(e, "code", None) == 404:
                return None
            time.sleep(10 * (attempt + 1))
    return None


def list_records(set_, day):
    xml = get(OAI.format(set=set_, day=day)) or ""
    out = []
    for rec in re.findall(r"<record>(.*?)</record>", xml, re.S):
        lic = re.search(r"<license>(.*?)</license>", rec)
        pid = re.search(r"<id>(.*?)</id>", rec)
        if not pid:
            continue
        title = re.search(r"<title>(.*?)</title>", rec, re.S)
        cats = re.search(r"<categories>(.*?)</categories>", rec)
        out.append({"id": pid.group(1), "licence_url": lic.group(1) if lic else "",
                    "title": re.sub(r"\s+", " ", title.group(1)).strip() if title else "",
                    "categories": cats.group(1) if cats else ""})
    return out


def clean_paragraph(p, stats):
    """The text of one LaTeXML paragraph, citations and maths handled; complex maths -> sentinel."""
    for tag in p.select(".ltx_note, .ltx_equation, .ltx_equationgroup, figure, table, .ltx_itemize, "
                        ".ltx_enumerate, .ltx_listing, .ltx_algorithm, .ltx_verbatim"):
        tag.decompose()
    for m in p.find_all("math"):
        alt = m.get("alttext", "")
        if SIMPLE_MATH.match(alt):
            m.replace_with(alt.replace("\\%", "%").strip())
            stats["math_simple_kept"] += 1
        else:
            m.replace_with(" ░MATH░ ")
            stats["math_complex"] += 1
    for c in p.select("cite"):
        cls = " ".join(c.get("class", []))
        txt = c.get_text(" ", strip=True)
        if "citet" in cls or "citeauthor" in cls:  # narrative: keep the names
            names = re.sub(r"\s*[\[(][^\])]*[\])]", "", txt).strip(" ,;")
            c.replace_with(names)
            stats["citation_narrative"] += 1
        else:
            c.replace_with(" ▒CITE▒ ")
            stats["citation_parenthetical"] += 1
    text = p.get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text)
    return text


def sentences_of(text, stats):
    kept = []
    for s in nltk.sent_tokenize(text):
        s = s.strip()
        if re.match(r"^\W*▒CITE▒", s):
            stats["drop_sentence_starts_with_citation"] += 1
            continue
        s = re.sub(r"\s*▒CITE▒(\s*[,;]\s*▒CITE▒)*", "", s)
        s = re.sub(r"\(\s*[,;]?\s*\)|\[\s*[,;]?\s*\]", "", s)  # brackets left empty
        s = re.sub(r"\s+([,.;:!?])", r"\1", s)
        s = re.sub(r"\s+", " ", s).strip()
        if "░MATH░" in s:
            stats["drop_sentence_with_maths"] += 1
        elif BAD_CHARS.search(s):
            stats["drop_sentence_url_or_markup"] += 1
        elif s.count("(") != s.count(")") or s.count("[") != s.count("]"):
            stats["drop_sentence_unbalanced_brackets"] += 1
        elif len(s.split()) < 4 or not s.endswith((".", "!", "?")):
            stats["drop_sentence_fragment"] += 1
        else:
            kept.append(s)
    return kept


def paper_text(pid, stats):
    html = get(f"https://arxiv.org/html/{pid}")
    if not html or "ltx_document" not in html:
        stats["paper_no_html"] += 1
        return None, None
    soup = BeautifulSoup(html, "html.parser")
    paras = []
    ab = soup.select_one(".ltx_abstract")
    if ab:
        for p in ab.select("p.ltx_p"):
            paras.append(clean_paragraph(p, stats))
    intro = None
    for sec in soup.select("section.ltx_section"):
        h = sec.find(["h2"], class_="ltx_title")
        if h and re.search(r"introduction", h.get_text(" ", strip=True), re.I):
            intro = sec
            break
    if not ab or intro is None:
        stats["paper_no_abstract_or_introduction"] += 1
        return None, None
    for div in intro.find_all("div", class_="ltx_para", recursive=False):
        for p in div.find_all("p", class_="ltx_p"):
            paras.append(clean_paragraph(p, stats))
    out = []
    for para in paras:
        sents = sentences_of(para, stats)
        if sents:
            out.append(" ".join(sents))
    version = re.search(r'(?:arxiv\.org/abs/|arXiv:)' + re.escape(pid) + r'(v\d+)', html)
    return "\n\n".join(out), (version.group(1) if version else "")


def merge(batch):
    """Move the staged batch into downloads/raw.jsonl (rows of the same batch replaced) and its report
    into sources.json. Run when no other download is writing raw.jsonl."""
    rows = [json.loads(l) for l in open(OUT / f"_{batch}.jsonl")]
    old = [json.loads(l) for l in open(OUT / "raw.jsonl")]
    with open(OUT / "raw.jsonl", "w") as f:
        for d in [d for d in old if d.get("batch") != batch] + rows:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    src = json.loads((OUT / "sources.json").read_text())
    src[batch] = json.loads((OUT / f"_{batch}.report.json").read_text())
    (OUT / "sources.json").write_text(json.dumps(src, indent=1))
    (OUT / f"_{batch}.jsonl").unlink()
    (OUT / f"_{batch}.report.json").unlink()
    print("merged", len(rows), "documents of", batch)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-set", type=int, default=20)
    ap.add_argument("--seed", type=int, default=102)
    ap.add_argument("--batch", default="bal_arxiv_papers")
    ap.add_argument("--id-start", type=int, default=2300)
    ap.add_argument("--merge", action="store_true", help="only move a finished staged batch into raw.jsonl")
    a = ap.parse_args()
    if a.merge:
        return merge(a.batch)
    rng = random.Random(a.seed)
    stats, licences, docs, per_set = Counter(), Counter(), [], {}
    existing = [json.loads(l) for l in open(OUT / "raw.jsonl")]
    seen_ids = {d.get("row") for d in existing if d.get("source") == "arxiv.org"}
    for set_ in SETS:
        cands = []
        for day in DAYS:
            recs = list_records(set_, day)
            for r in recs:
                licences[r["licence_url"] or "none"] += 1
            cands += [r for r in recs if r["licence_url"] in OPEN and r["id"] not in seen_ids]
            if len(cands) > a.per_set * 6:
                break
        uniq = {c["id"]: c for c in cands}
        cands = list(uniq.values())
        rng.shuffle(cands)
        got = 0
        for c in cands:
            if got >= a.per_set:
                break
            text, version = paper_text(c["id"], stats)
            if not text:
                continue
            n = sum(len(nltk.sent_tokenize(p)) for p in text.split("\n\n"))
            if n < MIN_SENT:
                stats["paper_too_short_after_cleaning"] += 1
                continue
            seen_ids.add(c["id"])
            got += 1
            docs.append({"domain": "science_paper", "source": "arxiv.org", "config": "abstract+introduction",
                         "row": c["id"], "licence_card": OPEN[c["licence_url"]], "licence_url": c["licence_url"],
                         "title": c["title"], "categories": c["categories"], "version": version,
                         "url": f"https://arxiv.org/abs/{c['id']}{version}", "text": text,
                         "n_chars_orig": len(text), "truncated": False, "n_sentences": n, "oai_set": set_})
            print(f"  {set_}: {got}/{a.per_set} {c['id']} ({n} sentences)", flush=True)
        per_set[set_] = {"kept": got, "open_candidates": len(cands)}
    for i, d in enumerate(docs):
        d["doc_id"] = f"d{a.id_start + i:04d}"
    # staged in its own file first (another download may be writing raw.jsonl); --merge moves it in
    with open(OUT / f"_{a.batch}.jsonl", "w") as f:
        for d in docs:
            f.write(json.dumps({"doc_id": d.pop("doc_id"), **d, "batch": a.batch}, ensure_ascii=False) + "\n")
    (OUT / f"_{a.batch}.report.json").write_text(json.dumps(
        {"seed": a.seed, "total_docs": len(docs), "per_set": per_set,
         "licences_seen": dict(licences.most_common()), "cleaning": dict(stats)}, indent=1))
    print(json.dumps({"docs": len(docs), "per_set": per_set, "cleaning": dict(stats)}, indent=1))


if __name__ == "__main__":
    main()
