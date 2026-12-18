"""Experiment 01ag: three ways to filter false positives of the TEXT side of TGF-C (NAME and NEG), compared on data used to write the rules and on data not used.
  O1 finite-state token patterns (spaCy Matcher); O2 rules on the dependency parse / POS; O3 tighter GLiNER filter (threshold, labels).
The graphs are not touched. Every variant only removes or trims text anchors after the base extraction (rules 4.1 stay next to every number).
Yardstick for a removed anchor: was it covered by the graph (a lost true anchor, in a graph written by people or reviewed) or not (a miss removed).
Sets: ours = expansion arXiv (where the rules were read), expansion other sources (sample, seed 0), v3 reviewed; not used = release gold (414), AMR-converted release (partial tier).

    COMPARISON_DATE=2026-12-18 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE HF_HUB_OFFLINE=1 venv/bin/python comparison/02_tgf_on_data/filters_compare.py
Output: results/2026-12-18/02_tgf_on_data/filters_compare.json, filters_removed.jsonl
"""
import json, os, re, sys, time, random
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/02_tgf_on_data", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config  # noqa: E402
from evaluation.tgf import metric as T, names as NE  # noqa: E402
from spacy.matcher import Matcher  # noqa: E402

T.set_rules("4.1")
CATS = list(T.CATS)
CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
OUT = config.results_dir("02_tgf_on_data")
ts = T.TextSide()
nlp = ts.nlp


def group_of(a):
    s, c = a["source"], a.get("config")
    return "arXiv" if "arxiv" in s else "other"


GROUP = {a["doc_id"]: group_of(a) for a in map(json.loads, open(ROOT / "dataset/data/ATTRIBUTION.jsonl"))}


def jl(p, drop=True):
    return [r for r in map(json.loads, open(ROOT / p)) if r.get("text") and r.get("graph") and not (drop and r.get("excluded"))]


v3 = jl("dataset/data/v3/reviewed/sentences.jsonl")
ex = jl("dataset/data/v3/expansion/model_output/sentences.jsonl")
ex_arxiv = [r for r in ex if GROUP.get(r["doc_id"]) == "arXiv"]
rest = [r for r in ex if GROUP.get(r["doc_id"]) != "arXiv"]
random.Random(0).shuffle(rest)
import sets  # noqa: E402
import evolution as E  # noqa: E402
rel = [{"text": r["text"], "graph": r["graph"], "doc_id": r["file"]} for r in sets.release_gold_all()]
amr = E.amr_converted()
SETS = [("expansion arXiv (rules read here)", ex_arxiv, "own"), ("expansion other sources (2,000 sample)", rest[:2000], "own"), ("v3 reviewed", v3, "own"),
        ("release gold (not used)", rel, "free"), ("AMR-converted release (not used)", amr, "free")]

# ---- matchers
M1 = Matcher(nlp.vocab)
M1.add("not_only", [[{"LOWER": "not"}, {"LOWER": "only"}], [{"LOWER": "not"}, {"LOWER": "just"}], [{"LOWER": "not"}, {"LOWER": "to"}, {"LOWER": "mention"}]])
M1.add("no_matter", [[{"LOWER": "no"}, {"LOWER": "matter"}]])
M1.add("no_hyphen", [[{"LOWER": "no"}, {"ORTH": "-"}, {"IS_ALPHA": True}]])
ETAL = Matcher(nlp.vocab)
ETAL.add("etal", [[{"LOWER": "et"}, {"LOWER": "al"}, {"ORTH": ".", "OP": "?"}]])
GEN = Matcher(nlp.vocab)
GEN.add("det_common", [[{"LOWER": {"IN": ["the", "a", "an", "this", "these", "those", "such"]}}, {"IS_LOWER": True, "IS_ALPHA": True, "OP": "+"}]])
GEN.add("plural_acronym", [[{"TEXT": {"REGEX": r"^[A-Z]{2,}s$"}}]])


def neg_cues(doc):
    out = []
    for t in doc:
        low = t.lower_
        nxt = doc[t.i + 1] if t.i + 1 < len(doc) else None
        abbrev_no = low == "no" and nxt is not None and (nxt.text == "." or nxt.like_num)
        in_title = t.ent_type_ != "" or (t.text[:1].isupper() and t.i > 0)
        if (t.dep_ == "neg" or low in T.NEG_WORDS) and not abbrev_no and not in_title:
            out.append(t.i)
    return out


def prep(row):
    text = row["text"]
    doc = nlp(text)
    ents = [e for e in ts.gl.predict_entities(text, NE.LABELS, threshold=NE.THRESH) if NE.proper(e["text"])]
    spans = [doc.char_span(e["start"], e["end"], alignment_mode="expand") for e in ents]
    return doc, ents, spans, neg_cues(doc)


