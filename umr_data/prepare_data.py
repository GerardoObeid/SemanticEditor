#!/usr/bin/env python3
"""Prepare UMR 3.0 (English) for training.

What the raw files contain (verified in umr_data analysis):
  * one file = one document, made of blocks separated by 80 '#'.
  * block types (from the `# meta-info` line):
      - gold            : native UMR annotation (sentence graph, often a document-level annotation)
      - partial         : `type = partial_conversion`, AMR converted automatically (silver: almost
        no :aspect / modality)
      - not_in_release  : placeholder, graph is `(sNu / umr-empty)` and there is no sentence ->
        dropped
  * the sentence is on the `Words:` line (there is no `# text:` line).
  * the document-level annotation sits inside the block of the sentence it belongs to (it refers to
    earlier sentences).
  * the same sentence text appears many times across files (AMR corpora overlap).

Outputs (data/processed_splits/):
  {train,dev,test}_phase3_sentence.jsonl : one record per sentence  (text -> sentence graph), field
  `tier` = gold | partial
  {train,dev,test}_phase4_doclinks.jsonl : one record per document  (all its sentences +
  document-level annotations)
  split_manifest.json                    : counts that reconcile with umr_statistics.txt, plus file
  hashes

Split rules: by document; dev/test contain GOLD blocks of gold documents only (the partial blocks of
those documents are
excluded from every split); documents that carry a document-level annotation are guaranteed to
appear in dev and test;
no sentence text of dev/test appears in train; duplicates inside a split are removed (gold copy
kept).
"""

import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

DATA_DIR = Path("data/english")
OUT_DIR = Path("data/processed_splits")
SEED = 42
EVAL_FRACTION = 0.10  # of the gold documents, for dev and again for test
EVAL_MAX_SENTENCES = (
    100  # longer documents stay in train, so one document cannot dominate dev or test
)
BOILERPLATE_DOC = re.compile(r"^\(\w+\s*/\s*sentence\)$")


def is_separator(line: str) -> bool:
    s = line.strip()
    return len(s) >= 40 and set(s) == {"#"}


def read_blocks(path: Path) -> list:
    blocks, cur = [], []
    for line in path.read_text(encoding="utf-8").split("\n"):
        if is_separator(line):
            if cur:
                blocks.append(cur)
            cur = []
        else:
            cur.append(line.rstrip())
    if cur:
        blocks.append(cur)
    return [b for b in blocks if any(l.strip() for l in b)]


def parse_block(lines: list) -> dict:
    meta, snt_id, words = "", "", []
    sections, current = defaultdict(list), None
    for line in lines:
        if line.startswith("# meta-info"):
            meta = line
            m = re.search(r"sent_id = (\S+)", line)
            snt_id = m.group(1) if m else ""
        elif line.startswith("Words:"):
            words = line[len("Words:") :].split()
        elif line.startswith("# sentence level graph:"):
            current = "graph"
        elif line.startswith("# alignment"):
            current = "alignments"
        elif line.startswith("# document level annotation:"):
            current = "doc"
        elif line.startswith("#") or line.startswith("Index:"):
            current = None if line.startswith("#") else current
        elif current and line.strip():
            sections[current].append(line)
    if not meta:
        tier = "nometa"
    elif "partial_conversion" in meta:
        tier = "partial"
    elif "not_in_release" in meta:
        tier = "not_in_release"
    else:
        tier = "gold"
    graph = "\n".join(sections["graph"]).strip()
    doc = "\n".join(sections["doc"]).strip()
    return {
        "tier": tier,
        "snt_id": snt_id,
        "words": words,
        "text": " ".join(words),
        "sent_graph": graph,
        "alignments": "\n".join(sections["alignments"]).strip(),
        "doc_annotation": doc,
        "has_doc_annotation": bool(doc) and not BOILERPLATE_DOC.match(re.sub(r"\s+", " ", doc)),
        "doc_graph_gt2_lines": len(sections["doc"]) > 2,  # the criterion used by statistics.py
    }


def usable(b: dict) -> bool:
    return (
        b["tier"] in ("gold", "partial")
        and bool(b["text"])
        and bool(b["sent_graph"])
        and "umr-empty" not in b["sent_graph"]
    )


def norm_text(t: str) -> str:
    return re.sub(r"\s+", " ", t.lower()).strip()


