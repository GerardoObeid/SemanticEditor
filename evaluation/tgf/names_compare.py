"""GLiNER name coverage on 5 release documents and 5 of ours (their v1 and v2 graphs), with the settings of
evaluation/tgf/names.py (labels, threshold 0.7, proper-name filter).
Writes evaluation/tgf/results/names_compare.json.

    venv/bin/python -m evaluation.tgf.names_compare
"""

import json
from pathlib import Path

from gliner import GLiNER

from evaluation.tgf import names as N

ROOT = Path(__file__).resolve().parents[2]
RELEASE_FILES = ["english_umr-0001.umr", "english_umr-0003.umr", "english_umr-0005.umr",
                 "english_umr-0010.umr", "english_umr-0014.umr"]
OUR_DOCS = ["d0036", "d0045", "d0053", "d0180", "d0276"]


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f]


def main():
    model = GLiNER.from_pretrained("urchade/gliner_medium-v2.1")

    def entities(texts):
        return [[e["text"] for e in model.predict_entities(t, N.LABELS, threshold=N.THRESH)
                 if N.proper(e["text"])] for t in texts]

    def run(pairs):
        texts = [t for t, _ in pairs]
        result = N.score(texts, [g for _, g in pairs], entities(texts))
        result["sentences"] = len(pairs)
        return result

    out = {}
    release = []
    for name in RELEASE_FILES:
        rows = N.read(ROOT / "umr_data/data/english" / name)
        release += rows
        out["release " + name] = run(rows)
    out["RELEASE (5 docs)"] = run(release)

    v1 = read_jsonl(ROOT / "dataset/data/v1/clean_docs.jsonl")
    v2 = read_jsonl(ROOT / "dataset/data/v2/sentences.jsonl")
    all1, all2 = [], []
    for doc in OUR_DOCS:
        p1 = [(r["text"], r["graph"]) for r in v1 if r["doc_id"] == doc]
        p2 = [(r["text"], r["graph"]) for r in v2 if r["doc_id"] == doc]
        all1 += p1
        all2 += p2
        out[f"v1 {doc}"] = run(p1)
        out[f"v2 {doc}"] = run(p2)
    out["OURS v1 (5 docs)"] = run(all1)
    out["OURS v2 (5 docs)"] = run(all2)

    (ROOT / "evaluation/tgf/results/names_compare.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(f"{k:28} sents {v['sentences']:3}  entities {v['entities']:3}  recall {v['recall']:.3f}  "
              f"graph names {v['graph_names']:3}  support {v['support']:.3f}  unparsed {v['unparsed_graphs']}")


if __name__ == "__main__":
    main()
