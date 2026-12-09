"""The whole pipeline: raw text -> sentence graphs (stage 1) -> unique variables (2) -> alignments
by the rule-based aligner -> document-level links (3, 4) -> clean + validate (5) -> UMR text (6).

    from pipeline import Pipeline

    # models and paths come from serving/models.json (slots `parser` and `doclevel`)
    P = Pipeline()
    # -> dict, see parse_document
    r = P.parse_document("Some text ...")

Reuses, does not copy: dataset/code/doclevel/{build_doc_training (prompts, clean), doc_view,
export_umr (render)}, pipeline/aligner.py, dataset/code/gate/check.py.
The result is a PREDICTION from silver-trained models, not gold."""

import collections, contextlib, io, json, os, time
from pathlib import Path
from ._paths import ROOT
from .sentences import split_sentences

CONFIG = Path(os.environ.get("SERVING_MODELS", ROOT / "serving" / "models.json"))
EMPTY = {"temporal": [], "modal": [], "coref": [], "same_event": [], "relations": []}


def umr_variables(graph, n):
    """every variable becomes s<N><first letter of the concept> (a number if it repeats): unique in
    the document, as the links need (same rule as dataset/code/parse/generate_graphs.py)"""
    import penman

    g = penman.decode(graph)
    names, used = {}, set()
    for v, _, c in g.instances():
        base = f"s{n}{c[0].lower() if c[0].isalpha() else 'x'}"
        name, k = base, 1
        while name in used:
            k += 1
            name = f"{base}{k}"
        used.add(name)
        names[v] = name
    edges = set(g.edges())
    return penman.encode(
        penman.Graph(
            [
                (names.get(s, s), r, names.get(o, o) if (s, r, o) in edges else o)
                for s, r, o in g.triples
            ],
            top=names[g.top],
        )
    )


def links_to_annotation(lines_by_sentence):
    """link lines of the model -> annotation dict; chains (coref, same_event) are the connected
    components of the (newer, earlier) pairs. -> (annotation, number of unreadable lines)"""
    ann = {k: [] for k in EMPTY}
    pairs = {"coref": [], "same_event": []}
    bad = 0
    for _, txt in lines_by_sentence:
        for l in txt.splitlines():
            q = l.split("|")[0].split()
            cue = l.split("|", 1)[1].strip() if "|" in l else ""
            if not q or q[0] == "none":
                continue
            if q[0] == "temporal" and len(q) == 4:
                ann["temporal"].append({"event": q[1], "rel": q[2], "other": q[3]})
            elif q[0] == "modal" and len(q) == 4:
                ann["modal"].append({"source": q[1], "strength": q[2], "event": q[3]})
            elif q[0] in pairs and len(q) == 3:
                pairs[q[0]].append((q[1], q[2]))
            elif q[0] == "relation" and len(q) == 4:
                ann["relations"].append({"rel": q[1], "from": q[2], "to": q[3], "cue": cue})
            else:
                bad += 1
    for kind, ps in pairs.items():
        comp = {}

        def find(x):
            while comp.setdefault(x, x) != x:
                comp[x] = comp[comp[x]]
                x = comp[x]
            return x

        for a, b in ps:
            comp[find(a)] = find(b)
        groups = collections.defaultdict(list)
        for x in list(comp):
            groups[find(x)].append(x)
        ann[kind] = [sorted(g) for g in groups.values() if len(g) > 1]
    return ann, bad


