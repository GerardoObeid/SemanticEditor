"""Small statistics for the perturbation study (no scipy needed)."""

import random
from collections import defaultdict

import numpy as np

from evaluation.tgf import metric as T


def _ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x, y):
    """Spearman correlation; None when one side is constant (undefined)."""
    if len(set(x)) < 2 or len(set(y)) < 2:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(num / den, 3)


def to_array(items):
    return np.array([[one[c] for c in T.CATS] for one in items], dtype=float)   # (N, 5, 4)


def by_document(items, docs):
    groups = defaultdict(list)
    for i, d in enumerate(docs):
        groups[d].append(i)
    arr = to_array(items)
    return np.stack([arr[idx].sum(axis=0) for _, idx in sorted(groups.items())])  # (D, 5, 4)


def doc_bootstrap_drop(orig_items, pert_items, docs, weights, draws, seed):
    """95% interval of TGF(original) - TGF(perturbed), resampling documents with the same draw for both."""
    a, b = by_document(orig_items, docs), by_document(pert_items, docs)
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(draws):
        idx = rng.integers(0, len(a), len(a))
        out.append(_tgf(a[idx].sum(axis=0), weights) - _tgf(b[idx].sum(axis=0), weights))
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


def _tgf(summed, weights):
    cnt = {c: [float(x) for x in summed[i]] for i, c in enumerate(T.CATS)}
    return T.tgf_only(cnt, weights)
