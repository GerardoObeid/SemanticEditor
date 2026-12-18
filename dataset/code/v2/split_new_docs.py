"""Split the 102 new documents of the v2 dataset into sentences, keeping the original spelling.

    venv/bin/python dataset/code/v2/split_new_docs.py [FOLDER] [--clean]   # default dataset/data/v2/new102
    --clean: the line and sentence cleaning of clean_text.py (used for dataset/data/v3/expansion only)

Reads dataset/corpus/raw.jsonl and dataset/data/v2/new102/doc_ids.json, writes to
dataset/data/v2/new102/:
  sentences.jsonl       one row per kept sentence: uid, doc_id, text (the parser input of
                        training/sentence_parser/predict.py)
  dropped_pieces.jsonl  every piece we did not keep, with the reason

Rules (an audit of v1 found these problems):
- The text is never tokenised here: it keeps the original spelling ("don't", not "do n't"). The
  spaced form of the older data came from the tokenised `text` of the first training sets.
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
import sys as _sys
CLEAN = "--clean" in _sys.argv  # expansion only: clean_text.py (v1/v2 sentences were made without it)
from collections import Counter as _Counter
CLEAN_STATS = _Counter()
if len(_sys.argv) > 1 and not _sys.argv[1].startswith("--"):  # another set of documents: its folder, which holds doc_ids.json
    OUT = Path(_sys.argv[1]).resolve()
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


def split_doc(doc, cap=0):
    """cap > 0: keep whole paragraphs (lines) only while the document stays within `cap` sentences;
    the rest is left out and counted as one dropped piece (a cut at a paragraph boundary)."""
    kept, dropped = [], []
    lines = lines_of(doc)
    first = next((i for i, line in enumerate(lines) if line), None)
    for i, line in enumerate(lines):
        if not line:
            continue
        if CLEAN:
            import clean_text as C
            raw_line, line = line, C.clean_line(line, CLEAN_STATS)
            if not line:
                dropped.append((raw_line, "title line"))
                continue
        if cap and len(kept) >= 4:
            ahead = [p for p in nltk.sent_tokenize(PREFIX.sub("", line)) if len(p.split()) >= 2]
            if len(kept) + len(ahead) > cap:
                rest = sum(1 for x in lines[i:] if x)
                dropped.append((f"[{rest} lines left out]", f"cut: document capped at {cap} sentences"))
                break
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
            pieces = nltk.sent_tokenize(line)
            if CLEAN:
                import clean_text as C
                pieces = C.rejoin([x.strip() for x in pieces], CLEAN_STATS)
            for piece in pieces:
                piece = piece.strip()
                if CLEAN:  # an enumerator glued to the sentence start: "(1) Understanding ..."
                    import clean_text as C
                    stripped = C.ENUM.sub("", piece)
                    if stripped != piece:
                        CLEAN_STATS["enumerator_removed"] += 1
                        piece = stripped[:1].upper() + stripped[1:]
                if len(piece.split()) < 2 or not re.search(r"[A-Za-z]{2}", piece):
                    dropped.append((piece, "fragment under 2 words"))
                elif CLEAN and not __import__("clean_text").keep_sentence(piece, CLEAN_STATS):
                    dropped.append((piece, "url, markup, LaTeX or unbalanced brackets"))
                else:
                    kept.append(piece)
    return kept, dropped


def main():
    entries = json.loads((OUT / "doc_ids.json").read_text())
    wanted = [d["doc_id"] for d in entries]
    caps = {d["doc_id"]: d.get("max_sentences", 0) for d in entries}
    corpus = {}
    for line in (ROOT / "dataset/corpus/raw.jsonl").open():
        row = json.loads(line)
        corpus[row["doc_id"]] = row
    sentences, pieces, per_doc = [], [], {}
    for doc_id in wanted:
        kept, dropped = split_doc(corpus[doc_id], caps.get(doc_id, 0))
        per_doc[doc_id] = len(kept)
        for n, text in enumerate(kept, 1):
            sentences.append({"uid": f"{doc_id}-s{n:03d}", "doc_id": doc_id, "text": text})
        for text, reason in dropped:
            pieces.append({"doc_id": doc_id, "text": text, "reason": reason})
    for name, rows in (("sentences", sentences), ("dropped_pieces", pieces)):
        with (OUT / f"{name}.jsonl").open("w") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    if CLEAN:
        (OUT / "cleaning.json").write_text(json.dumps(dict(CLEAN_STATS.most_common()), indent=1))
        print("cleaning:", dict(CLEAN_STATS.most_common()))
    counts = sorted(per_doc.values())
    print(len(wanted), "documents,", len(sentences), "sentences,", len(pieces), "dropped pieces")
    print("sentences per document: min", counts[0], "median", counts[len(counts) // 2], "max", counts[-1])


if __name__ == "__main__":
    main()
