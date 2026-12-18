"""A document as sentence graphs + the links between them (and, when loaded, word alignments).

Where documents come from:
  * `graph/dataset.py`: our own documents (final graphs, document-level links, alignments). This is
    what the commands use by default;
  * `from_umr_txt`: one document in the UMR text layout written by
    `dataset/code/doclevel/export_umr.py` (graphs, alignments and links in one file; the example is
    `tests/fixtures/d0185.txt`);
  * `load_gold`: a gold document of the UMR release, with its links (needs the release data);
  * `from_pairs`: a plain list of (text, graph), no links: only the lexical fallback (shared names
    and lemmas) can connect the sentences.

    venv/bin/python -m graph_editing.graph.doc_graph english_umr-0001          # summary of one gold document
"""

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import penman
from penman.models.noop import NoOpModel

ROOT = Path(__file__).resolve().parents[2]
GOLD_DOCS = ROOT / "umr_curated" / "data" / "documents_gold.jsonl"

LINK_RE = re.compile(r"\(\s*([^\s()]+)\s+:([A-Za-z-]+)\s+([^\s()]+)\s*\)")  # (src :rel tgt)
SECTION_RE = re.compile(r":(temporal|modal|coref)\b")
_HEADING = r"# (?:sentence level graph|alignment|document level annotation):\n"
SECTION_BLOCK_RE = re.compile(
    r"^# (sentence level graph|alignment|document level annotation):\n(.*?)(?=^"
    + _HEADING
    + r"|\Z)",
    re.M | re.S,
)


def lemma(concept):
    """`landslide-01` -> `landslide`; non-frame concepts unchanged."""
    return re.sub(r"-\d\d$", "", concept) if isinstance(concept, str) else ""


@dataclass
class Sentence:
    idx: int
    text: str
    graph: str
    pg: object = None  # penman.Graph or None if the string does not parse
    nodes: dict = field(default_factory=dict)  # var -> concept
    names: dict = field(default_factory=dict)  # var -> "Red Cross" (from :name (n / name :op1 ..))
    parents: dict = field(default_factory=dict)  # var -> [(parent var, role)]
    sid: str = ""  # id in the source file, e.g. "d0025-s001"
    source_id: str = ""  # the id the sentence had before the dataset was renumbered (may be empty)
    # var -> {":quant": "200", ":aspect": "state", ...} (non-variable targets)
    attrs: dict = field(default_factory=dict)
    children: dict = field(default_factory=dict)  # var -> [(role, child var)]
    # var -> (first word, last word), 1-based over text.split(); (0, 0) = no word.
    # Empty when the alignment was not loaded.
    align: dict = field(default_factory=dict)

    @classmethod
    def build(cls, idx, text, graph, sid=""):
        s = cls(idx, text, graph, sid=sid)
        try:
            s.pg = penman.decode(graph, model=NoOpModel())
        except Exception:
            return s
        for src, role, tgt in s.pg.triples:
            if role == ":instance":
                s.nodes[src] = tgt
        ops = {}
        for src, role, tgt in s.pg.triples:
            if role.startswith(":op") and s.nodes.get(src) == "name":
                ops.setdefault(src, []).append((int(role[3:] or 0), str(tgt).strip('"')))
            if role != ":instance" and tgt in s.nodes:
                s.parents.setdefault(tgt, []).append((src, role))
                s.children.setdefault(src, []).append((role, tgt))
            elif role != ":instance":
                s.attrs.setdefault(src, {})[role] = str(tgt).strip('"')
        for src, role, tgt in s.pg.triples:
            if role == ":name" and tgt in ops:
                s.names[src] = " ".join(w for _, w in sorted(ops[tgt]))
        return s

    @property
    def lemmas(self):
        return {lemma(c) for v, c in self.nodes.items() if c != "name"}

    @property
    def roots(self):
        return [v for v in self.nodes if v not in self.parents]


@dataclass
class Link:
    kind: str  # temporal | modal | coref
    src: str
    rel: str
    tgt: str
    src_sent: int = -1  # -1: not a node of any sentence (document-creation-time, root, author)
    tgt_sent: int = -1


