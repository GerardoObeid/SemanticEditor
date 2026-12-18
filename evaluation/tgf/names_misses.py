"""Which GLiNER entities of the shared-task gold the graph names miss, by label (pilot diagnosis).

    venv/bin/python -m evaluation.tgf.names_misses
"""

import collections
from pathlib import Path

from gliner import GLiNER

from evaluation.tgf import names as N

ROOT = Path(__file__).resolve().parents[2]


def main():
    model = GLiNER.from_pretrained("urchade/gliner_medium-v2.1")
    base = N.read(ROOT / "evaluation/shared_task/ref/en_gold.umr")
    miss = collections.Counter()
    hit = collections.Counter()
    examples = collections.defaultdict(list)
    for text, graph in base:
        graph_names = [N.norm(x) for x in (N.names(graph) or [])]
        for e in model.predict_entities(text, N.LABELS, threshold=N.THRESH):
            ok = N.matches(N.norm(e["text"]), graph_names)
            (hit if ok else miss)[e["label"]] += 1
            if not ok and len(examples[e["label"]]) < 6:
                examples[e["label"]].append(
                    (e["text"], round(e["score"], 2), [" ".join(n) for n in graph_names][:4])
                )
    print("hit", dict(hit))
    print("miss", dict(miss))
    for label, rows in examples.items():
        print(label)
        for row in rows:
            print("  ", row)


if __name__ == "__main__":
    main()
