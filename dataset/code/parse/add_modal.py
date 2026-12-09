"""Adds `:modal-strength <value>` to the event nodes of our sentence graphs, by CODE (rules X3 of
OUR_GUIDELINES.md + lexicons.json),
and marks what the rules cannot decide so that agents can judge only those cases.

    venv/bin/python dataset/code/parse/add_modal.py            # writes results/ours_40docs_modal_data/ (a COPY; the source folder is never modified)
    venv/bin/python dataset/code/parse/add_modal.py --report   # only the statistics

Output (per jsonl row): `graph` (with the decided attributes), `graph_plain` (the original,
unchanged graph), `modal` (one record per event:
var, concept, value, how), `modal_pending` (events nobody decided yet: they need an agent),
`modal_cues` (what made it hard).
Release convention (checked in umr_curated): `:modal-strength full-affirmative`, written right after
`:aspect`, on event nodes (= nodes with `:aspect`).

how = rule label ('default', 'negated', 'aux:may', 'matrix:want', 'purpose', 'condition', 'imperative', 'reported' (left undecided on purpose), ...)
"""

import argparse, collections, json, re, shutil, sys
from pathlib import Path
import penman
from penman.models.noop import NoOpModel
import spacy

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "results/ours_40docs_data"
DST = ROOT / "results/ours_40docs_modal_data"
LEX = json.load(open(ROOT / "dataset/guidelines/lexicons.json"))["modal"]
NEG = LEX["negate"]
POS_FROM_NEG = {v: k for k, v in NEG.items()}
VALUES = set(LEX["values"])
HARD_ADV = set(LEX["adverbs"])
AUX = dict(LEX["aux_modals"])
CONDITIONAL = set(LEX["conditional_markers"])
COORD = {"and", "or", "either", "but-91", "contrast-91", "and-then", "slash", "multi-sentence"}
REPORTING = set(LEX["reporting_verbs"])
MATRIX = dict(LEX["matrix_predicates"])
nlp = spacy.load("en_core_web_sm")


def lemma_of(concept):
    return re.sub(r"-\d\d$", "", concept).lower()


# ------------------------------------------------------------------ graph structure
class G:
    def __init__(self, text):
        self.g = penman.decode(text, model=NoOpModel())
        self.concept = {s: t for s, r, t in self.g.triples if r == ":instance"}
        self.attrs = collections.defaultdict(list)  # var -> [(role, value)]
        self.edges = []  # (src, role, tgt) as written
        for s, r, t in self.g.triples:
            if r == ":instance":
                continue
            if t in self.concept:
                self.edges.append((s, r, t))
            else:
                self.attrs[s].append((r, t))
        self.children = collections.defaultdict(list)
        self.parent = {}
        for s, r, t in self.edges:
            self.children[s].append((r, t))
            self.parent.setdefault(t, (s, r))
        self.events = [v for v in self.concept if any(r == ":aspect" for r, _ in self.attrs[v])]

    def has(self, v, role, value=None):
        return any(r == role and (value is None or t == value) for r, t in self.attrs[v])

    def subtree(self, v, seen=None):
        seen = seen if seen is not None else set()
        if v in seen:
            return seen
        seen.add(v)
        for _, t in self.children[v]:
            self.subtree(t, seen)
        return seen

    def role_path(self, v):
        """[(parent, role)] from v up to the root, as written."""
        out, cur, guard = [], v, 0
        while cur in self.parent and guard < 60:
            p, r = self.parent[cur]
            out.append((p, r))
            cur, guard = p, guard + 1
        return out


# ------------------------------------------------------------------ text cues
def text_cues(doc):
    """modal markers in the text, with the verb token they hang on."""
    cues = []
    for t in doc:
        lw = t.lemma_.lower()
        if t.dep_ in ("aux", "auxpass") and lw in AUX:
            cues.append(("aux:" + lw, t.head.i, AUX[lw]))
        elif t.dep_ == "aux" and lw == "would":
            cues.append(("aux:would", t.head.i, None))
        elif t.dep_ == "advmod" and lw in HARD_ADV and t.head.pos_ in ("VERB", "AUX"):
            cues.append(("adv:" + lw, t.head.i, LEX["adverbs"][lw]))
        elif lw == "able" and t.dep_ == "acomp":
            cues.append(("able", t.head.i, "neutral-affirmative"))
    return cues


def sentence_flags(doc, text):
    flags = []
    low = {t.lower_ for t in doc}
    if "?" in text:
        flags.append("question")
    if low & CONDITIONAL:
        flags.append("conditional")
    if any(t.lemma_.lower() == "would" for t in doc):
        flags.append("would")
    return flags


def imperative_roots(doc):
    """tokens that are the head of an imperative clause (no overt subject, bare verb, sentence not a
    question)."""
    out = set()
    for s in doc.sents:
        if "?" in s.text:
            continue
        r = s.root
        if r.tag_ == "VB" and not any(c.dep_ in ("nsubj", "nsubjpass", "expl") for c in r.children):
            out.add(r.i)
            out.update(c.i for c in r.conjuncts)
    return out


