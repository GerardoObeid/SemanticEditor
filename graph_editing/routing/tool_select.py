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
# phrasings made from our own graphs (cli/make_tool_exemplars.py); used when the file exists
CALIBRATION = Path(__file__).resolve().parents[1] / "data" / "calibration.json"
GENERATED = Path(__file__).resolve().parents[1] / "data" / "generated_exemplars.jsonl"
# sentence boundaries ("Dr." protected), "and then/also", ", and <imperative verb>": these split a
# prompt into separate requests (structure, not intent)
ABBREV = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Prof|St|Jr|Sr|vs|etc|e\.g|i\.e)\.|\b[A-Z]\.")
SPLIT = re.compile(r"(?<=[.;!?])\s+|\s+(?:and then|and also|then also|and after that)\s+")


_NLP = []


def _nlp():
    if not _NLP:
        import spacy

        _NLP.append(spacy.load("en_core_web_sm", disable=["ner"]))
    return _NLP[0]


def points_back(clause):
    """True when the clause ends in a verb with only a bare "that"/"this" after it ("... so add that"): it
    has no content of its own, it refers to what the user said before it. (The parser reads that "that"
    as a conjunction, so the shape is read from the last two words.)"""
    words = [t for t in _nlp()(clause) if not t.is_punct]
    return (
        len(words) >= 2
        and words[-1].lower_ in ("that", "this")
        and words[-2].pos_ == "VERB"
        and words[-2].tag_ in ("VB", "VBP")
    )


def _is_command(clause):
    words = [t for t in _nlp()(clause) if not t.is_punct]
    return bool(words) and words[0].tag_ == "VB"


def coordinated_requests(text):
    """Split one sentence into the requests it coordinates, by its syntax: a verb joined to another verb
    ("remove X and change Y", "the class was good, and the professor was present") starts a new request when
    it has its own subject or the sentence is a command. A shared subject ("He opened and closed it")
    is one action and is not split."""
    doc = _nlp()(text)
    cuts = []
    for token in doc:
        if token.dep_ != "conj" or token.pos_ not in ("VERB", "AUX"):
            continue
        if token.head.pos_ not in ("VERB", "AUX") or token.head.dep_ not in ("ROOT", "conj"):
            continue
        own_subject = any(c.dep_ in ("nsubj", "nsubjpass", "expl") for c in token.children)
        command = token.tag_ == "VB"
        if own_subject or command:
            cuts.append(token.left_edge.idx)
    if not cuts:
        return [text]
    bounds = [0] + sorted(set(cuts)) + [len(text)]
    pieces = [text[a:b].strip(" ,") for a, b in zip(bounds, bounds[1:])]
    out = []
    for piece in pieces:
        piece = re.sub(r"\s*,?\s*\b(?:and|but|or)\s*$", "", piece, flags=re.I).strip(" ,")
        if piece:
            out.append(piece)
    return out


def split_clauses(prompt, min_words=3):
    safe = ABBREV.sub(lambda m: m.group(0).replace(".", "\x00"), prompt)
    parts = [p.replace("\x00", ".").strip(" ,") for p in SPLIT.split(safe) if p and p.strip(" ,")]
    parts = [q for p in parts for q in coordinated_requests(p)]
    # "<content>, so add that": a request whose object is a bare "that" points at what was just said, so
    # the clauses before it are its content and the whole is one request
    for i in range(len(parts) - 1, 0, -1):
        if points_back(parts[i]) and not _is_command(parts[i - 1]):
            parts = [" ".join(parts[: i + 1])] + parts[i + 1 :]
            break
    out = []
    for p in parts:
        if out and len(p.split()) < min_words:
            out[-1] += " " + p
        else:
            out.append(p)
    return out or [prompt]


def calibrate(probs, temperature):
    """The probabilities rescaled by one temperature (p ** (1/T), renormalised): T > 1 flattens, T < 1 sharpens."""
    import numpy as np

    q = np.power(np.clip(np.asarray(probs, dtype=float), 1e-12, 1.0), 1.0 / temperature)
    return q / q.sum()


def fitted_temperature():
    """The temperature written by cli/calibrate.py, or 1.0 (the raw probabilities) when none was fitted."""
    try:
        return float(json.loads(CALIBRATION.read_text())["temperature"])
    except (OSError, KeyError, ValueError):
        return 1.0


PER_TOOL = (
    30  # generated phrasings kept per tool: more of them pulled the real prompts toward two tools
)


def capped(rows, per_tool, seed=0):
    """At most `per_tool` generated rows of each tool, chosen with a fixed seed."""
    import random

    chosen, rng = [], random.Random(seed)
    for tool in sorted({r["tool"] for r in rows}):
        group = [r for r in rows if r["tool"] == tool]
        rng.shuffle(group)
        chosen += group[:per_tool]
    return chosen


class ToolSelector:
    def __init__(self, index, generated=PER_TOOL):
        self.ix = index
        rows = [json.loads(l) for l in open(EXEMPLARS)]
        if generated and GENERATED.exists():
            rows += capped([json.loads(l) for l in open(GENERATED)], generated)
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
        self.clf = LogisticRegression(C=10, max_iter=3000, class_weight="balanced").fit(
            self.emb, self.labels
        )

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

    def rank(self, clause, temperature=None):
        """[(tool, probability)] best first. The probabilities are calibrated with the fitted temperature
        (cli/calibrate.py); `temperature=1.0` gives the raw ones."""
        q = self.ix._embedder().encode([clause], normalize_embeddings=True, convert_to_numpy=True)
        p = self.clf.predict_proba(q)[0]
        p = calibrate(p, fitted_temperature() if temperature is None else temperature)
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
