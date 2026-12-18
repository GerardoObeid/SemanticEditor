"""Experiment 01m: TGF-R preview (LINK, ARG, ROLE) on v3 and on the UMR release gold with their own alignments. Exploratory.

    venv/bin/python comparison/01_perturbation/tgf_r_preview.py
"""
import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import spacy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from evaluation.tgf import relations as RL  # noqa: E402

spec = importlib.util.spec_from_file_location("prep", ROOT / "umr_data/prepare_data.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
ARG_KINDS = ("subj", "subjpass", "obj", "clause")


def release_rows():
    rows, seen = [], set()
    for f in sorted((ROOT / "umr_data/data/english").glob("*.umr")):
        for lines in P.read_blocks(f):
            b = P.parse_block(lines)
            if b["tier"] != "gold" or not b["text"] or not b["sent_graph"] or "umr-empty" in b["sent_graph"]:
                continue
            key = re.sub(r"\W", "", b["text"].lower())
            if key in seen:
                continue
            seen.add(key)
            al = {}
            for ln in b["alignments"].splitlines():
                m = re.match(r"\s*(\S+):\s*(\d+)-(\d+)", ln)
                if m:
                    al[m.group(1)] = (int(m.group(2)), int(m.group(3)))
            rows.append({"doc_id": f.stem, "words": b["words"], "graph": b["sent_graph"], "alignment": al})
    return rows


def v3_rows():
    out = []
    for l in open(ROOT / "dataset/data/v3/sentences.jsonl"):
        r = json.loads(l)
        out.append({"doc_id": r["doc_id"], "words": r["tokens"], "graph": r["graph"], "alignment": {k: tuple(v) for k, v in r["alignment"].items()}})
    return out


def one(side, nlp, row):
    """per-sentence vector: LINK [pairs, recalled, edges, supported], ARG [pairs, recalled, argedges, supported], ROLE [checked, agree]"""
    text = " ".join(row["words"])
    al = row["alignment"]
    side.align = lambda graph, t: al
    c = side.counts(text, row["graph"])
    doc, pairs = side.parse(text)
    arg_pairs = sum(c["KIND"].get(k, [0, 0])[0] for k in ARG_KINDS)
    arg_rec = sum(c["KIND"].get(k, [0, 0])[1] for k in ARG_KINDS)
    ae = asup = 0
    aligned_pairs = arg_aligned = 0
    try:
        inst, edges = RL.graph_parts(row["graph"])
        have = {w for v, (a, b) in al.items() if v in inst and a > 0 for w in range(a - 1, b)}
        aligned_pairs = sum(1 for h, d, k in pairs if h in have and d in have)
        arg_aligned = sum(1 for h, d, k in pairs if k in ARG_KINDS and h in have and d in have)
        words_of = {v: list(range(s - 1, e)) for v, (s, e) in al.items() if v in inst and s > 0}
        for a, r, b in edges:
            if RL.ARG.match(r) and a in words_of and b in words_of:
                ae += 1
                asup += any(RL.tree_distance(doc, i, j) <= 2 for i in words_of[a] for j in words_of[b])
    except Exception:
        pass
    return [c["LINK"][0], c["LINK"][1], c["LINK"][2], c["LINK"][3], arg_pairs, arg_rec, ae, asup, c["ROLE"][0], c["ROLE"][1], aligned_pairs, arg_aligned]


def f1(r, s):
    return round(2 * r * s / (r + s + 1e-9), 3)


def summarize(M, docs, draws=config.BOOTSTRAP_DRAWS):
    def stat(S):
        link_r, link_s = S[1] / max(S[0], 1), S[3] / max(S[2], 1)
        arg_r, arg_s = S[5] / max(S[4], 1), S[7] / max(S[6], 1)
        return {"LINK_R": link_r, "LINK_S": link_s, "LINK_F": f1(link_r, link_s), "ARG_R": arg_r, "ARG_S": arg_s, "ARG_F": f1(arg_r, arg_s), "ROLE": S[9] / max(S[8], 1),
                "LINK_R_aligned": S[1] / max(S[10], 1), "ARG_R_aligned": S[5] / max(S[11], 1), "coverage_pairs_aligned": S[10] / max(S[0], 1)}
    ud = sorted(set(docs))
    idx = {d: i for i, d in enumerate(ud)}
    D = np.zeros((len(ud), M.shape[1]))
    for d, row in zip(docs, M):
        D[idx[d]] += row
    point = stat(M.sum(axis=0))
    rng = np.random.default_rng(config.SEED)
    boots = [stat(D[rng.integers(0, len(D), len(D))].sum(axis=0)) for _ in range(draws)]
    out = {}
    for k in point:
        v = [b[k] for b in boots]
        out[k] = [round(point[k], 3), round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    out["counts"] = {"link_pairs": int(M[:, 0].sum()), "graph_edges_judged": int(M[:, 2].sum()), "arg_pairs": int(M[:, 4].sum()), "arg_edges_judged": int(M[:, 6].sum()), "role_checked": int(M[:, 8].sum())}
    return out


def main():
    nlp = spacy.load("en_core_web_sm")
    side = RL.RelationSide(nlp, aligner=lambda g, t: {})
    out = {}
    for name, rows in (("v3", v3_rows()), ("release gold", release_rows())):
        M = np.array([one(side, nlp, r) for r in rows], dtype=float)
        out[name] = {"sentences": len(rows), **summarize(M, [r["doc_id"] for r in rows])}
        print(name, json.dumps(out[name]), flush=True)
    (config.results_dir("01_perturbation") / "tgf_r_preview.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