# ------------------------------------------------------------------ decision
def decide(row):
    text = row["text_raw"]
    doc = nlp(text)
    g = G(row["graph"])
    cues = text_cues(doc)
    flags = sentence_flags(doc, text)
    imp = imperative_roots(doc)
    by_lemma = collections.defaultdict(list)
    for t in doc:
        by_lemma[t.lemma_.lower()].append(t)
    decided, pending, how = {}, {}, {}

    def base_for(v):
        """value from the text cues for the tokens this event may be anchored to; returns (value,
        tag, ambiguous)"""
        cand = [t for t in by_lemma.get(lemma_of(g.concept[v]), [])]
        found = set()
        for tag, head, val in cues:
            for t in cand:
                if (
                    t.i == head
                    or head in {c.i for c in t.conjuncts}
                    or t.i in {c.i for c in doc[head].conjuncts}
                ):
                    found.add((tag, val))
        if not cand:
            return None, None, "unanchored"
        if len(found) > 1:
            return None, None, "cue-conflict"
        if found:
            tag, val = next(iter(found))
            if val is None:
                return None, tag, "no-value"
            # the same lemma may occur twice and only one carries the cue: ambiguous
            if len(cand) > 1 and sum(1 for c in cues if any(c[1] == t.i for t in cand)) < len(cand):
                return None, tag, "which-token"
            return val, tag, None
        return None, None, None

    for v in g.events:
        concept = g.concept[v]
        lem = lemma_of(concept)
        neg = g.has(v, ":polarity", "-")
        # 1. an event reported by another source: left undecided on purpose (X3)
        reported = False
        for p, r in g.role_path(v):
            if (
                g.concept.get(p)
                and lemma_of(g.concept[p]) in REPORTING
                and re.match(r":ARG[1-9]$", r)
                and p != v
                and p in g.events
            ):
                reported = True
        if reported:
            how[v] = "reported"
            continue
        val, tag, amb = base_for(v)
        value, why = None, None
        # 2. purpose / condition / matrix predicate, from the graph alone
        ctx = None
        cur = v
        while (
            cur
            in g.parent
            # walk up through coordinators only: a relative clause or an adjunct keeps its own strength
        ):
            p, r = g.parent[cur]
            if r == ":purpose":
                ctx = ("purpose", "partial-affirmative")
                break
            if r == ":condition":
                ctx = ("condition", "neutral-affirmative")
                break
            if (
                p in g.events
                and re.match(r":ARG[1-9]$", r)
                and lemma_of(g.concept[p]) in MATRIX
                and g.concept[v] != g.concept[p]
            ):
                ctx = ("matrix:" + lemma_of(g.concept[p]), MATRIX[lemma_of(g.concept[p])])
                break
            if p in g.events or lemma_of(g.concept[p]) not in COORD:
                break
            cur = p
        if (
            ctx and ctx[0] == "matrix:tell"
        ):  # 'tell to' (order) and 'tell that' (report) look the same in the graph
            pending[v] = (
                "complement of 'tell': order (partial-affirmative) or report (left undecided)?"
            )
            continue
        if "question" in flags and tag:
            pending[v] = "question with modal cue %s" % tag
            continue
        if ctx and tag and val and val != ctx[1]:
            pending[v] = "cue conflicts with context (%s vs %s)" % (tag, ctx[0])
            continue
        if ctx:
            why, value = ctx
        elif val:
            why, value = tag, val
        elif amb in ("no-value", "cue-conflict", "which-token"):
            pending[v] = "text cue %s (%s)" % (tag or "?", amb)
            continue
        else:
            anch = [t for t in by_lemma.get(lem, [])]
            if any(t.i in imp for t in anch):
                why, value = "imperative", LEX["defaults"]["imperative"]
            else:
                why, value = "default", LEX["defaults"]["declarative"]
        # sentence-level hard cues that the graph did not resolve for this event
        if why in ("default",) and flags:
            if "question" in flags or "conditional" in flags or "would" in flags:
                pending[v] = (
                    "sentence has " + "+".join(flags) + " and the event is not marked by the graph"
                )
                continue
        if neg and value in POS_FROM_NEG:
            pending[v] = "negation on an already negative value (%s)" % why
            continue
        if neg:
            value = NEG.get(value, value)
            why = (why or "") + "+negated"
        decided[v] = (value, why)
    return g, decided, pending, how, flags


def insert_modal(text, var, value):
    """text-level insertion right after the node's own `:aspect <v>`: nothing else in the graph
    string is touched (penman re-encoding moves
    re-entrant node definitions)."""
    m = re.search(r"\(" + re.escape(var) + r"\s*/", text)
    if not m:
        raise ValueError("node %s not found" % var)
    depth, i, in_str = 0, m.start(), False
    while i < len(text):
        ch = text[i]
        if in_str:
            if ch == "\\":
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                break
        elif depth == 1 and text.startswith(":aspect", i):
            a = re.compile(r":aspect\s+[^\s()]+").match(text, i)
            return text[: a.end()] + " :modal-strength " + value + text[a.end() :]
        i += 1
    raise ValueError("node %s has no :aspect" % var)