# ---- NAME variants: (doc, ents, spans) -> list of (anchor text, original index) kept
def name_base(doc, ents, spans):
    return [e["text"] for e in ents]


def trim_etal(doc, e, sp, etal):
    t = e["text"]
    if etal & set(range(sp.start, sp.end)):
        t = re.sub(r"\s*\bet\s+al\.?\s*$", "", t, flags=re.I)
    return t


def n_o1_etal(doc, ents, spans):
    etal = {i for _, s, en in ETAL(doc) for i in range(s, en)}
    return [trim_etal(doc, e, sp, etal) for e, sp in zip(ents, spans)]


def n_o1_generic(doc, ents, spans):
    hit = {(s, en) for _, s, en in GEN(doc)}
    out = []
    for e, sp in zip(ents, spans):
        if any(s <= sp.start and sp.end <= en or (sp.start <= s and en <= sp.end and sp[0].i == s) for s, en in hit) and not any(t.pos_ == "PROPN" and t.text[0].isupper() and t.i > 0 for t in sp):
            continue
        out.append(e["text"])
    return out


def n_o1(doc, ents, spans):
    etal = {i for _, s, en in ETAL(doc) for i in range(s, en)}
    hit = {(s, en) for _, s, en in GEN(doc)}
    out = []
    for e, sp in zip(ents, spans):
        if any(sp.start <= s and en <= sp.end for s, en in hit) and not any(t.pos_ == "PROPN" and t.i > sp.start for t in sp) and sp[0].lower_ in ("the", "a", "an", "this", "these", "those", "such") or re.fullmatch(r"[A-Z]{2,}s", e["text"]):
            continue
        out.append(trim_etal(doc, e, sp, etal))
    return out


def n_o2_root_noun(doc, ents, spans):
    return [e["text"] for e, sp in zip(ents, spans) if sp.root.pos_ != "NOUN"]


def n_o2_root_propn(doc, ents, spans):
    return [e["text"] for e, sp in zip(ents, spans) if sp.root.pos_ == "PROPN"]


def n_o2_noun_noprop(doc, ents, spans):
    """drop when the root is a common noun AND no token of the span is PROPN"""
    return [e["text"] for e, sp in zip(ents, spans) if not (sp.root.pos_ == "NOUN" and not any(t.pos_ == "PROPN" for t in sp))]


def mk_thresh(th, labels=None):
    def f(doc, ents, spans):
        return [e["text"] for e in ents if e["score"] >= th and (labels is None or e["label"] in labels)]
    return f


NAME_VARIANTS = {"4.1 base": name_base,
                 "O1a et al. trimmed": n_o1_etal, "O1b generic det+common / plural acronym": n_o1_generic, "O1 = a + b": n_o1,
                 "O2a drop if root is a common noun": n_o2_root_noun, "O2b drop if root is a common noun and no PROPN": n_o2_noun_noprop, "O2c keep only PROPN roots": n_o2_root_propn,
                 "O3a threshold 0.80": mk_thresh(0.80), "O3b threshold 0.90": mk_thresh(0.90),
                 "O3c labels person/location/country/city (no organization)": mk_thresh(0.0, {"person", "location", "country", "city"}),
                 "O3d threshold 0.85 + no organization": mk_thresh(0.85, {"person", "location", "country", "city"})}


# ---- NEG variants: (doc, cue token indices) -> kept cue count
def neg_base(doc, cues):
    return len(cues)


def neg_o1(doc, cues):
    drop = {s for _, s, en in M1(doc)}
    return sum(1 for i in cues if i not in drop)


def neg_o2_adv(doc, cues):
    """a dependency cue (neg) counts only if the head it scopes over is not an adverb or a conjunction (not only / not just)"""
    return sum(1 for i in cues if not (doc[i].dep_ == "neg" and doc[i].head.pos_ in ("ADV", "CCONJ", "SCONJ", "ADP")))


def neg_o2_adv_matter(doc, cues):
    return sum(1 for i in cues if not ((doc[i].dep_ == "neg" and doc[i].head.pos_ in ("ADV", "CCONJ", "SCONJ", "ADP")) or (doc[i].lower_ == "no" and doc[i].head.lower_ == "matter")))


NEG_VARIANTS = {"4.1 base": neg_base, "O1 patterns (not only/just/to mention, no matter, no-X)": neg_o1,
                "O2a head is not an adverb/conjunction (not only)": neg_o2_adv, "O2b = a + 'no matter' by head": neg_o2_adv_matter}


def tgf(cnt):
    d = {c: [int(x) for x in cnt[i]] for i, c in enumerate(CATS)}
    r = T.scores(d, [0] * 7, CORE)
    return r["TGF"], {c: r[c]["F"] for c in ("NAME", "NUM", "NEG", "EVT")}


