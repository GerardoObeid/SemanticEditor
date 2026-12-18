"""One network for all the document-level links of a document.

DocLinkModel
 +- NodeEncoder       frozen parser state + concept/person/number/event embeddings -> BiLSTM over all
 |                    the nodes of the document (reading order) -> one vector per node
 +- AntecedentHead    "which earlier node does this one point to?" (two stages, see the class);
 |                    used for coref, same_event, temporal (+ 4 relations) and relation (+ 3 labels)
 +- ModalHead         strength of every node (none + 6) and its source (author, null-conceiver or a node)

Every head reads the same node vectors, so the whole document is analysed in one pass, with no
generation and no limit on the distance between two nodes."""

from dataclasses import dataclass

import torch
from torch import nn

from . import data

MAX_BUCKET = 8  # sentence distances 0,1,2,3-4,5-8,9-16,17-32,33+
PAIR_FEATURES = 5 + 8
BIG = 1e4


def bucket(d):
    d = d.clamp(min=0).float()
    return torch.where(d < 3, d, 2 + torch.log2(d.clamp(min=1)).ceil().clamp(max=MAX_BUCKET - 3)).long()


class NodeEncoder(nn.Module):
    def __init__(self, in_dim, n_concepts, hidden=256, layers=1, dropout=0.3, attr=True, words=False):
        super().__init__()
        self.use_attr, self.use_words = attr, words
        if attr:  # what the graph says about the node: the LLM sees these in its prompt too
            self.strength = nn.Embedding(1 + len(data.STRENGTH), hidden)
            self.aspect = nn.Embedding(1 + len(data.ASPECT), hidden)
            self.polarity = nn.Embedding(2, hidden)
            self.mode = nn.Embedding(1 + len(data.MODE), hidden)
        if words:  # the words of the sentence that the node is aligned to
            self.word_norm = nn.LayerNorm(in_dim)
            self.word_proj = nn.Linear(in_dim, hidden)
        self.norm = nn.LayerNorm(in_dim)
        self.proj = nn.Linear(in_dim, hidden)
        self.event = nn.Embedding(2, hidden)
        self.concept = nn.Embedding(n_concepts, hidden)
        self.person = nn.Embedding(4, hidden)
        self.number = nn.Embedding(3, hidden)
        self.drop = nn.Dropout(dropout)
        self.lstm = nn.LSTM(hidden, hidden, layers, batch_first=True, bidirectional=True,
                            dropout=dropout if layers > 1 else 0.0)
        self.out_dim = 2 * hidden

    def forward(self, doc):
        h = self.proj(self.norm(doc.x)) + self.event(doc.event) + self.concept(doc.concept)
        h = h + self.person(doc.person) + self.number(doc.number)
        if self.use_attr:
            a = doc.attr
            h = h + self.strength(a[:, 0]) + self.aspect(a[:, 1]) + self.polarity(a[:, 2]) + self.mode(a[:, 3])
        if self.use_words:
            h = h + self.word_proj(self.word_norm(doc.words))
        h, _ = self.lstm(self.drop(torch.relu(h))[None])
        return self.drop(h[0])


class PairFeatures(nn.Module):
    """What the graph says about a pair (node i, candidate j): same concept / person / number / name /
    sentence, and a learned embedding of the sentence distance."""

    def __init__(self):
        super().__init__()
        self.distance = nn.Embedding(MAX_BUCKET, 8)

    def forward(self, doc, cand):
        def same(a, floor):
            return ((a[:, None] == a[cand]) & (a[:, None] > floor)).float()

        gap = doc.sent[:, None] - doc.sent[cand]
        flags = [same(doc.concept, 1), same(doc.person, 0), same(doc.number, 0), same(doc.name, 0),
                 (gap == 0).float()]
        return torch.cat([torch.stack(flags, -1), self.distance(bucket(gap))], -1)


@dataclass
class Ranking:
    cand: torch.Tensor  # [N, K] candidate node of every row
    valid: torch.Tensor  # [N, K] the candidate is allowed
    logits: torch.Tensor  # [N, n_special + K]: special options first, then the K candidates
    pair: torch.Tensor  # [N, K, H] representation of every (node, candidate) pair
    coarse: torch.Tensor  # [N, N] first-stage scores (-inf where not allowed)


