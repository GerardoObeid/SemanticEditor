"""Write dataset/data/ATTRIBUTION.jsonl: where every document's text comes from and under which licence.

One row per document used in v1, v2, v3/reviewed or v3/expansion. The source fields are copied from
dataset/corpus/raw.jsonl (the pool every document was drawn from; doc_ids are the same).

The licence of the TEXT is the licence of the original work, which is not always the licence on the
Hugging Face dataset card:
  - kernelmachine/open-license-corpus, config ccby_wikinews: card says apache-2.0, text is Wikinews (CC BY 2.5).
  - UniverseTBD/arxiv-abstracts-large: card says afl-3.0, text is arXiv metadata, released by arXiv
    under CC0 1.0 (https://info.arxiv.org/help/license/index.html, "Metadata license").
  - arxiv.org papers (abstract + introduction): the paper's own licence, read from arXiv OAI-PMH at fetch time.

release_licence is the licence the document is published under in our release: CC BY-SA 4.0, except
TinyStories, whose CDLA-Sharing-1.0 asks that the data be shared under the same agreement.

Usage: python3 dataset/code/v2/make_attribution.py   (reads only; overwrites ATTRIBUTION.jsonl)
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]  # dataset/
DATA = ROOT / "data"
RAW = ROOT / "corpus" / "raw.jsonl"
OUT = DATA / "ATTRIBUTION.jsonl"

SETS = {
    "v1": (DATA / "v1" / "clean_docs.jsonl"),
    "v2": (DATA / "v2" / "sentences.jsonl"),
    "v3/reviewed": (DATA / "v3" / "reviewed" / "sentences.jsonl"),
    "v3/expansion": (DATA / "v3" / "expansion" / "model_output" / "sentences.jsonl"),
}

CC = "https://creativecommons.org/licenses/"
# source -> (original work, author/credit, content licence, licence URL)
SOURCES = {
    "wikimedia/wikipedia": ("English Wikipedia (dump 2023-11-01)", "Wikipedia contributors",
                            "CC-BY-SA-3.0 (also GFDL)", CC + "by-sa/3.0/"),
    "Fumika/Wikinews-multilingual": ("English Wikinews", "Wikinews contributors",
                                     "CC-BY-2.5", CC + "by/2.5/"),
    "kernelmachine/open-license-corpus": ("English Wikinews (via the Open License Corpus, config ccby_wikinews)",
                                          "Wikinews contributors", "CC-BY-2.5", CC + "by/2.5/"),
    "roneneldan/TinyStories": ("TinyStories (synthetic stories, Eldan & Li 2023)", "R. Eldan, Y. Li",
                               "CDLA-Sharing-1.0", "https://cdla.dev/sharing-1-0/"),
    "HuggingFaceTB/cosmopedia": ("Cosmopedia (synthetic text, Hugging Face)", "Hugging Face (HuggingFaceTB)",
                                 "Apache-2.0", "https://www.apache.org/licenses/LICENSE-2.0"),
    "UniverseTBD/arxiv-abstracts-large": ("arXiv abstract (metadata)", "the paper's authors, via arXiv",
                                          "CC0-1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
}
ARXIV_LIC = {
    "cc-by-4.0": "CC-BY-4.0",
    "cc-by-sa-4.0": "CC-BY-SA-4.0",
    "cc0-1.0": "CC0-1.0",
}


def doc_ids(path):
    return {json.loads(line)["doc_id"] for line in open(path)}


def main():
    raw = {}
    for line in open(RAW):
        r = json.loads(line)
        raw[r["doc_id"]] = r
    used = {}
    for name, path in SETS.items():
        for d in doc_ids(path):
            used.setdefault(d, []).append(name)

    rows, missing = [], []
    for d in sorted(used):
        r = raw.get(d)
        if r is None:
            missing.append(d)
            continue
        src = r["source"]
        row = {"doc_id": d, "used_in": used[d], "domain": r.get("domain"),
               "source": src, "config": r.get("config"), "row": r.get("row"),
               "licence_on_dataset_card": r.get("licence_card")}
        if src == "arxiv.org":
            lic = ARXIV_LIC[r["licence_card"]]
            row.update(original_work="arXiv paper (abstract + introduction)",
                       credit="the paper's authors", title=r.get("title"), url=r.get("url"),
                       arxiv_version=r.get("version"), content_licence=lic,
                       licence_url=r.get("licence_url"))
        else:
            work, credit, lic, url = SOURCES[src]
            row.update(original_work=work, credit=credit, content_licence=lic, licence_url=url,
                       url=f"https://huggingface.co/datasets/{src}")
        row["share_alike"] = any(x in row["content_licence"] for x in ("SA", "Sharing"))
        row["release_licence"] = ("CDLA-Sharing-1.0" if src == "roneneldan/TinyStories" else "CC-BY-SA-4.0")
        row["changes"] = ("text cleaned (markup, maths, tables removed), split into sentences, "
                          "annotated with UMR graphs")
        rows.append(row)

    if missing:
        raise SystemExit(f"doc_ids not in corpus/raw.jsonl: {missing[:10]} ({len(missing)})")
    with open(OUT, "w") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"wrote {OUT} ({len(rows)} documents)")
    for name in SETS:
        c = Counter(x["content_licence"] for x in rows if name in x["used_in"])
        print(f"  {name}: {dict(c)}")


if __name__ == "__main__":
    main()
