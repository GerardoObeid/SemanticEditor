"""Split the 102 new documents of the v2 dataset into sentences, keeping the original spelling.

    venv/bin/python dataset/code/v2/split_new_docs.py

Reads dataset/corpus/raw.jsonl and dataset/data/v2/new102/doc_ids.json, writes to
dataset/data/v2/new102/:
  sentences.jsonl       one row per kept sentence: uid, doc_id, text (the parser input of
                        training/sentence_parser/predict.py)
  dropped_pieces.jsonl  every piece we did not keep, with the reason

Rules (an audit of v1 found these problems):
- The text is never tokenised here. The parser tokenises its own input (`words()` in predict.py:
  "do n't", "House 's") and the older data stored that tokenised form as `text`; we store the
  original text.
- Titles, headings, list items and one-word fragments are dropped, each with its reason. A prefix glued to
  a sentence ("Introduction :", "Step 1 :") is removed and the sentence is kept.
- Only whitespace is normalised (runs of blanks become one space; the line breaks that wrap
  arXiv abstracts become spaces).
"""

import json
import re
from pathlib import Path

import nltk

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "dataset/data/v2/new102"
END = (".", "!", "?", '"', "'", ")", "”", "’")
PREFIX = re.compile(
    r"^(?:step\s*\d+|introduction|conclusion|overview|background|summary|tips?|warnings?)\s*:\s+",
    re.I,
)
LIST_ITEM = re.compile(r"^(?:[-*•]\s+|\d+[.)]\s+)")


def lines_of(doc):
    """Lines of the text; the hard line wraps of arXiv abstracts are joined first."""
    text = doc["text"]
    if "arxiv" in doc["source"].lower():
        text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    return [re.sub(r"\s+", " ", line).strip() for line in text.split("\n")]


def split_doc(doc):
    kept, dropped = [], []
    lines = lines_of(doc)
    first = next((i for i, line in enumerate(lines) if line), None)
    for i, line in enumerate(lines):
        if not line:
            continue
        words = len(line.split())
        if line.startswith("#"):
            dropped.append((line, "heading marker"))
        elif LIST_ITEM.match(line):
            dropped.append((line, "list item"))
        elif i == first and not line.endswith(END):
            dropped.append((line, "title"))
        elif not line.endswith(END) and words < 12:
            dropped.append((line, "heading or fragment without end punctuation"))
        else:
            line = PREFIX.sub("", line)
            for piece in nltk.sent_tokenize(line):
                piece = piece.strip()
                if len(piece.split()) < 2 or not re.search(r"[A-Za-z]{2}", piece):
                    dropped.append((piece, "fragment under 2 words"))
                else:
                    kept.append(piece)
    return kept, dropped


def main():
    wanted = [d["doc_id"] for d in json.loads((OUT / "doc_ids.json").read_text())]
    corpus = {}
    for line in (ROOT / "dataset/corpus/raw.jsonl").open():
        row = json.loads(line)
        corpus[row["doc_id"]] = row
    sentences, pieces, per_doc = [], [], {}
    for doc_id in wanted:
        kept, dropped = split_doc(corpus[doc_id])
        per_doc[doc_id] = len(kept)
        for n, text in enumerate(kept, 1):
            sentences.append({"uid": f"{doc_id}-s{n:03d}", "doc_id": doc_id, "text": text})
        for text, reason in dropped:
            pieces.append({"doc_id": doc_id, "text": text, "reason": reason})
    for name, rows in (("sentences", sentences), ("dropped_pieces", pieces)):
        with (OUT / f"{name}.jsonl").open("w") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    counts = sorted(per_doc.values())
    print(len(wanted), "documents,", len(sentences), "sentences,", len(pieces), "dropped pieces")
    print("sentences per document: min", counts[0], "median", counts[len(counts) // 2], "max", counts[-1])


if __name__ == "__main__":
    main()
