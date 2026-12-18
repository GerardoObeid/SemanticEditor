"""A pointer head that scores whole spans: every candidate span (start, end) of at most `max_len`
words, plus "none", gets one score per node. Start and end are chosen together, and the span
representation includes its words (their mean), so long spans are judged as a unit."""

import torch
import torch.nn.functional as F


class SpanHead(torch.nn.Module):
    def __init__(self, dim, hidden=256, dropout=0.1, max_len=12, ctx=False):
        super().__init__()
        self.ctx = ctx
        if ctx:  # words only saw their left context in the frozen model: let them see both sides
            self.proj = torch.nn.Linear(dim, hidden)
            self.gru = torch.nn.GRU(hidden, hidden // 2, batch_first=True, bidirectional=True)
            self.ctx_s = torch.nn.Linear(hidden, hidden)
            self.ctx_e = torch.nn.Linear(hidden, hidden)
            self.ctx_m = torch.nn.Linear(hidden, hidden)
        self.max_len = max_len
        self.norm_n = torch.nn.LayerNorm(dim)
        self.norm_w = torch.nn.LayerNorm(dim)
        self.q = torch.nn.Linear(dim, hidden)
        self.k_s = torch.nn.Linear(dim, hidden)
        self.k_e = torch.nn.Linear(dim, hidden)
        self.k_m = torch.nn.Linear(dim, hidden)
        self.length = torch.nn.Embedding(max_len + 1, hidden)
        self.none = torch.nn.Linear(dim, 1)
        self.drop = torch.nn.Dropout(dropout)
        self.scale = hidden**0.5

    def candidates(self, n_words, device="cpu"):
        """(starts, ends) 1-indexed tensors of every candidate span."""
        spans = [(s, e) for s in range(1, n_words + 1) for e in range(s, min(n_words, s + self.max_len - 1) + 1)]
        s = torch.tensor([a for a, _ in spans], device=device)
        e = torch.tensor([b for _, b in spans], device=device)
        return s, e

    def forward(self, nodes, words):
        """-> (logits [N, 1 + C], starts [C], ends [C]); column 0 is "none", column 1 + c is span c."""
        n, w = self.drop(self.norm_n(nodes)), self.drop(self.norm_w(words))
        s, e = self.candidates(w.size(0), w.device)
        ks, ke, km = self.k_s(w), self.k_e(w), self.k_m(w)
        if self.ctx:
            c = self.gru(torch.relu(self.proj(w))[None])[0][0]
            ks, ke, km = ks + self.ctx_s(c), ke + self.ctx_e(c), km + self.ctx_m(c)
        cum = torch.cat([km.new_zeros(1, km.size(1)), km.cumsum(0)], 0)
        size = (e - s + 1).float()[:, None]
        mean = (cum[e] - cum[s - 1]) / size
        span = ks[s - 1] + ke[e - 1] + mean + self.length(e - s + 1)
        logits = self.q(n) @ span.T / self.scale
        return torch.cat([self.none(n), logits], 1), s, e


def target_index(label, starts, ends):
    """Column of the gold span in the logits (0 = none); -100 when the gold span is not a candidate."""
    a, b = label
    if a == 0:
        return 0
    hit = ((starts == a) & (ends == b)).nonzero()
    return int(hit[0]) + 1 if len(hit) else -100


def span_loss(head, nodes, words, labels):
    logits, s, e = head(nodes, words)
    t = torch.tensor([target_index(l, s, e) for l in labels], device=logits.device)
    return F.cross_entropy(logits, t, ignore_index=-100)


@torch.no_grad()
def span_predict(head, nodes, words):
    logits, s, e = head(nodes, words)
    best = logits.argmax(1)
    return [[0, 0] if int(c) == 0 else [int(s[c - 1]), int(e[c - 1])] for c in best]
