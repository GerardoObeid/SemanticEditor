"""HOMOGENISATION pass (gpt-4.1-mini, Azure): the model may REWRITE a start graph so that it follows
OUR rules and the conventions of the reviewed sentences most similar to it.
Differences from standardize.process (which only repairs what the checker flags and asks a closed
aspect question): here every graph is looked at, with the full rules plus K retrieved
reviewed examples (text + final graph) from the reference pool, and the model is told it may change
anything that a rule or the examples require, and nothing else.
A rewrite is accepted only if it passes the gate (checker + no say-01 wrapper without cue) AND keeps
every name string and the content lemmas (standardize.drift); otherwise one retry with the
exact issues; otherwise the input graph is kept (flag 'kept_input').
Retrieval is TF-IDF over words (no torch/faiss), so it can run anywhere. The pool must NOT contain
the sentence's own document when measuring (leakage): pass exclude_docs.
"""

import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import conform as K
import build_ours_gold as B

S = K.S
from sklearn.feature_extraction.text import TfidfVectorizer

INSTR = (
    "You are the homogeniser of a UMR sentence-graph dataset. Below are REVIEWED sentences of the dataset: their graphs define the conventions (frames, aspect, names, roles, how a construction is written). "
    "Rewrite the CURRENT graph so that it follows the rules and the same conventions as the reviewed graphs. You may change ANYTHING that a rule or the reviewed examples require (frames, roles, aspect, attachment, "
    "extra or wrong nodes, missing nodes for words of the sentence). Do not invent content that is not in the sentence, do not drop any word's meaning, keep every name string exactly. "
    'If the current graph is already consistent, return it unchanged. Answer with JSON {"graph": "<penman>", "notes": "<one short line: what you changed>"}.'
)


class Pool:
    def __init__(self, records, exclude_docs=()):
        self.recs = [r for r in records if r["doc_id"] not in set(exclude_docs)]
        self.vec = TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)
        self.X = self.vec.fit_transform([r["text"] for r in self.recs])

    def near(self, text, k=8, same_doc=None):
        sims = (self.X @ self.vec.transform([text]).T).toarray().ravel()
        order = sims.argsort()[::-1]
        out = []
        for i in order:
            if same_doc and self.recs[i]["doc_id"] == same_doc:
                continue
            out.append(self.recs[i])
            if len(out) == k:
                break
        return out


def message(text, graph, shots, issues=None):
    L = ["REVIEWED EXAMPLES (conventions to follow):"]
    for r in shots:
        L += [f'Sentence: {r["text"]}', "Graph:", r["graph"], ""]
    L += ["CURRENT sentence:", text, "CURRENT graph:", graph, ""]
    ma = []
    try:
        ma = S.missing_aspect(graph)
    except Exception:
        pass
    if ma:
        L += ["Event nodes without :aspect (every event node needs exactly one): " + ", ".join(ma)]
    if issues:
        L += ["Problems found in your previous attempt (fix them): " + ", ".join(issues)]
    return "\n".join(L)


def homogenise(client, pool, text, graph, sent_no, k=8, same_doc=None):
    """-> (graph, status, usd). status: rewritten | unchanged | kept_input."""
    shots = pool.near(text, k, same_doc)
    spent = 0.0
    issues = None
    for attempt in range(2):
        raw, usd = client.chat(
            [
                {"role": "system", "content": S.RULES + "\n\n" + INSTR},
                {"role": "user", "content": message(text, graph, shots, issues)},
            ]
        )
        spent += usd
        try:
            d = json.loads(raw)
            g, _, _ = S.C.canonicalise(d["graph"], sent_no)
            g = K.conform(g, text, sent_no)[0]
        except Exception as e:
            issues = [f"bad_output:{type(e).__name__}"]
            continue
        iss = B.gate(g, text) + S.drift(graph, g)
        if not iss:
            return (
                g,
                ("unchanged" if S.C.canonicalise(graph, sent_no)[0] == g else "rewritten"),
                spent,
            )
        issues = iss
    return graph, "kept_input", spent
