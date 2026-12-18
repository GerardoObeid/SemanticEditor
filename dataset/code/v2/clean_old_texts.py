"""Step 0 of v2 for the 98 old documents: give every sentence back its original spelling.

    venv/bin/python dataset/code/v2/clean_old_texts.py

In v1, 43 documents carry tokenizer spacing ("House 's", "do n't", '" gaggle "', " , ") that the
raw texts do not have. For each v1 sentence we find its span in the raw text (matching letters and
digits only, in document order) and take the raw spelling. Graphs are not touched here.

Then guideline S2 (one kind of quote mark and dash). Also: heading prefixes glued to a sentence ("Introduction : ...", "Step 1 : ...") are removed when
the graph has no node for the heading word. d0012 is dropped (the source stripped outlet names).

Writes dataset/data/v2/old98/sentences.jsonl (same fields as v1/clean_docs.jsonl, text replaced,
"text_v1" kept, a "text_changes" list) and dataset/data/v2/old98/text_report.tsv.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V1 = ROOT / "dataset/data/v1/clean_docs.jsonl"
RAW = ROOT / "dataset/corpus/raw.jsonl"
OUT = ROOT / "dataset/data/v2/old98"
DROP = {"d0012": "source stripped the outlet names; replaced by new documents"}
MD = re.compile(r"(\*\*|__|^#{1,6}\s*|^\s*[*\-\u2022]\s+)", re.M)


def split_heading(span):
    """(heading lines, sentence) of a raw span: leading lines with no sentence-final punctuation
    and at most 14 words are headings (titles, "Step 1: Draw the Circle", "Introduction:")."""
    lines = [MD.sub("", x).strip() for x in span.split("\n")]
    lines = [x for x in lines if x]
    head = []
    while len(lines) > 1 and len(lines[0].split()) <= 14 and not re.search(r"[.!?\"'\u201d)]$", lines[0]):
        head.append(lines.pop(0))
    sent = " ".join(" ".join(lines).split())
    return head, re.sub(r"^[-*\u2022]+\s*(?=\S)", "", sent)


def graph_words(graph):
    return {c.split("-")[0] for c in re.findall(r"/ ([a-z][a-z_\-]*)", graph)}


HEADING = re.compile(
    r"^(Introduction|Conclusion|Summary|Overview|Step \d+|Title|Materials?(?: Needed)?|"
    r"Tips?|Warnings?|Note|Key Tips? and Guidelines)\s*:\s*(?=[A-Z\"'])"
)


def s2(text):
    """Guideline S2: one kind of quote mark, one kind of dash, single spaces."""
    text = re.sub("[\u201c\u201d\u201e\u00ab\u00bb]", '"', text)
    text = re.sub("[\u2018\u2019\u201a`]", "'", text)
    text = re.sub("[\u2013\u2014\u2012\u2015]", "-", text)
    return " ".join(text.split())


def norm_map(text):
    """Lower-cased letters and digits of text, with the position of each in text."""
    chars, pos = [], []
    for i, ch in enumerate(text):
        if ch.isalnum():
            chars.append(ch.lower())
            pos.append(i)
    return "".join(chars), pos


def detok(t):
    """Rule-based fallback when a sentence cannot be found in the raw text."""
    t = re.sub(r" ([,.;:!?%)\]])", r"\1", t)
    t = re.sub(r"([(\[$]) ", r"\1", t)
    t = re.sub(r" (n't|'s|'re|'ve|'ll|'d|'m)\b", r"\1", t)
    t = re.sub(r'" (.*?) "', r'"\1"', t)
    return t


def raw_span(raw, nraw, pos, start, sent):
    """Raw spelling of sent, searching from normalised offset start. None if not found."""
    ns, _ = norm_map(sent)
    if not ns:
        return None, start
    k = nraw.find(ns, start)
    if k < 0:
        return None, start
    a, b = pos[k], pos[k + len(ns) - 1] + 1
    # opening punctuation the v1 sentence also has (quotes, brackets)
    lead = re.match(r"^\W*", sent).group(0).replace(" ", "")
    while lead and a > 0 and not raw[a - 1].isspace() and not raw[a - 1].isalnum():
        a -= 1
    # closing punctuation up to the next space
    while b < len(raw) and not raw[b].isspace() and not raw[b].isalnum():
        b += 1
    return raw[a:b], k + len(ns)


def uncovered(raw, cache, covered):
    """Raw sentences (4+ words) whose letters fall mostly outside every v1 sentence: the
    candidates for restoring (a real sentence) or for leaving out (title, heading, list item).
    Checked sentence by sentence, so a dropped sentence on a line that also holds kept ones is
    found. after = the v1 sentence they follow (None = before the first one)."""
    out = []
    for d, spans in covered.items():
        nraw, pos = cache[d]
        mask = bytearray(len(nraw))
        for a, b, _ in spans:
            if a >= 0:
                mask[a:b] = b"\x01" * (b - a)
        text = raw[d]
        where = {p: i for i, p in enumerate(pos)}
        for m in re.finditer(r"[^\n]+", text):
            for sm in re.finditer(r".+?(?:[.!?][\"')\]]*(?=\s+[A-Z\"'(])|$)", m.group(0)):
                piece = MD.sub("", sm.group(0)).strip()
                if len(re.findall(r"\w+", piece)) < 4:
                    continue
                lo = m.start() + sm.start()
                idx = [where[p] for p in range(lo, lo + len(sm.group(0))) if p in where]
                if not idx or sum(mask[i] for i in idx) > 0.5 * len(idx):
                    continue
                after = None
                for a, b, sid in spans:
                    if 0 <= a <= idx[0]:
                        after = sid
                out.append({"doc_id": d, "after": after, "text": piece})
    return out


def main():
    raw = {}
    for line in open(RAW):
        r = json.loads(line)
        raw[r["doc_id"]] = r["text"]
    rows = [json.loads(line) for line in open(V1)]
    OUT.mkdir(parents=True, exist_ok=True)
    cursor, cache, covered = {}, {}, {}
    kept, report = [], []
    for r in rows:
        d = r["doc_id"]
        if d in DROP:
            continue
        if d not in cache:
            cache[d] = norm_map(raw[d])
            cursor[d] = 0
        nraw, pos = cache[d]
        old = r["text"]
        start = cursor[d]
        new, cursor[d] = raw_span(raw[d], nraw, pos, cursor[d], old)
        if new is not None:
            covered.setdefault(d, []).append((nraw.find(norm_map(old)[0], start), cursor[d], r["sent_id"]))
        changes = []
        if new is not None:
            head, new = split_heading(new)
            if head:
                hw = {w.lower() for h in head for w in re.findall(r"[A-Za-z]{4,}", h)}
                hw -= {"step", "introduction", "conclusion", "title", "summary", "overview"}
                hits = hw & graph_words(r["graph"])
                changes.append("heading_removed:" + " | ".join(head))
                if len(hits) >= 2:
                    changes.append("graph_has_heading:" + ",".join(sorted(hits)))
        if new is None:
            new = detok(old)
            changes.append("not_found_in_raw:rule_detok")
        if new != old:
            changes.append("raw_spelling")
        m = HEADING.match(new)
        if m:
            word = m.group(1).split()[0].lower()
            if not re.search(rf"/ {re.escape(word)}\b", r["graph"]):
                new = new[m.end():]
                changes.append(f"heading_removed:{m.group(1)}")
            else:
                changes.append(f"heading_in_graph:{m.group(1)}")
        if s2(new) != new:
            new = s2(new)
            changes.append("s2_quotes_dashes")
        row = dict(r)
        row["text_v1"] = old
        row["text"] = new
        row["text_changes"] = changes
        kept.append(row)
        if changes:
            report.append((r["sent_id"], ";".join(changes), old, new))
    with open(OUT / "sentences.jsonl", "w") as f:
        for row in kept:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with open(OUT / "text_report.tsv", "w") as f:
        f.write("sent_id\tchanges\ttext_v1\ttext_v2\n")
        for row in report:
            f.write("\t".join(x.replace("\t", " ") for x in row) + "\n")
    pieces = uncovered(raw, cache, covered)
    with open(OUT / "missing_pieces.jsonl", "w") as f:
        for p in pieces:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    docs = {r["doc_id"] for r in kept}
    n_changed = sum(1 for r in kept if r["text"] != r["text_v1"])
    missing = sum(1 for r in kept if "not_found_in_raw:rule_detok" in r["text_changes"])
    print(f"{len(docs)} documents, {len(kept)} sentences; text changed in {n_changed}; "
          f"not found in raw (rule fallback) {missing}; dropped: {sorted(DROP)}; "
          f"raw pieces not in v1: {len(pieces)} (missing_pieces.jsonl)")


if __name__ == "__main__":
    main()