class DocGraph:
    def __init__(self, doc_id, sentences, links=None):
        self.doc_id, self.sentences, self.links = doc_id, sentences, links or []
        self.dropped_links = []  # links of the source that name a node no sentence has

    # ---- loading ----
    @classmethod
    def from_pairs(cls, doc_id, pairs):
        """pairs: [(text, graph)] with NO document annotation."""
        return cls(doc_id, [Sentence.build(i, t, g) for i, (t, g) in enumerate(pairs)])

    @classmethod
    def from_umr_txt(cls, path):
        """One document from a `# meta-info :: sent_id = ...` file: per sentence the graph, the
        alignment (`var: first-last`) and the document-level
        block, whose links are collected as for the gold records."""
        text = Path(path).read_text()
        blocks = [b for b in re.split(r"^#{40,}\s*$", text, flags=re.M) if "# meta-info" in b]
        sents, annotations, doc_id = [], [], ""
        for i, block in enumerate(blocks):
            head = re.search(r"sent_id = (\S+) :: doc_id = (\S+)", block)
            words = re.search(r"^Words: (.*)$", block, flags=re.M).group(1)
            parts = dict(SECTION_BLOCK_RE.findall(block))
            s = Sentence.build(i, words, parts["sentence level graph"].strip(), head.group(1))
            s.align = {
                v: (int(a), int(b))
                for v, a, b in re.findall(
                    r"^(\S+): (\d+)-(\d+)$", parts.get("alignment", ""), flags=re.M
                )
            }
            sents.append(s)
            annotations.append(parts.get("document level annotation", ""))
            doc_id = head.group(2)
        doc = cls(doc_id, sents)
        var2sent = doc.var2sent()
        for annotation in annotations:
            doc.links += parse_doc_annotation(annotation, var2sent)
        return doc

    @classmethod
    def from_gold_record(cls, rec):
        sents = [
            Sentence.build(i, s["text"], s["sent_graph"]) for i, s in enumerate(rec["sentences"])
        ]
        doc = cls(rec["doc_id"], sents)
        var2sent = {}
        for s in sents:
            for v in s.nodes:
                var2sent.setdefault(v, s.idx)
        for s, raw in zip(sents, rec["sentences"]):
            doc.links += parse_doc_annotation(raw.get("doc_annotation") or "", var2sent)
        return doc

    @classmethod
    def load_gold(cls, doc_id, path=None):
        """A gold document with its document-level links. Needs the release data, which is not in the
        repository (see umr_data/README.md); raises FileNotFoundError with that hint when it is missing.
        """
        import json

        path = Path(path or GOLD_DOCS)
        if not path.exists():
            raise FileNotFoundError(
                f"{path} not found: the UMR release data is not in the repository. Get it as described "
                "in umr_data/README.md, or load a document that carries its own links with "
                "DocGraph.from_umr_txt."
            )
        for line in open(path):
            rec = json.loads(line)
            if rec["doc_id"] == doc_id:
                return cls.from_gold_record(rec)
        raise KeyError(doc_id)

    # ---- queries ----
    def var2sent(self):
        m = {}
        for s in self.sentences:
            for v in s.nodes:
                m.setdefault(v, s.idx)
        return m

    @property
    def has_links(self):
        return bool(self.links)

    def cross_links(self):
        """Links whose two ends are in DIFFERENT sentences: the ones an edit can break."""
        return [
            l
            for l in self.links
            if l.src_sent >= 0 and l.tgt_sent >= 0 and l.src_sent != l.tgt_sent
        ]

    def neighbours(self, var, kinds):
        """Variables one hop from `var` through temporal / modal links (undirected)."""
        out = set()
        for l in self.links:
            if l.kind in kinds:
                if l.src == var:
                    out.add(l.tgt)
                elif l.tgt == var:
                    out.add(l.src)
        return out

    def linked_sentences(self, idx, kinds=("temporal", "modal", "coref")):
        """{other sentence idx: [Link]} for the links that touch sentence idx."""
        out = {}
        for l in self.cross_links():
            if l.kind not in kinds:
                continue
            if l.src_sent == idx:
                out.setdefault(l.tgt_sent, []).append(l)
            elif l.tgt_sent == idx:
                out.setdefault(l.src_sent, []).append(l)
        return out

    def coref_closure(self, var, rels=None):
        """All variables connected to `var` by coref links (undirected, optionally only those
        relations), including var."""
        seen, todo = {var}, [var]
        while todo:
            v = todo.pop()
            for l in self.links:
                if l.kind == "coref" and (rels is None or l.rel in rels):
                    for a, b in ((l.src, l.tgt), (l.tgt, l.src)):
                        if a == v and b not in seen:
                            seen.add(b)
                            todo.append(b)
        return seen


def parse_doc_annotation(text, var2sent):
    """Tolerant parser of the `doc_annotation` block: collects every (a :rel b) inside the :temporal
    / :modal / :coref parts."""
    links = []
    marks = [(m.start(), m.group(1)) for m in SECTION_RE.finditer(text)]
    for i, (pos, kind) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(text)
        for a, rel, b in LINK_RE.findall(text[pos:end]):
            links.append(Link(kind, a, rel, b, var2sent.get(a, -1), var2sent.get(b, -1)))
    return links


if __name__ == "__main__":
    d = DocGraph.load_gold(sys.argv[1] if len(sys.argv) > 1 else "english_umr-0001")
    from collections import Counter

    print(
        d.doc_id,
        len(d.sentences),
        "sentences,",
        len(d.links),
        "links,",
        len(d.cross_links()),
        "across sentences",
    )
    print(Counter(l.kind for l in d.cross_links()))
    for s in d.sentences[:6]:
        print(
            s.idx,
            s.text[:70],
            "| names:",
            list(s.names.values()),
            "| linked:",
            sorted(d.linked_sentences(s.idx)),
        )
