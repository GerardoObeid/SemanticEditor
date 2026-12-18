"""Make the classifier's probability mean what it says, and write data/calibration.json.

    venv/bin/python -m graph_editing.cli.calibrate

The router reports the probability that its chosen tool is right. The raw probabilities of the
logistic regression are flat (a correct tool often gets 0.2 to 0.4), so they are rescaled with ONE
temperature T (p_i ** (1/T), renormalised) fitted on prompts the classifier did not train on: the generated
held-out phrasings and the 40 held-out prompts of eval_prompts.jsonl. "Right" means any tool the prompt's label
accepts. The table shows how often the top tool was right in each confidence band, before and after; the
"cross-validated" line fits T on 4/5 of the prompts and scores the other 1/5, so it is not scored on the
data it was fitted on.
"""

import json
import os
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HUB_OFFLINE", "1")
from graph_editing.graph import dataset
from graph_editing.routing.index import GraphIndex
from graph_editing.routing.tool_select import CALIBRATION, ToolSelector, calibrate

DATA = Path(__file__).resolve().parents[1] / "data"
BANDS = [0, 0.2, 0.35, 0.5, 0.7, 0.85, 1.01]


def collect(selector):
    rows = [json.loads(l) for l in open(DATA / "generated_heldout.jsonl")]
    items = [(r["text"], {r["tool"]}) for r in rows]
    items += [
        (r["prompt"], set(r["tools"]))
        for r in (json.loads(l) for l in open(DATA / "eval_prompts.jsonl"))
    ]
    out = []
    for text, good in items:
        ranked = selector.rank(text, temperature=1.0)
        out.append((np.array([p for _, p in ranked]), [t for t, _ in ranked], good))
    return out


def nll(data, temperature):
    total = 0.0
    for probs, tools, good in data:
        q = calibrate(probs, temperature)
        total -= np.log(max(sum(p for p, t in zip(q, tools) if t in good), 1e-9))
    return total / len(data)


def fit(data):
    grid = np.linspace(0.3, 4.0, 75)
    return float(min(grid, key=lambda t: nll(data, t)))


def table(data, temperature, title):
    conf = np.array([calibrate(p, temperature).max() for p, _, _ in data])
    right = np.array([t[int(np.argmax(p))] in g for p, t, g in data])
    ece = 0.0
    print(f"\n{title}")
    print(f"{'confidence':>12} {'n':>4} {'mean conf':>10} {'right':>7}")
    for lo, hi in zip(BANDS, BANDS[1:]):
        m = (conf >= lo) & (conf < hi)
        if m.any():
            print(
                f"{lo:>5.2f}-{min(hi,1):<5.2f} {m.sum():>4} {conf[m].mean():>10.2f} {right[m].mean():>7.2f}"
            )
            ece += m.mean() * abs(conf[m].mean() - right[m].mean())
    print(f"expected calibration error {ece:.3f}  (accuracy {right.mean():.2f})")
    return ece


def main():
    index = GraphIndex([dataset.load_document(dataset.document_ids()[0])])
    data = collect(ToolSelector(index))
    temperature = fit(data)
    table(data, 1.0, "raw probabilities")
    table(data, temperature, f"calibrated, T = {temperature:.2f}")
    rng = np.random.RandomState(0)
    order = rng.permutation(len(data))
    folds = np.array_split(order, 5)
    held = []
    for k in range(5):
        train = [data[i] for j, f in enumerate(folds) if j != k for i in f]
        t = fit(train)
        held += [(data[i][0], data[i][1], data[i][2], t) for i in folds[k]]
    cv = [(p, tl, g) for p, tl, g, _ in held]
    conf = np.array([calibrate(p, t).max() for p, _, _, t in held])
    right = np.array([tl[int(np.argmax(p))] in g for p, tl, g, _ in held])
    ece = sum(
        ((conf >= lo) & (conf < hi)).mean()
        * abs(conf[(conf >= lo) & (conf < hi)].mean() - right[(conf >= lo) & (conf < hi)].mean())
        for lo, hi in zip(BANDS, BANDS[1:])
        if ((conf >= lo) & (conf < hi)).any()
    )
    print(f"\ncross-validated (T fitted on other folds): expected calibration error {ece:.3f}")
    CALIBRATION.write_text(
        json.dumps({"temperature": round(temperature, 3), "fitted_on": len(data)}, indent=1) + "\n"
    )
    print(f"wrote {CALIBRATION} (T = {temperature:.3f}, {len(data)} prompts)")


if __name__ == "__main__":
    main()