def apply(g, decided, graph_text):
    for v, (value, _) in decided.items():
        graph_text = insert_modal(graph_text, v, value)
    return graph_text


def process(rows, decisions=None):
    """decisions: {(uid, var): value} from the agents; a value must be one of the six values or
    'undecided' (left without attribute)."""
    decisions = decisions or {}
    stats = collections.Counter()
    out = []
    for row in rows:
        g, decided, pending, how, flags = decide(row)
        for v in list(pending):
            d = decisions.get((row["uid"], v))
            if d is None:
                continue
            if d == "undecided":
                stats["agent_undecided"] += 1
                pending.pop(v)
            elif d in VALUES:
                decided[v] = (d, "agent")
                pending.pop(v)
                stats["agent_decided"] += 1
        stats["sentences"] += 1
        stats["events"] += len(g.events)
        stats["decided"] += len(decided)
        stats["pending"] += len(pending)
        stats["reported_left_undecided"] += sum(1 for h in how.values() if h == "reported")
        for v, (val, why) in decided.items():
            stats["how:" + re.sub(r"[:+].*", "", why)] += 1
            stats["value:" + val] += 1
        if pending:
            stats["sentences_pending"] += 1
        new = dict(row)
        new["graph_plain"] = row["graph"]
        new["graph"] = apply(g, decided, row["graph"])
        new["modal"] = [
            {"var": v, "concept": g.concept[v], "value": val, "how": why}
            for v, (val, why) in decided.items()
        ]
        new["modal_pending"] = [
            {"var": v, "concept": g.concept[v], "reason": why} for v, why in pending.items()
        ]
        new["modal_cues"] = flags
        out.append(new)
    return out, stats


def load_decisions(path):
    out, bad = {}, 0
    for p in sorted(Path(path).glob("decisions_*.jsonl")):
        for l in open(p):
            try:
                r = json.loads(l)
                if r["value"] in VALUES or r["value"] == "undecided":
                    out[(r["uid"], r["var"])] = r["value"]
                else:
                    bad += 1
            except Exception:
                bad += 1
    print(f"decisions loaded: {len(out)} valid, {bad} rejected")
    return out


def emit_tasks(src, out_dir, per_batch=14):
    """one json per batch with only the sentences that have pending events (the agents' input)"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tasks = []
    for f in ("train", "dev", "ours_test"):
        for row in (json.loads(l) for l in open(Path(src) / f"{f}.jsonl")):
            g, decided, pending, how, flags = decide(row)
            if not pending:
                continue
            pretty = penman.encode(
                penman.decode(row["graph"], model=NoOpModel()), indent=4, model=NoOpModel()
            )
            tasks.append(
                {
                    "uid": row["uid"],
                    "text": row["text_raw"],
                    "graph": pretty,
                    "already_decided": [
                        {"var": v, "concept": g.concept[v], "value": val, "how": why}
                        for v, (val, why) in decided.items()
                    ],
                    "left_undecided_because_reported": [
                        {"var": v, "concept": g.concept[v]}
                        for v, h in how.items()
                        if h == "reported"
                    ],
                    "to_decide": [
                        {"var": v, "concept": g.concept[v], "why_hard": why}
                        for v, why in pending.items()
                    ],
                }
            )
    for i in range(0, len(tasks), per_batch):
        json.dump(
            tasks[i : i + per_batch],
            open(out_dir / f"tasks_{i // per_batch + 1}.json", "w"),
            ensure_ascii=False,
            indent=1,
        )
    print(
        f"{len(tasks)} sentences, {sum(len(t['to_decide']) for t in tasks)} events -> {-(-len(tasks) // per_batch)} batch files in {out_dir}"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit-tasks", metavar="DIR")
    ap.add_argument(
        "--decisions", metavar="DIR", help="folder with decisions_*.jsonl from the agents"
    )
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--src", default=str(SRC))
    ap.add_argument("--dst", default=str(DST))
    a = ap.parse_args()
    src, dst = Path(a.src), Path(a.dst)
    if a.emit_tasks:
        emit_tasks(src, a.emit_tasks)
        return
    decisions = load_decisions(a.decisions) if a.decisions else None
    total = collections.Counter()
    for f in ("train", "dev", "ours_test"):
        rows = [json.loads(l) for l in open(src / f"{f}.jsonl")]
        out, st = process(rows, decisions)
        total.update(st)
        print(
            f"{f}: {st['sentences']} sentences, {st['events']} events, decided {st['decided']}, pending {st['pending']} (in {st['sentences_pending']} sentences)"
        )
        if not a.report:
            dst.mkdir(parents=True, exist_ok=True)
            with open(dst / f"{f}.jsonl", "w") as fh:
                for r in out:
                    fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(dict(sorted(total.items())))
    if not a.report:
        for other in src.iterdir():  # inventory and the rest: copied unchanged
            if (
                other.name not in ("train.jsonl", "dev.jsonl", "ours_test.jsonl")
                and other.is_file()
            ):
                shutil.copy(other, dst / other.name)
        print("written to", dst)


if __name__ == "__main__":
    main()
