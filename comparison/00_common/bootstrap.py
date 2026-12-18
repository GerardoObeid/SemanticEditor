"""Paired bootstrap over DOCUMENTS (the unit of independence: sentences of one article are not
independent). A difference between two systems counts only if its interval excludes 0.

    paired_ci(per_sentence_a, per_sentence_b, doc_ids, statistic, draws, seed)

per_sentence_*: one value per sentence (any object `statistic` can sum), same order, same doc_ids.
statistic(list_of_items) -> float. Returns (mean difference a-b, low, high) of the 95% interval.
"""

import random
from collections import defaultdict


def paired_ci(a, b, doc_ids, statistic, draws=2000, seed=0):
    by_doc = defaultdict(list)
    for i, d in enumerate(doc_ids):
        by_doc[d].append(i)
    docs = sorted(by_doc)
    rng = random.Random(seed)
    diffs = []
    for _ in range(draws):
        idx = [i for d in (docs[rng.randrange(len(docs))] for _ in docs) for i in by_doc[d]]
        diffs.append(statistic([a[i] for i in idx]) - statistic([b[i] for i in idx]))
    diffs.sort()
    point = statistic(list(a)) - statistic(list(b))
    return point, diffs[int(0.025 * draws)], diffs[int(0.975 * draws) - 1]
