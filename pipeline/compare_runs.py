"""Compare two runs of the pipeline over the same sentences (e.g. batch_run = HF decoders against
vllm_run = vLLM), both in the output format of batch_run.

    python -m pipeline.compare_runs --a OUT_HF --b OUT_VLLM [--names hf vllm] [--out report.json]

Prints: documents/sentences found in both, invalid rate of each, graphs identical as text, Smatch of
B against A (micro P/R/F1 over the sentence graphs; A is the reference, so this is AGREEMENT, not
accuracy), alignment spans identical, document-level links (agreement F1 per type), flags, time per
stage if the runs wrote it. Smatch on the graphs written by each run (document-unique variables)."""

import argparse
import json
from pathlib import Path

from .batch_run import read_jsonl


def links(ann):
    """{type: set of hashable links} of a document annotation (chains by their neighbours)."""
    out = {}
    for kind, items in ann.items():
        s = set()
        for it in items:
            if isinstance(it, dict):
                s.add(tuple(sorted((k, json.dumps(v, sort_keys=True)) for k, v in it.items() if k != "cue")))
            else:
                chain = list(it)
                s.update(zip(chain, chain[1:]))
        out[kind] = s
    return out


def f1(a, b):
    tp = len(a & b)
    if not a and not b:
        return None
    p, r = tp / max(len(b), 1), tp / max(len(a), 1)
    return round(2 * p * r / (p + r), 4) if p + r else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--a", required=True, help="reference run (output folder)")
    ap.add_argument("--b", required=True)
    ap.add_argument("--names", nargs=2, default=("A", "B"))
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    from umr_training.metrics import smatch_corpus

    A, B = Path(args.a), Path(args.b)
    na, nb = args.names
    sa = {r["uid"]: r for r in read_jsonl(A / "sentences.jsonl")}
    sb = {r["uid"]: r for r in read_jsonl(B / "sentences.jsonl")}
    both = sorted(set(sa) & set(sb))
    rep = {"sentences_in_both": len(both), f"only_{na}": len(set(sa) - set(sb)), f"only_{nb}": len(set(sb) - set(sa))}
    for name, s in ((na, sa), (nb, sb)):
        rep[f"invalid_rate_{name}"] = round(sum(not s[u]["valid"] for u in both) / max(len(both), 1), 4)
        rep[f"beam_retry_{name}"] = sum(s[u]["beam_retry"] for u in both)
    rep["graphs_identical"] = round(sum(sa[u]["graph"] == sb[u]["graph"] for u in both) / max(len(both), 1), 4)
    rep["alignment_identical"] = round(
        sum(sa[u]["alignment"] == sb[u]["alignment"] for u in both) / max(len(both), 1), 4
    )
    ok = [u for u in both if sa[u]["valid"]]  # A is the reference: B invalid counts as a miss
    rep["smatch_B_vs_A"] = smatch_corpus([sb[u]["graph"] if sb[u]["valid"] else None for u in ok],
                                         [sa[u]["graph"] for u in ok])
    # the graphs written by the runs carry document-unique variables; smatch does not care
    da = {r["doc_id"]: r for r in read_jsonl(A / "documents.jsonl")}
    db = {r["doc_id"]: r for r in read_jsonl(B / "documents.jsonl")}
    docs = sorted(set(da) & set(db))
    agree = {}
    for kind in ("temporal", "modal", "coref", "same_event", "relations"):
        ta, tb = set(), set()
        for d in docs:
            ta |= {(d, x) for x in links(da[d]["annotation"]).get(kind, set())}
            tb |= {(d, x) for x in links(db[d]["annotation"]).get(kind, set())}
        agree[kind] = {"links_A": len(ta), "links_B": len(tb), "agreement_f1": f1(ta, tb)}
    rep["documents_in_both"] = len(docs)
    rep["doc_links"] = agree
    rep["documents_with_validator_problems"] = {
        na: sum(da[d]["n_problems"] > 0 for d in docs), nb: sum(db[d]["n_problems"] > 0 for d in docs)}
    rep["umr_txt_identical"] = round(sum(da[d]["umr_txt"] == db[d]["umr_txt"] for d in docs) / max(len(docs), 1), 4)
    rep["decoders_B"] = {k: sum(sb[u].get("decoder") == k for u in both) for k in ("vllm", "hf_fallback", "hf")}
    for name, folder in ((na, A), (nb, B)):
        t = folder / "timing.json"
        if t.exists():
            rep[f"stage_seconds_{name}"] = json.loads(t.read_text())
    text = json.dumps(rep, indent=1, ensure_ascii=False)
    print(text)
    if args.out:
        Path(args.out).write_text(text)


if __name__ == "__main__":
    main()