results, removed_log = {}, []
for sname, rows, kind in SETS:
    t0 = time.time()
    base = np.zeros((len(rows), len(CATS), 4), dtype=np.int64)
    P, G = [], []
    for k, r in enumerate(rows):
        ta, lemmas, text = ts.anchors(r["text"])
        ga = T.graph_anchors(r["graph"]) or {c: [] for c in CATS}
        for i, c in enumerate(CATS):
            rec, sup = T.match(c, ta[c], ga[c], lemmas, r["text"])
            base[k, i] = [len(ta[c]), min(rec, len(ta[c])), len(ga[c]), min(sup, len(ga[c]))]
        P.append(prep(r)); G.append(ga)
        if k % 2000 == 0:
            print(sname, k, flush=True)
    assert all(len(p[3]) == len(ta_) for p, ta_ in [(P[k], ts.anchors(rows[k]["text"])[0]["NEG"]) for k in range(min(len(rows), 200))]), "NEG cue indices differ from the metric"
    docs = np.array([r.get("doc_id") or r.get("file") or str(k) for k, r in enumerate(rows)])
    ud = sorted(set(docs)); idx = {d: np.where(docs == d)[0] for d in ud}
    res = {"sentences": len(rows), "documents": len(ud), "variants": {}}
    bt, bf = tgf(base.sum(0))
    res["base"] = {"TGF_C": bt, **bf}
    iN, iG = CATS.index("NAME"), CATS.index("NEG")
    for cat, VAR, ci in (("NAME", NAME_VARIANTS, iN), ("NEG", NEG_VARIANTS, iG)):
        for vname, fn in VAR.items():
            arr = base.copy()
            tm = time.time()
            nrem = ncov = 0
            for k, r in enumerate(rows):
                doc, ents, spans, cues = P[k]
                if cat == "NAME":
                    kept = fn(doc, ents, spans)
                    ga = G[k]["NAME"]
                    new_t = len(kept)
                    if new_t == len(ents) and kept == [e["text"] for e in ents]:
                        continue
                    rec, _ = T.match("NAME", kept, ga, None, r["text"])
                    arr[k, ci, 0], arr[k, ci, 1] = new_t, min(rec, new_t)
                    lost = base[k, ci, 1] - arr[k, ci, 1]
                    gone = base[k, ci, 0] - new_t
                    nrem += max(gone, 0); ncov += max(lost, 0)
                    if vname != "4.1 base" and gone > 0 and len(removed_log) < 4000:
                        gone_txt = [e["text"] for e in ents if e["text"] not in kept]
                        removed_log.append({"set": sname, "variant": vname, "cat": cat, "text": r["text"][:200], "removed": gone_txt, "covered_lost": int(lost)})
                else:
                    kept = fn(doc, cues)
                    ga_n = len(G[k]["NEG"])
                    if kept == len(cues):
                        continue
                    arr[k, ci, 0], arr[k, ci, 1] = kept, min(kept, ga_n)
                    lost = base[k, ci, 1] - arr[k, ci, 1]
                    gone = base[k, ci, 0] - kept
                    nrem += max(gone, 0); ncov += max(lost, 0)
                    if vname != "4.1 base" and len(removed_log) < 4000:
                        removed_log.append({"set": sname, "variant": vname, "cat": cat, "text": r["text"][:200], "removed": [doc[i].text for i in cues][:gone], "covered_lost": int(lost)})
            secs = time.time() - tm
            vt, vf = tgf(arr.sum(0))
            rng = np.random.default_rng(config.SEED)
            D = np.stack([arr[idx[d]].sum(0) for d in ud]); D0 = np.stack([base[idx[d]].sum(0) for d in ud])
            diffs = []
            for _ in range(500):
                kk = rng.integers(0, len(ud), len(ud))
                diffs.append(tgf(D[kk].sum(0))[0] - tgf(D0[kk].sum(0))[0])
            res["variants"][f"{cat}|{vname}"] = {"TGF_C": vt, "d_TGF_C": round(vt - bt, 4), "d_ci": [round(float(np.percentile(diffs, 2.5)), 4), round(float(np.percentile(diffs, 97.5)), 4)],
                                                 "F_" + cat: vf[cat], "d_F": round(vf[cat] - bf[cat], 4), "text_anchors": int(arr[:, ci, 0].sum()), "removed": int(nrem), "removed_but_covered": int(ncov),
                                                 "seconds_filter_only": round(secs, 3), "sec_per_20k": round(secs / len(rows) * 20000, 2)}
            print(sname, cat, vname, json.dumps(res["variants"][f"{cat}|{vname}"]), flush=True)
    res["base_seconds_total"] = round(time.time() - t0, 1)
    results[sname] = res
    (OUT / "filters_compare.json").write_text(json.dumps(results, indent=1))
(OUT / "filters_removed.jsonl").write_text("\n".join(json.dumps(x) for x in removed_log))