class Pipeline:
    def __init__(self, config=None, doclevel=True, sentence_parser=None):
        """sentence_parser: an already loaded SentenceParser to share (the service passes its own,
        so the model is not loaded twice)"""
        import threading

        self.cfg = json.load(open(config or CONFIG))
        self._sp = sentence_parser
        self._dm = None
        self.use_doclevel = doclevel
        self.lock = threading.Lock()
        import doc_view as V, build_doc_training as T, export_umr as EX, aligner as AL

        self.V, self.T, self.EX, self.AL = V, T, EX, AL

    @property
    def sentence_parser(self):
        if self._sp is None:
            from .sentence_stage import SentenceParser

            self._sp = SentenceParser(self.cfg["parser"])
        return self._sp

    @property
    def doc_model(self):
        if self._dm is None:
            from .doc_model import DocModel

            self._dm = DocModel(self.cfg["doclevel"])
        return self._dm

    def _document_links(self, doc_id, good):
        """stage 3 to 5: prompts as in training -> model -> link lines -> annotation -> clean + validate"""
        dc = self.cfg["doclevel"]
        empty = {k: [] for k in EMPTY}
        prompts = [
            (s["sent"], s["prompt"])
            for s in self.T.samples_of(doc_id, empty, int(dc["window"]), int(dc["entity_window"]))
        ]
        ann_raw, _ = links_to_annotation(self.doc_model.generate(prompts))
        known = {v for n, t, g in good for v, *_ in self.V.nodes_of(g)}
        ann_raw["temporal"] = [
            l for l in ann_raw["temporal"] if l.get("event") in known and l.get("other") in known
        ]
        ann_raw["modal"] = [
            l
            for l in ann_raw["modal"]
            if l.get("event") in known and (l.get("source") == "author" or l.get("source") in known)
        ]
        return self.T.clean(doc_id, ann_raw)

    def parse_document(self, text=None, sentences=None, doc_id="doc", max_sents=0, doclevel=None):
        """-> {doc_id, sentences:[{n, text, graph (variables unique in the document), valid,
        gate_issues, words (text.split()), alignment {variable: [first, last] (1-based, 0-0 = no
        word)}}],
        left_out:[n], annotation:{temporal, modal, coref, same_event, relations},
        problems:[validator messages], umr_txt, seconds}
        """
        with self.lock:
            use = self.use_doclevel if doclevel is None else doclevel
            return self._parse_document(text, sentences, doc_id, max_sents, use)

    def _parse_document(self, text, sentences, doc_id, max_sents, use_doclevel):
        t0 = time.time()
        sents = [s.strip() for s in (sentences or split_sentences(text or "")) if s and s.strip()]
        if max_sents:
            sents = sents[:max_sents]
        parsed = self.sentence_parser.parse(sents)
        rows, left_out = [], []
        for n, (s, r) in enumerate(zip(sents, parsed), 1):
            row = {
                "n": n,
                "text": s,
                "graph": None,
                "valid": False,
                "gate_issues": r["gate_issues"],
                "words": s.split(),
                "alignment": {},
            }
            if r["graph"] and r["valid"]:
                try:
                    row["graph"] = umr_variables(r["graph"], n)
                    row["valid"] = True
                    row["alignment"] = {
                        v: list(self.AL.align(row["graph"], s).get(v, (0, 0)))
                        for v, *_ in self.V.nodes_of(row["graph"])
                    }
                except Exception as e:
                    row["gate_issues"] = row["gate_issues"] + [f"graph_not_readable: {str(e)[:60]}"]
            if not row["valid"]:
                left_out.append(n)
            rows.append(row)
        good = sorted((r["n"], r["text"], r["graph"]) for r in rows if r["valid"])
        ann, probs, umr_txt = {k: [] for k in EMPTY}, [], ""
        if good:
            real_load = self.V.load_doc
            # the doc-level tools read the sentences of this document from memory
            self.V.load_doc = lambda doc_id_: good
            try:
                if use_doclevel:
                    ann, probs = self._document_links(doc_id, good)
                    source = "PREDICTED by the document-level model, not gold"
                else:
                    source = "sentence graphs and alignments only (document-level model not run)"
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    self.EX.render(doc_id, ann, probs, source=source)
                umr_txt = (
                    f"# PREDICTION. sentences left out (no valid graph): {left_out}\n"
                    f"# validator problems of the document-level links: {len(probs)}\n"
                    + "".join(f"#   {p}\n" for p in probs[:20])
                    + buf.getvalue()
                )
            finally:
                self.V.load_doc = real_load
        return {
            "doc_id": doc_id,
            "sentences": rows,
            "left_out": left_out,
            "annotation": ann,
            "problems": list(probs),
            "umr_txt": umr_txt,
            "seconds": round(time.time() - t0, 1),
        }
