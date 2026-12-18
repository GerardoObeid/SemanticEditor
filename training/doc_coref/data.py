"""Documents as sets of nodes, with the gold of every document-level link type.

Input per node: the state of the frozen sentence parser at the node's concept (extracted by
alignment_probe.extract), plus what the graph says (concept, person, number, name, event or not).
Gold: `dataset/data/v2/documents.jsonl` (`doclevel`). Links are scored as the document-level LLM is
(training/doclevel/data.py): exact link tuples, pooled over documents:

    coref, same_event   (newer, earlier)          neighbours of every chain sorted by (sentence, variable)
    temporal            (event, relation, other)  `event` is always the newer end
    modal               (source, strength, event) source: author, null-conceiver or a node
    relation            (relation, from, to)      the cue text is not predicted and not scored
"""

import collections
import json
import re
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import penman
import torch

EVENT = re.compile(r"-\d+$")
TYPES = ("coref", "same_event", "temporal", "modal", "relation")
TEMPORAL = ("overlap", "after", "before", "contained")
STRENGTH = ("full-affirmative", "partial-affirmative", "neutral-affirmative", "full-negative",
            "neutral-negative", "partial-negative")
RELATION = ("contrast", "cause", "condition")
PERSON = {"1st": 1, "2nd": 2, "3rd": 3}
NUMBER = {"singular": 1, "plural": 2}
SPECIAL_SOURCE = ("author", "null-conceiver")
ASPECT = ("state", "performance", "activity", "habitual", "process", "endeavor")
MODE = ("imperative", "interrogative", "expressive")


@dataclass
class DocExample:
    doc_id: str
    variables: list
    x: torch.Tensor  # [N, D] frozen features
    sent: torch.Tensor  # [N] sentence number, 1-based
    event: torch.Tensor  # [N] 1 for a predicate (`-01`)
    concept: torch.Tensor  # [N] concept id (0 pad, 1 unknown)
    person: torch.Tensor  # [N] 0 none, 1-3
    number: torch.Tensor  # [N] 0 none, 1-2
    name: torch.Tensor  # [N] hash of the :name string, 0 none
    attr: torch.Tensor  # [N, 4] modal-strength (0 none, 1-6), aspect (0 none, 1-6), polarity (1 if -), mode (0 none, 1-3)
    words: torch.Tensor = None  # [N, D] mean state of the words aligned to the node (zeros if none), optional
    targets: dict = field(default_factory=dict)  # tensors for training
    gold: dict = field(default_factory=dict)  # {type: set of link tuples}

    def __len__(self):
        return len(self.variables)

    def to(self, device):
        for k in ("x", "sent", "event", "concept", "person", "number", "name", "attr", "words"):
            if getattr(self, k) is not None:
                setattr(self, k, getattr(self, k).to(device))
        self.targets = {k: v.to(device) for k, v in self.targets.items()}
        return self


def links_of_clusters(variables, sent, cluster):
    """{(newer, earlier)}: neighbours of every chain with two or more nodes."""
    chains = {}
    for v, s, c in zip(variables, sent, cluster):
        if c >= 0:
            chains.setdefault(c, []).append((s, v))
    out = set()
    for members in chains.values():
        members.sort()
        out.update((b[1], a[1]) for a, b in zip(members, members[1:]))
    return out


def node_attributes(graph):
    """Per instance of a graph: (variable, concept, person, number, name hash, attr), attr = the four
    numbers of DocExample.attr."""
    g = penman.decode(graph)
    person, number, parts, name_of = {}, {}, collections.defaultdict(list), {}
    extra = collections.defaultdict(lambda: [0, 0, 0, 0])
    for s, r, t in g.attributes():
        if r == ":refer-person":
            person[s] = PERSON.get(t, 0)
        elif r == ":refer-number":
            number[s] = NUMBER.get(t, 0)
        elif r.startswith(":op"):
            parts[s].append((r, t.strip('"')))
        elif r == ":modal-strength" and t in STRENGTH:
            extra[s][0] = STRENGTH.index(t) + 1
        elif r == ":aspect" and t in ASPECT:
            extra[s][1] = ASPECT.index(t) + 1
        elif r == ":polarity":
            extra[s][2] = 1
        elif r == ":mode" and t in MODE:
            extra[s][3] = MODE.index(t) + 1
    for s, r, t in g.edges():
        if r == ":name":
            name_of[s] = t
    out = []
    for v, _, c in g.instances():
        words = [w for _, w in sorted(parts.get(name_of.get(v), []))]
        h = zlib.crc32(" ".join(words).lower().encode()) % (2**31) + 1 if words else 0
        out.append((v, c, person.get(v, 0), number.get(v, 0), h, tuple(extra[v])))
    return out


