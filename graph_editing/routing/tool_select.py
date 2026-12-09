"""Which tool does the prompt call for? Semantic ranking, no keyword rules.

The prompt (one clause) is embedded (bge-base) and a logistic regression trained on the example
phrasings of every tool
(`data/tool_exemplars.jsonl`) gives a probability per tool. The library is a training resource:
never copy evaluation prompts into it.
(On the 40 held-out prompts: nearest-example 27/40, this classifier 33/40; C=10 and C=100 tie; only
3 values of C were tried.)
A small LLM (Qwen through Ollama, `ollama_llm`) can make the final choice among the top candidates.
"""

import hashlib
import json
import re
from pathlib import Path

import numpy as np

from graph_editing.routing.index import CACHE

EXEMPLARS = Path(__file__).resolve().parents[1] / "data" / "tool_exemplars.jsonl"
# sentence boundaries ("Dr." protected), "and then/also", ", and <imperative verb>": these split a
# prompt into separate requests (structure, not intent)
ABBREV = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Prof|St|Jr|Sr|vs|etc|e\.g|i\.e)\.|\b[A-Z]\.")
SPLIT = re.compile(r"(?<=[.;!?])\s+|\s+(?:and then|and also|then also|and after that)\s+")


def split_clauses(prompt, min_words=3):
    safe = ABBREV.sub(lambda m: m.group(0).replace(".", "\x00"), prompt)
    parts = [p.replace("\x00", ".").strip(" ,") for p in SPLIT.split(safe) if p and p.strip(" ,")]
    out = []
    for p in parts:
        if out and len(p.split()) < min_words:
            out[-1] += " " + p
        else:
            out.append(p)
    return out or [prompt]


class ToolSelector:
    def __init__(self, index):
        self.ix = index
        rows = [json.loads(l) for l in open(EXEMPLARS)]
        self.tools = sorted({r["tool"] for r in rows})
        self.labels = np.array([self.tools.index(r["tool"]) for r in rows])
        texts = [r["text"] for r in rows]
        from sklearn.linear_model import LogisticRegression

        f = CACHE / f"tools_{hashlib.sha1(chr(10).join(texts).encode()).hexdigest()[:16]}.npy"
        if f.exists():
            self.emb = np.load(f)
        else:
            self.emb = (
                index._embedder()
                .encode(texts, batch_size=64, normalize_embeddings=True, convert_to_numpy=True)
                .astype(np.float32)
            )
            CACHE.mkdir(exist_ok=True)
            np.save(f, self.emb)
        self.clf = LogisticRegression(C=10, max_iter=3000).fit(self.emb, self.labels)

    def op_terms(self, tool, min_count=3):
        """Words that describe the OPERATION of a tool, not the content it acts on: the words of its
        description plus words that recur in
        >= min_count of its example phrasings ('person' for set_person_number). They are removed
        from the retrieval query.
        """
        if not hasattr(self, "_op"):
            from collections import Counter
            from graph_editing.routing.index import tokens
            from graph_editing.routing.tools import TOOLS

            cnt = {t: Counter() for t in self.tools}
            for r in (json.loads(l) for l in open(EXEMPLARS)):
                cnt[r["tool"]].update({n for _, n in tokens(r["text"])})
            self._op = {
                t: {n for _, n in tokens(TOOLS[t].summary)}
                | {w for w, c in cnt[t].items() if c >= min_count}
                for t in self.tools
            }
        return self._op.get(tool, set())

    def rank(self, clause):
        """[(tool, probability)] best first."""
        q = self.ix._embedder().encode([clause], normalize_embeddings=True, convert_to_numpy=True)
        p = self.clf.predict_proba(q)[0]
        return sorted(
            ((self.tools[int(c)], float(x)) for c, x in zip(self.clf.classes_, p)),
            key=lambda x: -x[1],
        )


def ollama_llm(model="qwen2.5:1.5b", host="http://localhost:11434", timeout=120, max_tokens=120):
    """`llm(prompt)->str` for router.route(..., llm=...) on a local Ollama server (`ollama pull
    <model>` first)."""
    import urllib.request

    def call(prompt):
        body = json.dumps(
            {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0, "num_predict": max_tokens},
            }
        ).encode()
        req = urllib.request.Request(
            host + "/api/generate", body, {"Content-Type": "application/json"}
        )
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())["response"]

    return call
