"""Rule-based node-to-word aligner (silver alignments for sentences that have none). Used only by
build_data.py: the notebooks read its output.

Alignment = for every node variable a 1-indexed word span over `text.split()`; (0, 0) = not aligned
(the release convention).
`python aligner.py` measures it against the real gold alignments of the release (train split, gold
sentences) and prints the result.
"""

import json
import re
import sys
from pathlib import Path

import penman

NLP = None
PRON = {
    "1st": {"i", "me", "my", "mine", "we", "us", "our", "ours", "myself", "ourselves"},
    "2nd": {"you", "your", "yours", "yourself", "yourselves"},
    "3rd": {
        "he",
        "him",
        "his",
        "she",
        "her",
        "hers",
        "they",
        "them",
        "their",
        "theirs",
        "it",
        "its",
        "himself",
        "herself",
        "itself",
        "themselves",
        "one",
    },
}
PLURAL = {
    "we",
    "us",
    "our",
    "ours",
    "they",
    "them",
    "their",
    "theirs",
    "ourselves",
    "themselves",
    "yourselves",
}
CONJ = {
    "and": {"and", ",", ";"},
    "or": {"or"},
    "but-91": {"but", "yet", "however"},
    "contrast-91": {"but", "yet", "however", "although", "though", "while", "whereas"},
}
PEOPLE = {
    "people",
    "person",
    "persons",
    "men",
    "women",
    "man",
    "woman",
    "children",
    "child",
    "residents",
    "individuals",
    "students",
    "protesters",
    "demonstrators",
    "victims",
}
IRREG = {
    "die": {"dead", "death", "died", "dying"},
    "miss": {"missing", "missed"},
    "center": {"central"},
    "navy": {"naval"},
    "good": {"better", "best"},
    "bad": {"worse", "worst"},
}
MONTHS = {
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
    "jan",
    "feb",
    "mar",
    "apr",
    "jun",
    "jul",
    "aug",
    "sep",
    "sept",
    "oct",
    "nov",
    "dec",
}


def nlp():
    global NLP
    if NLP is None:
        import spacy  # imported here: processes that never align (the vLLM venv) need not have it

        NLP = spacy.load("en_core_web_sm", disable=["parser", "ner"])
    return NLP


def norm(tok):
    return re.sub(r"^[^\w]+|[^\w]+$", "", tok.lower().replace("'s", "")) or tok.lower()


def words_of(concept):
    c = re.sub(r"-\d+$", "", concept)
    return [w for w in re.split(r"[-_]", c) if w]


def parse_gold(text):
    """'s1p: 0-0\\ns1l: 9-9' -> {var: (start, end)}; (0,0) for unaligned or odd spans; the first
    span if there are several."""
    out = {}
    for line in (text or "").splitlines():
        m = re.match(r"^(\S+):\s*(.*)$", line)
        if not m:
            continue
        sp = re.findall(r"(-?\d+)-(-?\d+)", m.group(2))
        if sp and int(sp[0][0]) > 0:
            out[m.group(1)] = (int(sp[0][0]), int(sp[0][1]))
        else:
            out[m.group(1)] = (0, 0)
    return out