class AntecedentHead(nn.Module):
    """Stage 1 scores every allowed pair with a bilinear form (one matrix product, so a document of
    1,200 nodes is cheap) and keeps the best K candidates per node; stage 2 scores those K with an MLP
    on [h_i, h_j, h_i*h_j, pair features]. Special options (for example "no antecedent") have their own
    score. An optional classifier gives a label to the chosen pair (relation type)."""

    def __init__(self, dim, hidden=256, k=20, n_special=1, n_labels=0, dropout=0.3):
        super().__init__()
        self.k, self.n_special = k, n_special
        mlp = lambda: nn.Sequential(nn.Linear(dim, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, hidden))
        self.u, self.v = mlp(), mlp()
        self.mention = nn.Linear(dim, 1)
        self.distance = nn.Embedding(MAX_BUCKET, 1)
        self.features = PairFeatures()
        self.pair_net = nn.Sequential(nn.Linear(3 * dim + PAIR_FEATURES, hidden), nn.ReLU(),
                                      nn.Dropout(dropout), nn.Linear(hidden, hidden), nn.ReLU())
        self.score = nn.Linear(hidden, 1)
        self.special = nn.Linear(dim, n_special)
        self.label = nn.Linear(hidden, n_labels) if n_labels else None

    def forward(self, h, doc, allowed, gold=None):
        n = h.shape[0]
        coarse = self.u(h) @ self.v(h).T + self.mention(h).T
        coarse = coarse + self.distance(bucket(doc.sent[:, None] - doc.sent[None, :])).squeeze(-1)
        coarse = coarse.masked_fill(~allowed, float("-inf"))
        pick = coarse.detach()
        if gold is not None:  # while training the gold antecedents are always among the candidates
            pick = pick.masked_fill(gold & allowed, BIG)
        top = pick.topk(min(self.k, n), dim=1)
        cand, valid = top.indices, top.values > float("-inf")
        z = self.pair_net(torch.cat([h[:, None].expand(-1, cand.shape[1], -1), h[cand],
                                     h[:, None] * h[cand], self.features(doc, cand)], -1))
        pair_logits = self.score(z).squeeze(-1).masked_fill(~valid, float("-inf"))
        return Ranking(cand, valid, torch.cat([self.special(h), pair_logits], 1), z, coarse)

    @staticmethod
    def _nll(logits, target):
        return torch.logsumexp(logits, 1) - torch.logsumexp(logits.masked_fill(~target, float("-inf")), 1)

    def loss(self, rk, rows, gold, gold_special=None, gold_label=None):
        """Marginal likelihood of the gold options. `gold` [N,N] marks the gold antecedent nodes,
        `gold_special` [N] the gold special option (-1 none), `gold_label` [N] the label of the pair."""
        n = gold.shape[0]
        special = torch.zeros(n, self.n_special, dtype=torch.bool, device=gold.device)
        if gold_special is not None:
            has = gold_special >= 0
            special[has.nonzero().squeeze(-1), gold_special[has]] = True
        target = torch.cat([special, gold.gather(1, rk.cand) & rk.valid], 1)
        keep = rows & target.any(1)
        total = self._nll(rk.logits, target)[keep].mean() if keep.any() else rk.logits.sum() * 0
        gold = gold & torch.isfinite(rk.coarse)
        keep1 = rows & gold.any(1)  # stage 1 learns to rank the gold antecedent above every other node
        if keep1.any():
            total = total + self._nll(rk.coarse, gold)[keep1].mean()
        if self.label is not None and gold_label is not None:
            hit = (gold.gather(1, rk.cand) & rk.valid) & rows[:, None]
            row, col = hit.nonzero(as_tuple=True)
            if len(row):
                total = total + nn.functional.cross_entropy(self.label(rk.pair[row, col]), gold_label[row])
        return total

    @torch.no_grad()
    def decode(self, rk):
        """-> (antecedent node or -1, special option or -1, label or -1), one per row."""
        best = rk.logits.argmax(1)
        is_special = best < self.n_special
        col = (best - self.n_special).clamp(min=0)
        row = torch.arange(len(best), device=best.device)
        ante = torch.where(is_special, -1, rk.cand[row, col])
        special = torch.where(is_special, best, -1)
        label = torch.full_like(best, -1)
        if self.label is not None:
            label = self.label(rk.pair[row, col]).argmax(1)
        return ante, special, label


class ModalHead(nn.Module):
    """Every node gets a strength (0 = no modal link, 1-6 = the strengths) and a source: the author,
    the null-conceiver or a node of the last ten sentences (a person, almost always in the same or the
    previous sentence)."""

    def __init__(self, dim, hidden=256, k=20, dropout=0.3):
        super().__init__()
        self.strength = nn.Sequential(nn.Linear(dim, hidden), nn.ReLU(), nn.Dropout(dropout),
                                      nn.Linear(hidden, 1 + len(data.STRENGTH)))
        self.source = AntecedentHead(dim, hidden, k, n_special=2, dropout=dropout)

    def forward(self, h, doc, allowed, gold=None):
        return self.strength(h), self.source(h, doc, allowed, gold)


def masks(doc):
    """{head: (allowed [N,N], rows [N])}: which candidate each head may point to, and which nodes
    it decides for."""
    n = len(doc)
    ev = doc.event.bool()
    earlier = torch.tril(torch.ones(n, n, dtype=torch.bool, device=doc.x.device), diagonal=-1)
    gap = doc.sent[:, None] - doc.sent[None, :]
    both = ev[:, None] & ev[None, :]
    return {
        "coref": (earlier, torch.ones(n, dtype=torch.bool, device=doc.x.device)),
        "same_event": (earlier & both, ev),
        "temporal": (earlier & both, ev),
        "relation": (earlier & both & (gap <= 2), ev),
        "modal": ((gap >= 0) & (gap <= 10) & ~torch.eye(n, dtype=torch.bool, device=doc.x.device),
                  torch.ones(n, dtype=torch.bool, device=doc.x.device)),
    }


