"""Experiment 01af: TGF-C (rules 4.1) and TGF-R (link F1, role plausibility, cue recall) on the LATEST data of 2026-12-17, v3 reviewed (200 docs) and the
expansion (719 docs) separately, overall and by source type, next to the same figures of the snapshot taken BEFORE today's corrections
(archive 2026-12-17_review_lite/before_pilot, same code). Read only, no LLM calls. Document bootstrap (config.BOOTSTRAP_DRAWS, seed 0).

    COMPARISON_DATE=2026-12-17 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/latest_by_source.py
Output: results/2026-12-17/02_tgf_on_data/latest_by_source.json, latest_by_source_counts.npz
"""
import json, os, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402  (faiss/torch order: metric first as in the other scripts)
import spacy  # noqa: E402
from evaluation.tgf import relations as RL, relmarkers as RM  # noqa: E402
from evaluation.tgf.formats import PROFILES  # noqa: E402

ARCH = Path(os.environ.get("SEMPROJ_ARCHIVE", Path.home() / "Desktop/SEMPROJ_archive")) / "2026-12-17_review_lite/before_pilot"
OUT = config.results_dir("02_tgf_on_data")
T.set_rules("4.1")
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
CATS = list(T.CATS)


def group_of(a):
    s, c = a["source"], a.get("config")
    if "wikinews" in s.lower() or c == "ccby_wikinews":
        return "news"
    if s == "wikimedia/wikipedia":
        return "Wikipedia"
    if s == "HuggingFaceTB/cosmopedia":
        return "Cosmopedia stories" if c == "stories" else "Cosmopedia how-to"
    if "TinyStories" in s:
        return "TinyStories"
    if "arxiv" in s:
        return "arXiv"
    return s


GROUP = {a["doc_id"]: group_of(a) for a in map(json.loads, open(ROOT / "dataset/data/ATTRIBUTION.jsonl"))}


def load(path):
    rows = []
    for r in map(json.loads, open(path)):
        if r.get("excluded") or not r.get("text") or not r.get("graph"):
            continue
        w = r.get("words") or r.get("tokens")
        r["_words"] = w if isinstance(w, list) else r["text"].split()
        r["_uid"] = r.get("uid") or r.get("sent_id")
        rows.append(r)
    return rows


nlp = spacy.load("en_core_web_sm")
side = RL.RelationSide(nlp, aligner=lambda g, t: {})
prof = PROFILES["umr-release"]
ts = T.TextSide()
cache = {}


def counts(rows):
    per = []
    T.collect([(r["text"], r["graph"]) for r in rows], ts, cache, per)
    tgf = np.array([[one[c] for c in CATS] for one in per], dtype=np.int64)
    rel = []
    for r in rows:
        text = " ".join(r["_words"])
        al = {k: tuple(v) for k, v in (r.get("alignment") or {}).items()}
        side.align = lambda g, t, al=al: al
        c = side.counts(text, r["graph"])
        ct = RM.cues_in(text, nlp)
        gr = RM.graph_relations(r["graph"], prof)
        rel.append(c["LINK"] + c["ROLE"] + [sum(ct.values()), sum(min(ct[f], gr[f]) for f in RM.CUES)])
        if len(rel) % 3000 == 0:
            print(len(rel), flush=True)
    return tgf, np.array(rel, dtype=np.int64)


def measures(tg, rel):
    d = {c: [int(x) for x in tg.sum(0)[i]] for i, c in enumerate(CATS)}
    r = T.scores(d, [0] * 7, CORE)
    s = rel.sum(0)
    lr = s[1] / max(s[0], 1); ls = s[3] / max(s[2], 1)
    return {"TGF_C": r["TGF"], **{c: r[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")},
            "LINK_F": 2 * lr * ls / (lr + ls + 1e-9), "ROLE": s[5] / max(s[4], 1), "CUE": s[7] / max(s[6], 1)}


def block(tg, rel, docs):
    ud = sorted(set(docs)); ix = {d: i for i, d in enumerate(ud)}
    DT = np.zeros((len(ud),) + tg.shape[1:], dtype=np.int64); DR = np.zeros((len(ud), rel.shape[1]), dtype=np.int64)
    for k, d in enumerate(docs):
        DT[ix[d]] += tg[k]; DR[ix[d]] += rel[k]
    pt = measures(DT, DR)
    rng = np.random.default_rng(config.SEED)
    bs = []
    for _ in range(config.BOOTSTRAP_DRAWS):
        k = rng.integers(0, len(ud), len(ud))
        bs.append(measures(DT[k], DR[k]))
    res = {"sentences": len(docs), "documents": len(ud)}
    for key in pt:
        v = [b[key] for b in bs]
        res[key] = [round(float(pt[key]), 3), round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    return res, (DT, DR, ud)


out, store = {}, {}
for setname, now, then in (("v3 reviewed", ROOT / "dataset/data/v3/reviewed/sentences.jsonl", ARCH / "v3_sentences.jsonl"),
                           ("expansion", ROOT / "dataset/data/v3/expansion/model_output/sentences.jsonl", ARCH / "expansion_sentences.jsonl")):
    out[setname] = {}
    for when, path in (("now", now), ("before", then)):
        rows = load(path)
        tg, rel = counts(rows)
        docs = np.array([r["doc_id"] for r in rows]); grp = np.array([GROUP[d] for d in docs])
        store[f"{setname}|{when}|tg"], store[f"{setname}|{when}|rel"] = tg, rel
        store[f"{setname}|{when}|uid"], store[f"{setname}|{when}|grp"] = np.array([r["_uid"] for r in rows]), grp
        out[setname][when] = {}
        for g in ["ALL"] + sorted(set(grp)):
            m = np.ones(len(rows), bool) if g == "ALL" else (grp == g)
            out[setname][when][g], _ = block(tg[m], rel[m], docs[m])
            print(setname, when, g, json.dumps(out[setname][when][g]), flush=True)
(OUT / "latest_by_source.json").write_text(json.dumps(out, indent=1))
np.savez(OUT / "latest_by_source_counts.npz", **store)
