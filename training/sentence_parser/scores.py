"""Scores of one evaluated split: the library's metrics on the raw and the constrained graphs, plus
the extra rows the run reports (sentences with a rare role, the score without :modal-strength, and
the modal values apart)."""

import collections
import re

import penman

from umr_training import metrics

MODAL_RE = re.compile(r" :modal-strength [\w-]+")
RARE_RE = re.compile(
    r":(material|age|path|group|other-role|companion|extent|affectee|instrument|part|time)[ )]"
)


def strip_modal(graph):
    return MODAL_RE.sub("", graph) if graph else graph


def modal_pairs(graph):
    """Counter of (concept, modal value) over the nodes of a graph string (None or a graph that
    does not parse -> empty)."""
    try:
        triples = penman.decode(graph).triples
    except Exception:
        return collections.Counter()
    concept = {s: c for s, r, c in triples if r == ":instance"}
    return collections.Counter(
        (concept[s], str(v)) for s, r, v in triples if r == ":modal-strength" and s in concept
    )


def prf(match, predicted, gold):
    p = match / max(predicted, 1)
    r = match / max(gold, 1)
    f = 2 * p * r / max(p + r, 1e-9)
    return {"p": round(p, 4), "r": round(r, 4), "f1": round(f, 4)}


def modal_f1(preds, golds):
    """P/R/F1 of the (concept, modal value) pairs."""
    match = predicted = total = 0
    for pred, gold in zip(preds, golds):
        g, p = modal_pairs(gold), modal_pairs(pred)
        match += sum((g & p).values())
        predicted += sum(p.values())
        total += sum(g.values())
    return prf(match, predicted, total)


def all_full_modal(graph):
    """The graph without its modal values, with EVERY event (node with :aspect) given
    :modal-strength full-affirmative: the trivial baseline the modal F1 has to beat. None when
    there is no graph or it cannot be written back."""
    if not graph:
        return None
    try:
        parsed = penman.decode(strip_modal(graph))
        triples = []
        for triple in parsed.triples:
            triples.append(triple)
            if triple[1] == ":aspect":
                triples.append((triple[0], ":modal-strength", "full-affirmative"))
        return penman.encode(penman.Graph(triples, top=parsed.top), indent=None)
    except Exception:  # a graph that decodes but is disconnected (seen in early epochs)
        return None


def rare_role_scores(constrained, golds, inv):
    """Score of the sentences whose gold graph uses a rare adjunct role (without :modal-strength)."""
    keep = [i for i, g in enumerate(golds) if RARE_RE.search(g)]
    if not keep:
        return None
    res = metrics.evaluate(
        [strip_modal(constrained[i]) for i in keep], [strip_modal(golds[i]) for i in keep], inv
    )
    res["n_sentences"] = len(keep)
    return res


def score_split(raw, constrained, golds, inv):
    """All scores of one split. Keys: raw, constrained, rare, no_modal, modal, modal_baseline (the
    last three only when the gold graphs have :modal-strength)."""
    res = {
        "raw": metrics.evaluate(raw, golds, inv),
        "constrained": metrics.evaluate(constrained, golds, inv),
    }
    rare = rare_role_scores(constrained, golds, inv)
    if rare:
        res["rare"] = rare
    if any(":modal-strength" in g for g in golds):
        no_modal = [strip_modal(c) for c in constrained]
        res["no_modal"] = metrics.evaluate(no_modal, [strip_modal(g) for g in golds], inv)
        res["modal"] = modal_f1(constrained, golds)
        baseline = [all_full_modal(c) for c in constrained]
        res["modal_baseline"] = modal_f1(baseline, golds)
    return res


def report(label, res, minutes):
    """Print the scores of one split (lines end with a newline)."""
    print(f"[{label}] scores ({minutes:.1f} min)", flush=True)
    print("  raw         " + metrics.headline(res["raw"]), flush=True)
    print("  constrained " + metrics.headline(res["constrained"]), flush=True)
    unscored = res["constrained"]["smatch"].get("unscored")
    if unscored:
        print(f"  !! Smatch could not score {unscored} sentences", flush=True)
    if "rare" in res:
        n = res["rare"]["n_sentences"]
        print(f"  rare-roles  ({n} sentences) " + metrics.headline(res["rare"]), flush=True)
    if "no_modal" in res:
        modal = res["modal"]
        print(
            "  no-modal    "
            + metrics.headline(res["no_modal"])
            + f" | modal (concept,value) F1 {modal['f1']:.3f} (P {modal['p']:.3f} R {modal['r']:.3f})"
            + f" | baseline 'every event full-affirmative' {res['modal_baseline']['f1']:.3f}",
            flush=True,
        )