def gold_matrix(ante):
    """[N, N] bool, True at (i, ante[i])."""
    n = len(ante)
    m = torch.zeros(n, n, dtype=torch.bool, device=ante.device)
    has = (ante >= 0).nonzero().squeeze(-1)
    m[has, ante[has]] = True
    return m


def cluster_matrix(cluster):
    """[N, N] bool, True where j < i are in the same chain."""
    n = len(cluster)
    same = (cluster[:, None] == cluster[None, :]) & (cluster[:, None] >= 0)
    return same & torch.tril(torch.ones(n, n, dtype=torch.bool, device=cluster.device), diagonal=-1)


class DocLinkModel(nn.Module):
    def __init__(self, in_dim, n_concepts, hidden=256, k=20, layers=1, dropout=0.3, attr=True, words=False):
        super().__init__()
        self.encoder = NodeEncoder(in_dim, n_concepts, hidden, layers, dropout, attr, words)
        d = self.encoder.out_dim
        self.heads = nn.ModuleDict({
            "coref": AntecedentHead(d, hidden, k, 1, 0, dropout),
            "same_event": AntecedentHead(d, hidden, k, 1, 0, dropout),
            "temporal": AntecedentHead(d, hidden, k, 1, len(data.TEMPORAL), dropout),
            "relation": AntecedentHead(d, hidden, k, 1, len(data.RELATION), dropout),
            "modal": ModalHead(d, hidden, k, dropout),
        })

    def forward(self, doc, training=False):
        """-> {head: Ranking} (modal: (strength logits [N,7], Ranking)). With training=True the gold
        antecedents are forced into the candidate lists."""
        h = self.encoder(doc)
        allowed, T = masks(doc), doc.targets
        gold = {
            "coref": cluster_matrix(T["coref"]), "same_event": cluster_matrix(T["same_event"]),
            "temporal": gold_matrix(T["temporal_ante"]), "relation": gold_matrix(T["relation_ante"]),
            "modal": gold_matrix(T["modal_node"]),
        }
        return {name: head(h, doc, allowed[name][0], gold[name] if training else None)
                for name, head in self.heads.items()}

    def loss(self, doc):
        """-> (total, {head: loss}). The modal head learns a strength for every node and a source for
        the nodes that have one."""
        out, (allowed, T) = self.forward(doc, training=True), (masks(doc), doc.targets)
        parts = {}
        for name, ante in (("coref", None), ("same_event", None), ("temporal", "temporal_ante"),
                           ("relation", "relation_ante")):
            gold = cluster_matrix(T[name]) if ante is None else gold_matrix(T[ante])
            label = T.get(name + "_rel")
            none = torch.where(gold.any(1), -1, 0)  # no gold antecedent -> the "no antecedent" option
            parts[name] = self.heads[name].loss(out[name], allowed[name][1], gold, none, label)
        strength, rk = out["modal"]
        has = T["modal_strength"] > 0
        parts["modal"] = nn.functional.cross_entropy(strength, T["modal_strength"]) + self.heads["modal"].source.loss(
            rk, has, gold_matrix(T["modal_node"]), T["modal_special"])
        return sum(parts.values()), {k: v.item() for k, v in parts.items()}

    @torch.no_grad()
    def predict(self, doc):
        """{type: set of link tuples} for one document."""
        out, allowed = self.forward(doc), masks(doc)
        V = doc.variables
        links = {}
        for name in ("coref", "same_event"):
            ante, _, _ = self.heads[name].decode(out[name])
            parent = list(range(len(V)))

            def find(a):
                while parent[a] != a:
                    parent[a] = parent[parent[a]]
                    a = parent[a]
                return a

            rows = allowed[name][1].tolist()
            for i, a in enumerate(ante.tolist()):
                if a >= 0 and rows[i]:
                    parent[find(i)] = find(a)
            roots = {}
            cluster = [roots.setdefault(find(i), len(roots)) for i in range(len(V))]
            size = {c: cluster.count(c) for c in set(cluster)}
            links[name] = data.links_of_clusters(V, doc.sent.tolist(), [c if size[c] > 1 else -1 for c in cluster])
        for name, labels in (("temporal", data.TEMPORAL), ("relation", data.RELATION)):
            ante, _, label = self.heads[name].decode(out[name])
            rows = allowed[name][1].tolist()
            links[name] = set()
            for i, (a, lab) in enumerate(zip(ante.tolist(), label.tolist())):
                if a >= 0 and rows[i]:
                    links[name].add((V[i], labels[lab], V[a]) if name == "temporal" else (labels[lab], V[i], V[a]))
        strength, rk = out["modal"]
        ante, special, _ = self.heads["modal"].source.decode(rk)
        links["modal"] = set()
        for i, s in enumerate(strength.argmax(1).tolist()):
            if s == 0:
                continue
            src = data.SPECIAL_SOURCE[special[i]] if special[i] >= 0 else V[ante[i]] if ante[i] >= 0 else None
            if src is not None:
                links["modal"].add((src, data.STRENGTH[s - 1], V[i]))
        return links