def concept_vocab(sentences, doc_ids, min_count=2):
    count = collections.Counter(
        c for s in sentences if s["doc_id"] in doc_ids for _, c, *_ in node_attributes(s["graph"])
    )
    return {c: i + 2 for i, c in enumerate(sorted(c for c, n in count.items() if n >= min_count))}


def load_packed(path):
    return torch.load(path, weights_only=False)


def _targets(dl, index):
    n = len(index)
    neg = lambda: torch.full((n,), -1, dtype=torch.long)
    T = {}
    for kind in ("coref", "same_event"):
        cluster = neg()
        for c, chain in enumerate(dl[kind]):
            for v in chain:
                if v in index:
                    cluster[index[v]] = c
        T[kind] = cluster
    ante, rel = neg(), neg()
    for t in dl["temporal"]:
        i, j = index[t["event"]], index[t["other"]]
        if j < i:
            ante[i], rel[i] = j, TEMPORAL.index(t["rel"])
    T["temporal_ante"], T["temporal_rel"] = ante, rel
    strength, special, node = torch.zeros(n, dtype=torch.long), neg(), neg()
    for m in dl["modal"]:
        if m["event"] not in index:
            continue
        i = index[m["event"]]
        strength[i] = STRENGTH.index(m["strength"]) + 1
        if m["source"] in SPECIAL_SOURCE:
            special[i] = SPECIAL_SOURCE.index(m["source"])
        elif m["source"] in index:
            node[i] = index[m["source"]]
    T["modal_strength"], T["modal_special"], T["modal_node"] = strength, special, node
    ante, rel = neg(), neg()
    for r in dl["relations"]:
        i, j = index[r["from"]], index[r["to"]]
        if j < i:
            ante[i], rel[i] = j, RELATION.index(r["rel"])
    T["relation_ante"], T["relation_rel"] = ante, rel
    return T


def _gold(dl, variables, sent):
    index = {v: i for i, v in enumerate(variables)}
    gold = {}
    for kind in ("coref", "same_event"):
        cluster = [-1] * len(variables)
        for c, chain in enumerate(dl[kind]):
            for v in chain:
                if v in index:
                    cluster[index[v]] = c
        gold[kind] = links_of_clusters(variables, sent, cluster)
    gold["temporal"] = {(t["event"], t["rel"], t["other"]) for t in dl["temporal"]}
    gold["modal"] = {(m["source"], m["strength"], m["event"]) for m in dl["modal"]}
    gold["relation"] = {(r["rel"], r["from"], r["to"]) for r in dl["relations"]}
    return gold


def build(documents, sentences, features, vocab, spans=None):
    """DocExamples of the documents whose sentences all have features (and as many nodes as the graph)."""
    by_doc = collections.defaultdict(list)
    for row in sentences:
        by_doc[row["doc_id"]].append(row)
    examples = []
    for doc in documents:
        rows = sorted(by_doc.get(doc["doc_id"], []), key=lambda r: r["sent_id"])
        if not rows or any(r["sent_id"] not in features for r in rows):
            continue
        cols = collections.defaultdict(list)
        ok = True
        for n, row in enumerate(rows, 1):
            attrs = node_attributes(row["graph"])
            if len(attrs) != len(features[row["sent_id"]]):
                ok = False
                break
            for v, c, p, num, h, ex in attrs:
                cols["attr"].append(list(ex))
                cols["v"].append(v)
                cols["event"].append(int(bool(EVENT.search(c))))
                cols["concept"].append(vocab.get(c, 1))
                cols["person"].append(p)
                cols["number"].append(num)
                cols["name"].append(h)
                cols["sent"].append(n)
        if not ok:
            continue
        index = {v: i for i, v in enumerate(cols["v"])}
        t = lambda k: torch.tensor(cols[k])
        examples.append(
            DocExample(
                doc["doc_id"], cols["v"],
                torch.cat([features[r["sent_id"]] for r in rows]).float(),
                t("sent"), t("event"), t("concept"), t("person"), t("number"), t("name"), t("attr"),
                torch.cat([spans[r["sent_id"]] for r in rows]).float() if spans else None,
                _targets(doc["doclevel"], index), _gold(doc["doclevel"], cols["v"], cols["sent"]),
            )
        )
    return examples


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def scores(gold, predicted):
    """Precision, recall and F1 of exact links, pooled over documents (lists of link sets)."""
    ok = sum(len(g & p) for g, p in zip(gold, predicted))
    n_pred, n_gold = sum(map(len, predicted)), sum(map(len, gold))
    p, r = (ok / n_pred if n_pred else 0.0), (ok / n_gold if n_gold else 0.0)
    return {"gold": n_gold, "predicted": n_pred, "correct": ok, "precision": round(p, 4),
            "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}