def align(graph, text, name_nodes=True):
    """{var: (start, end)} for every node of `graph` (original variable names)."""
    toks = text.split()
    if not toks:
        return {}
    from spacy.tokens import Doc

    doc = Doc(nlp().vocab, words=toks)
    for _, proc in nlp().pipeline:
        doc = proc(doc)
    lem = [t.lemma_.lower() for t in doc]
    nz = [norm(t) for t in toks]
    g = penman.decode(graph)
    inst = {s: c for s, r, c in g.triples if r == ":instance"}
    order = list(inst)
    names = {}
    for s, r, t in g.triples:
        if r == ":name":
            names[s] = t
    ops = {}
    for s, r, t in g.triples:
        if r.startswith(":op") and isinstance(t, str):
            ops.setdefault(s, []).append((int(r[3:]), t.strip('"')))
    attrs = {}
    for s, r, t in g.triples:
        if r in (":refer-person", ":refer-number"):
            attrs.setdefault(s, {})[r] = t
    quant = {}
    for s_, r_, t_ in g.triples:
        if r_ == ":quant" and isinstance(t_, (str, int)):
            quant[s_] = re.sub(r"[,]", "", str(t_)).lower()
    nz = [re.sub(r",(?=\d)", "", t) for t in nz]
    used, res, last = set(), {}, 0

    def pick(cands):
        cands = [i for i in cands if i not in used]
        if not cands:
            return None
        after = [i for i in cands if i >= last]
        return (after or cands)[0]

    def span_of_words(ws):
        ws = [w.lower() for w in ws]
        for i in range(len(nz)):
            if i in used or not (nz[i] == ws[0] or lem[i] == ws[0]):
                continue
            j = i
            for w in ws[1:]:
                if j + 1 < len(nz) and (nz[j + 1] == w or lem[j + 1] == w):
                    j += 1
                else:
                    break
            if j - i + 1 == len(ws):
                return i, j
        return None

    for v in order:
        c = inst[v]
        sp = None
        if c == "name":
            if name_nodes and v in ops:
                ws = [w for _, w in sorted(ops[v])]
                sp = span_of_words([norm(w) for w in ws])
        elif v in names and names[v] in ops:
            ws = [norm(w) for _, w in sorted(ops[names[v]])]
            sp = span_of_words(ws)
            if sp is None:
                k = pick([i for i, t in enumerate(nz) if t in ws])
                sp = (k, k) if k is not None else None
        elif (
            c == "person"
            and v in quant
            and quant[v] is not None
            and any(nz[i] == quant[v] and i not in used for i in range(len(nz)))
        ):
            k = pick([i for i in range(len(nz)) if nz[i] == quant[v]])
            sp = (k, k) if k is not None else None
        elif c == "person" and v not in attrs and any(t in PEOPLE for t in nz):
            k = pick([i for i, t in enumerate(nz) if t in PEOPLE])
            sp = (k, k) if k is not None else None
        elif c == "person" and v in attrs and (":refer-person" in attrs[v]):
            p = attrs[v][":refer-person"]
            plural = attrs[v].get(":refer-number") == "plural"
            cand = [
                i
                for i, t in enumerate(nz)
                if t in PRON.get(p, set()) and ((t in PLURAL) == plural or p == "2nd")
            ]
            k = pick(cand)
            sp = (k, k) if k is not None else None
        elif c in CONJ:
            k = pick([i for i, t in enumerate(nz) if t in CONJ[c] or toks[i] in CONJ[c]])
            sp = (k, k) if k is not None else None
        elif c == "date-entity":
            idx = [i for i, t in enumerate(nz) if re.fullmatch(r"\d{1,4}", t) or t in MONTHS]
            if idx:
                sp = (idx[0], idx[-1])
        elif re.search(r"-9[12]$", c) or c in {"amr-unknown", "thing", "event"}:
            sp = None
        else:
            ws = words_of(c)
            if len(ws) > 1:
                sp = span_of_words(ws)
            if sp is None and ws:
                w = ws[0]
                cand = [
                    i
                    for i in range(len(nz))
                    if nz[i] == w
                    or lem[i] == w
                    or (len(w) >= 4 and len(nz[i]) >= 4 and nz[i][:4] == w[:4])
                    or nz[i] in IRREG.get(w, ())
                ]
                k = pick(cand)
                sp = (k, k) if k is not None else None
        if sp is None:
            res[v] = (0, 0)
        else:
            res[v] = (sp[0] + 1, sp[1] + 1)
            used.update(range(sp[0], sp[1] + 1))
            last = sp[0]
    return res


def fmt(al):
    return "\n".join(f"{v}: {a}-{b}" for v, (a, b) in al.items())


def evaluate(root=None, name_nodes=True, limit=None):
    """Node-level agreement with the release's real alignments: exact span match over all nodes;
    P/R/F1 over aligned nodes only."""
    root = Path(root or Path(__file__).resolve().parents[1])
    P = {}
    for l in open(root / "umr_data/data/processed_splits/train_phase3_sentence.jsonl"):
        r = json.loads(l)
        P[(r["doc_id"], r["block_idx"], r["snt_id"])] = r
    n = exact = tp = fp = fn = 0
    sents = 0
    for l in open(root / "umr_curated/data/train.jsonl"):
        r = json.loads(l)
        if r["tier"] != "gold":
            continue
        doc, blk, sid = r["uid"].split(":", 2)
        p = P.get((doc, int(blk), sid))
        if not p or not p.get("alignments"):
            continue
        gold = parse_gold(p["alignments"])
        pred = align(p["sent_graph"], p["text"], name_nodes)
        sents += 1
        for v, gsp in gold.items():
            if v not in pred:
                continue
            psp = pred[v]
            n += 1
            exact += psp == gsp
            if gsp != (0, 0):
                fn += psp != gsp
                if psp == gsp:
                    tp += 1
            if psp != (0, 0):
                fp += psp != gsp
        if limit and sents >= limit:
            break
    prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    return {
        "sentences": sents,
        "nodes": n,
        "exact_match_all_nodes": round(exact / n, 4),
        "aligned_P": round(prec, 4),
        "aligned_R": round(rec, 4),
        "aligned_F1": round(2 * prec * rec / max(prec + rec, 1e-9), 4),
    }


if __name__ == "__main__":
    for nn in (True, False):
        print("name_nodes aligned" if nn else "name_nodes unaligned", evaluate(name_nodes=nn))