def write_jsonl(rows: list, path: Path) -> str:
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(DATA_DIR.glob("*.umr"))
    docs = {}
    raw = Counter()
    for f in files:
        blocks = []
        for i, lines in enumerate(read_blocks(f)):
            b = parse_block(lines)
            b["doc_id"], b["block_idx"] = f.stem, i
            raw[b["tier"]] += 1
            raw["blocks"] += 1
            raw["doc_annotation_real"] += b["has_doc_annotation"]
            raw["doc_annotation_gt2_lines"] += b["doc_graph_gt2_lines"]
            blocks.append(b)
        docs[f.stem] = blocks
    kept_blocks = {d: [b for b in bl if usable(b)] for d, bl in docs.items()}
    dropped = raw["blocks"] - sum(len(v) for v in kept_blocks.values())
    print(
        f"{len(files)} files, {raw['blocks']} blocks: gold {raw['gold']}, partial {raw['partial']}, "
        f"not_in_release {raw['not_in_release']}, no meta {raw['nometa']} -> dropped {dropped} unusable blocks"
    )

    # ---- document-level split ----
    gold_docs = [
        d
        for d, bl in kept_blocks.items()
        if any(b["tier"] == "gold" for b in bl) and len(bl) <= EVAL_MAX_SENTENCES
    ]
    link_docs = [d for d in gold_docs if any(b["has_doc_annotation"] for b in kept_blocks[d])]
    other_gold = [d for d in gold_docs if d not in set(link_docs)]
    rng = random.Random(SEED)
    split_of = {d: "train" for d in docs}
    for group in (sorted(link_docs), sorted(other_gold)):
        rng.shuffle(group)
        n = max(1, round(len(group) * EVAL_FRACTION)) if len(group) >= 3 else 0
        for d in group[:n]:
            split_of[d] = "dev"
        for d in group[n : 2 * n]:
            split_of[d] = "test"
    docs_per_split = Counter(split_of.values())

    # ---- phase 3: sentences ----
    p3 = {"train": [], "dev": [], "test": []}
    for d, bl in kept_blocks.items():
        s = split_of[d]
        for b in bl:
            if s != "train" and b["tier"] != "gold":
                # eval splits: gold blocks only; their partial blocks are left out everywhere
                continue
            p3[s].append(
                {
                    "doc_id": d,
                    "block_idx": b["block_idx"],
                    "snt_id": b["snt_id"],
                    "tier": b["tier"],
                    "text": b["text"],
                    "sent_graph": b["sent_graph"],
                    "alignments": b["alignments"],
                }
            )
    eval_texts = {norm_text(r["text"]) for s in ("dev", "test") for r in p3[s]}
    stats3 = {}
    for s in ("test", "dev", "train"):  # test keeps priority over dev, dev over train
        seen, out, removed_leak, removed_dup = set(), [], 0, 0
        rows = sorted(
            p3[s], key=lambda r: (r["tier"] != "gold", r["doc_id"], r["block_idx"])
        )  # gold copy wins
        copies = Counter(norm_text(r["text"]) for r in rows)
        for r in rows:
            k = norm_text(r["text"])
            if s == "train" and k in eval_texts:
                removed_leak += 1
                continue
            if k in seen:
                removed_dup += 1
                continue
            seen.add(k)
            r["n_copies"] = copies[k]
            out.append(r)
        out.sort(key=lambda r: (r["doc_id"], r["block_idx"]))
        stats3[s] = {
            "before": len(p3[s]),
            "removed_text_in_eval": removed_leak,
            "removed_duplicates": removed_dup,
            "after": len(out),
        }
        p3[s] = out
    test_texts = {norm_text(r["text"]) for r in p3["test"]}
    before = len(p3["dev"])
    p3["dev"] = [r for r in p3["dev"] if norm_text(r["text"]) not in test_texts]
    stats3["dev"]["removed_text_in_test"] = before - len(p3["dev"])
    stats3["dev"]["after"] = len(p3["dev"])

    # ---- phase 4: documents with document-level annotation ----
    p4 = {"train": [], "dev": [], "test": []}
    for d, bl in kept_blocks.items():
        anns = [b for b in bl if b["has_doc_annotation"]]
        if not anns:
            continue
        s = split_of[d]
        p4[s].append(
            {
                "doc_id": d,
                "n_sentences": len(bl),
                "n_doc_annotations": len(anns),
                "sentences": [
                    {
                        "block_idx": b["block_idx"],
                        "snt_id": b["snt_id"],
                        "tier": b["tier"],
                        "text": b["text"],
                        "sent_graph": b["sent_graph"],
                    }
                    for b in bl
                ],
                "doc_annotations": [
                    {"block_idx": b["block_idx"], "annotation": b["doc_annotation"]} for b in anns
                ],
            }
        )

    hashes, files_out = {}, {}
    for s in ("train", "dev", "test"):
        for name, rows in (("phase3_sentence", p3[s]), ("phase4_doclinks", p4[s])):
            path = OUT_DIR / f"{s}_{name}.jsonl"
            hashes[path.name] = write_jsonl(rows, path)
            files_out[path.name] = len(rows)
    manifest = {
        "split_seed": SEED,
        "raw_blocks": {
            "files": len(files),
            "blocks": raw["blocks"],
            "gold": raw["gold"],
            "partial": raw["partial"],
            "not_in_release_placeholder": raw["not_in_release"],
            "no_meta": raw["nometa"],
            "dropped_unusable": dropped,
        },
        "document_level_annotation_blocks": {
            "real_annotation": raw["doc_annotation_real"],
            "more_than_2_lines_(statistics.py_criterion)": raw["doc_annotation_gt2_lines"],
            "documents_that_have_one": len(
                [d for d, bl in kept_blocks.items() if any(b["has_doc_annotation"] for b in bl)]
            ),
        },
        "documents": {
            "total": len(docs),
            "eligible_for_dev_test (gold, <= EVAL_MAX_SENTENCES)": len(gold_docs),
            "with_doc_annotation_and_gold": len(link_docs),
            "mixed_gold_and_partial": len(
                [
                    d
                    for d, bl in kept_blocks.items()
                    if {b["tier"] for b in bl} == {"gold", "partial"}
                ]
            ),
            "per_split": dict(docs_per_split),
        },
        "phase3_sentences": stats3,
        "phase3_tier_counts": {s: dict(Counter(r["tier"] for r in p3[s])) for s in p3},
        "phase4_documents": {s: len(p4[s]) for s in p4},
        "file_records": files_out,
        "file_hashes": hashes,
    }
    (OUT_DIR / "split_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                k: manifest[k]
                for k in ("documents", "phase3_sentences", "phase3_tier_counts", "phase4_documents")
            },
            indent=2,
        )
    )
    print("manifest written to", OUT_DIR / "split_manifest.json")


if __name__ == "__main__":
    main()
