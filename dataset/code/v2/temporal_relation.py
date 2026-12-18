"""Relation of an event to its DL2 anchor, learned from v3/reviewed (logistic regression on graph features).

    R = Relations(); R.predict(doc_id, skeleton_item, nodes, source) -> (rel, confidence)

5-fold cross-validation by document on v3 (2026-12-17): 77% right (always `overlap`: 49%); 89% when the confidence is at
least 0.8. Used to complete the temporal links of the expansion and to link the events that a review adds.
"""
import functools
import json
import re
from pathlib import Path

import penman

DATA = Path(__file__).resolve().parents[2] / "data"
WORDS = ("then after before later when while now previously earlier finally suddenly next had will was is were are").split()
RELS = {"before", "after", "overlap", "contained"}


def nodes_of(rows, key):
    """{doc: {var: {c, sid, text, at, up}}}: concept, sentence, attributes and the (parent, role) in the layout"""
    out = {}
    for r in rows:
        tree = penman.parse(r["graph"])
        up = {}

        def walk(n):
            for role, t in n[1]:
                if isinstance(t, tuple):
                    up[t[0]] = (n[0], role)
                    walk(t)
        walk(tree.node)
        g = penman.decode(r["graph"])
        at = {}
        for s, q, t in g.attributes():
            at.setdefault(s, {})[q] = t
        for v, _, c in g.instances():
            out.setdefault(r["doc_id"], {})[v] = {"c": str(c), "sid": r[key], "text": r["text"], "at": at.get(v, {}), "up": up.get(v)}
    return out


def features(x, g, src):
    e, a = x["event"], x["anchor"]
    E, Z = g[e], g[a]
    f = {"main": x["main"], "src": src, "e_asp": E["at"].get(":aspect"), "a_asp": Z["at"].get(":aspect"),
         "e_mod": E["at"].get(":modal-strength"), "a_mod": Z["at"].get(":modal-strength"), "e_c": E["c"], "a_c": Z["c"],
         "e_k": bool(re.search(r"-9\d$", E["c"])), "a_k": bool(re.search(r"-9\d$", Z["c"])), "mode": E["at"].get(":mode")}
    f["asp2"] = f"{f['e_asp']}|{f['a_asp']}|{x['main']}"
    if not x["main"]:
        path, v = [], e
        while g[v]["up"] and v != a and len(path) < 12:
            v, r = g[v]["up"]
            path.append((g[v]["c"], r))
        rs = [r for _, r in path]
        f.update(role_top=rs[-1] if rs else None, role_low=rs[0] if rs else None, path=">".join(reversed(rs))[:60])
        for c, _ in path[:-1]:
            if not re.search(r"-\d\d$", c):
                f["via=" + c] = 1
        f["rt_asp"], f["rt_ac"] = f"{f['role_top']}|{f['e_asp']}", f"{f['role_top']}|{f['a_c']}"
    else:
        f["dist"] = min(3, int(re.match(r"s(\d+)", e)[1]) - int(re.match(r"s(\d+)", a)[1]))
        t = E["text"].lower()
        f.update({"w=" + w: 1 for w in WORDS if re.search(rf"\b{w}\b", t)})
        f["sm"] = f"{src}|{f['asp2']}"
    return {k: (v if type(v) in (int, float) else str(v)) for k, v in f.items() if v is not None}


@functools.lru_cache(None)
def sources():
    return {r["doc_id"]: r["source"] for r in map(json.loads, open(DATA / "ATTRIBUTION.jsonl"))}


class Relations:
    def __init__(self):
        from sklearn.feature_extraction import DictVectorizer
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        import doc_fix_rules as F
        import doc_skeleton as SK
        rows = [json.loads(x) for x in open(DATA / "v3/reviewed/sentences.jsonl")]
        N = nodes_of(rows, "sent_id")
        saved = dict(F.V._V2_CACHE)
        F.V._V2_CACHE.clear()
        for s in rows:
            F.V._V2_CACHE.setdefault(s["doc_id"], []).append((int(s["sent_id"].split("-s")[1]), s["text"], s["graph"]))
        X, y = [], []
        for d in map(json.loads, open(DATA / "v3/reviewed/documents.jsonl")):
            T = {t["event"]: t for t in d["doclevel"]["temporal"]}
            for x in SK.skeleton(d["doc_id"]):
                t = T.get(x["event"])
                if x.get("anchor") and t and t["other"] == x["anchor"] and t["rel"] in RELS:
                    X.append(features(x, N[d["doc_id"]], sources()[d["doc_id"]]))
                    y.append(t["rel"])
        F.V._V2_CACHE.clear()
        F.V._V2_CACHE.update(saved)
        self.m = make_pipeline(DictVectorizer(), LogisticRegression(C=0.5, max_iter=3000)).fit(X, y)

    def predict(self, doc, x, nodes):
        p = self.m.predict_proba([features(x, nodes, sources()[doc])])[0]
        return str(self.m.classes_[p.argmax()]), float(p.max())
