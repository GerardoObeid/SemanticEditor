"""Router: (document graph, prompt) -> EditPlan = which TOOL(S) of tools.py the prompt calls for, on
which sentences and nodes.

1. split the prompt into requests (clauses)
2. rank the tools by meaning (tool_select.py, embeddings; no keyword rules)
3. for the top candidates: find the target sentences with the index (exact graph evidence + dense),
  follow document links, and check on the
   graph which matched nodes the tool can act on (`applies`): a tool that cannot act on what the
   prompt is about is demoted
4. if the result is not confident, optionally ask a small LLM to choose among the top candidates
  (closed choice, line format)

    venv/bin/python -m graph_editing.cli.suggest "Replace Mousepox with smallpox" --doc d0025
"""

import re

import numpy as np
from pathlib import Path

from graph_editing.routing.index import GraphIndex
from graph_editing.routing.ground import Grounder
from graph_editing.routing.schema import Edit, EditPlan, Site, Target
from graph_editing.routing.tool_select import ToolSelector, split_clauses
from graph_editing.routing.tools import TOOLS, applicable_nodes

# what an edit drags along through document links (only when the document has links): entity tools
# follow the same entity everywhere;
# event tools follow the same event and its temporal/modal links
FOLLOW = {
    "entity": {"coref": {"same-entity"}},
    "event": {"coref": {"same-event"}, "other": ("temporal", "modal")},
}
KIND = {
    "change_name": "entity",
    "set_quantity": "entity",
    "change_concept": "entity",
    "change_frame": "entity",
    "set_polarity": "event",
    "set_aspect": "event",
    "set_modality": "event",
    "remove_subgraph": "event",
    "replace_subgraph": "event",
    "delete_sentence": "event",
    "merge_sentences": "event",
    "split_sentence": "event",
    "assert_claim": "event",
}
# a named entity / number in the prompt: take every mention, not the best ones
STRONG_TOOLS = (
    "change_name",
    "set_quantity",
)
ORDINALS = {
    w: i
    for i, w in enumerate(
        "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth".split()
    )
}
ORDINALS.update({"last": -1, "final": -1, "opening": 0, "closing": -1, "penultimate": -2})
# cosine below this with no exact evidence = nothing matches (NOT calibrated; unrelated sentences
# sit around 0.35-0.5)
DENSE_FLOOR = 0.5
# probability margin (best - runner-up) that counts as fully confident (read off the 40-prompt eval:
# margin < 0.08 -> 5/14 wrong, >= 0.08 -> 2/26 wrong; NOT independent)
LLM_BELOW = (
    0.5  # the small LLM is asked only when the calibrated probability of the tool is below this
)
GATE = 0.7  # probability factor for a node tool that cannot act on the nodes the prompt is about


# ---------------------------------------------------------------- retrieval
ORD = r"(?:" + "|".join(sorted(ORDINALS, key=len, reverse=True)) + r"|\d+(?:st|nd|rd|th))"
KIND_WORD = r"(?:sentence|paragraph|line|section)"


def positional_targets(doc, prompt):
    """Structural references to positions: 'first sentence', 'first and second sentences',
    'sentences 6 and 7', 'at the end', 'at the beginning'."""
    n, out = len(doc.sentences), []
    for m in re.finditer(
        rf"\b({ORD}(?:\s*(?:,|and|&)\s*{ORD})*)\s+(?:\w+\s+)?{KIND_WORD}s?", prompt, re.I
    ):
        out += [
            (((int(o[:-2]) - 1) if o[0].isdigit() else ORDINALS[o.lower()]) % n, m.group(0))
            for o in re.findall(ORD, m.group(1), re.I)
        ]
    for m in re.finditer(
        r"\b(?:sentences?|lines?)\s+(?:no\.?\s*|numbers?\s*|#)?(\d+(?:\s*(?:,|and|&|-|to)\s*\d+)*)",
        prompt,
        re.I,
    ):
        nums = [int(x) for x in re.findall(r"\d+", m.group(1))]
        if re.search(r"-|to", m.group(1)) and len(nums) == 2 and nums[0] < nums[1]:
            nums = list(range(nums[0], nums[1] + 1))
        out += [(k - 1, m.group(0)) for k in nums if 1 <= k <= n]
    if not out:
        if re.search(r"\bat the (?:very )?(?:end|bottom)\b|\bthe (?:very )?end of\b", prompt, re.I):
            out.append((n - 1, "at the end"))
        elif re.search(
            r"\bat the (?:very )?(?:start|beginning|top)\b|\bthe (?:very )?(?:start|beginning) of\b",
            prompt,
            re.I,
        ):
            out.append((0, "at the beginning"))
    return out


# weight of the prompt-sentence cosine next to the grounded score (normalised to 0..1) in `hybrid`
# retrieval
HYBRID_DENSE = 1.0
# keep sentences scoring at least this fraction of the best (0.6 for tools that edit every mention)
SELECT_RATIO = 0.75


def retrieval_trace(doc, prompt, tool, index, gs=None, novel=None, mode=None, ratio=None):
    """The decision, with its explanation. One entry per candidate sentence (those any grounding
    reached), best first:
      parts       what each matched item contributed (kind, item, prompt span, how it matched,
      similarity, idf, weight, contribution)
      grounded    the sentence's grounded score divided by the best sentence's;  dense  whole-prompt
      similarity scaled 0-1 in the document (hybrid only)
      final       grounded + HYBRID_DENSE x dense;  selected / why  whether it is returned and the
      rule that decided
    `gs` (groundings) may be passed to replay the decision without some evidence (used for
    counterfactuals). score_sentences() returns exactly the selected entries.
    """
    mode = mode or getattr(index, "retrieval", "hybrid")
    sel = getattr(index, "_sel", None)
    drop = sel.op_terms(tool) if sel else ()
    lo, hi = index.slice[doc.doc_id]
    gr = getattr(index, "_gr", None) or Grounder(index)
    index._gr = gr
    if gs is None:
        gs, novel = gr.ground(prompt, doc.doc_id, drop)
    detail = {g - lo: v for g, v in gr.score(gs, doc.doc_id, detail=True).items() if lo <= g < hi}
    dense = cos = None
    if mode == "hybrid" and index.dense_ready():
        cos = index.dense(prompt, lo, hi)
        dense = (cos - cos.min()) / ((cos.max() - cos.min()) or 1.0)
    tr = {
        "tool": tool,
        "mode": mode,
        "groundings": [g.to_dict() for g in gs],
        "novel": novel or [],
        "sentences": [],
        "rule": "",
    }
    if not detail:  # nothing grounded: whole-prompt similarity or nothing
        tr["rule"] = "no grounding: whole-prompt similarity"
        if TOOLS[tool].select != "best_or_doc" and dense is not None:
            for i in np.argsort(-dense)[:3]:
                tr["sentences"].append(
                    {
                        "idx": int(i),
                        "parts": [],
                        "nodes": [],
                        "grounded": 0.0,
                        "dense": round(float(dense[i]), 2),
                        "final": float(dense[i]),
                        "selected": bool(cos[i] >= DENSE_FLOOR),
                        "why": f"similarity {cos[i]:.2f} "
                        + (">=" if cos[i] >= DENSE_FLOOR else "<")
                        + f" floor {DENSE_FLOOR}",
                    }
                )
        return tr
    mx = max(v["score"] for v in detail.values())
    rows = []
    for i, v in detail.items():
        gnorm = v["score"] / mx
        rows.append(
            {
                "idx": i,
                "parts": v["parts"],
                "nodes": v["nodes"],
                "why_list": v["why"],
                "grounded": round(gnorm, 3),
                "dense": round(float(dense[i]), 3) if dense is not None else None,
                "final": gnorm + (HYBRID_DENSE * float(dense[i]) if dense is not None else 0.0),
            }
        )
    rows.sort(key=lambda x: -x["final"])
    top = rows[0]["final"]
    if tool in STRONG_TOOLS:
        kinds = {"change_name": ("entity:",), "set_quantity": ("number:", "date:")}[tool]
        strong = {x["idx"] for x in rows if any(w.startswith(kinds) for w in x["why_list"])} or {
            x["idx"]
            for x in rows
            if any(w.startswith(("entity:", "number:", "date:")) for w in x["why_list"])
        }
        if strong:
            tr["rule"] = (
                f"{tool} takes every sentence with {'/'.join(k.rstrip(':') for k in kinds)} evidence"
            )
            for x in rows:
                x["selected"], x["why"] = (x["idx"] in strong), (
                    "has the evidence" if x["idx"] in strong else "no name/value evidence"
                )
            tr["sentences"] = rows
            return tr
    ratio = ratio if ratio is not None else (0.6 if TOOLS[tool].select == "all" else SELECT_RATIO)
    tr["rule"] = f"keep final >= {ratio} x best ({top:.2f})"
    for x in rows:
        x["selected"] = x["final"] >= ratio * top
        x["why"] = (
            f"final {x['final']:.2f} = {x['final'] / top:.0%} of best "
            + (">=" if x["selected"] else "<")
            + f" {ratio:.0%}"
        )
    tr["sentences"] = rows
    return tr


def score_sentences(doc, prompt, tool, index, info=None, ratio=None):
    """{sent_idx: (score, reasons, matched vars)}: the sentences the prompt is about.
    retrieval (index.retrieval): "lexical" = word/name/concept matching (baseline); "grounded" =
    entities/frames of the prompt grounded in the graph
    (ground.py); "hybrid" = grounded + sentence similarity of the whole prompt (bge). Tools that
    edit a name/number take EVERY mention.
    grounded / hybrid are computed by retrieval_trace(), so the explanation IS the decision."""
    mode = getattr(index, "retrieval", "hybrid")
    sel = getattr(index, "_sel", None)
    # operation words ("first person", "formal") are not content
    drop = sel.op_terms(tool) if sel else ()
    lo, hi = index.slice[doc.doc_id]
    if mode == "lexical":
        return _lexical(doc, prompt, tool, index, drop)
    gr = getattr(index, "_gr", None) or Grounder(index)
    index._gr = gr
    gs, novel = gr.ground(prompt, doc.doc_id, drop)
    if info is not None:
        info["grounded"], info["novel"] = [g.to_dict() for g in gs], novel
    if (
        mode == "dense"
        and tool not in STRONG_TOOLS
        and TOOLS[tool].select != "all"
        and index.dense_ready()
    ):
        # sentence similarity alone: keep what is within 0.03 of the best
        cos = index.dense(prompt, lo, hi)
        nodes = {g - lo: v[2] for g, v in gr.score(gs, doc.doc_id).items()}
        return {
            int(i): (float(cos[i]), [f"sim={cos[i]:.2f}"], nodes.get(int(i), []))
            for i in np.argsort(-cos)[:POOL_MAX]
            if cos[i] >= cos.max() - 0.03
        }
    tr = retrieval_trace(doc, prompt, tool, index, gs, novel, mode, ratio)
    out = {}
    for x in tr["sentences"]:
        if x["selected"]:
            why = list(x.get("why_list", [])) + (
                [f"sim:{x['dense']:.2f}"]
                if x.get("dense") is not None and x.get("why_list")
                else []
            )
            out[x["idx"]] = (x["final"], why or [f"dense:{x['final']:.2f}"], x["nodes"])
    return out


def _lexical(doc, prompt, tool, index, drop):
    """Baseline: word/name/concept postings of the index (no spaCy, no grounding)."""
    hits = index.search(prompt, doc.doc_id, drop=drop)
    exact = [h for h in hits if h.exact]
    if TOOLS[tool].select == "best_or_doc" and not exact:
        return {}
    if TOOLS[tool].select == "all" and exact:
        strong = (
            [h for h in exact if any(r.startswith(("name", "number")) for r in h.reasons)]
            if tool in STRONG_TOOLS
            else []
        )
        chosen = strong or [h for h in exact if h.score >= 0.6 * exact[0].score]
    elif exact:
        chosen = [h for h in exact if h.score >= 0.75 * exact[0].score]
    else:
        chosen = [h for h in hits[:3] if h.dense >= DENSE_FLOOR] if index.emb is not None else []
    return {h.idx: (h.score, list(h.reasons), h.nodes) for h in chosen}


def route_targets(doc, prompt, tool, index, notes, info=None):
    n = len(doc.sentences)
    spec = TOOLS[tool]
    direct = {}
    pos = positional_targets(doc, prompt)
    for i, why in pos:
        direct[i] = Target(
            i, "anchor" if tool == "insert_sentence" else "direct", [f"position:{why}"], [], 10.0
        )
    if not pos:
        if spec.select == "doc":
            direct = {
                s.idx: Target(s.idx, "direct", ["whole-document"], [], 0.1) for s in doc.sentences
            }
        else:
            for i, (sc, why, nodes) in score_sentences(doc, prompt, tool, index, info).items():
                direct[i] = Target(i, "direct", why, nodes, sc)
            if not direct and spec.select == "best_or_doc":
                direct = {
                    s.idx: Target(s.idx, "direct", ["whole-document"], [], 0.1)
                    for s in doc.sentences
                }
    targets = dict(direct)
    kind = KIND.get(tool)
    if kind and doc.has_links:
        follow = FOLLOW[kind]
        for t in list(direct.values()):
            for v in t.nodes:
                reach = {(u, "coref") for u in doc.coref_closure(v, follow["coref"]) - {v}}
                reach |= {(u, k) for k in follow.get("other", ()) for u in doc.neighbours(v, (k,))}
                for u, k in reach:
                    j = doc.var2sent().get(u, -1)
                    if j >= 0 and j not in targets:
                        targets[j] = Target(j, "linked", [f"{k}:{v}~{u}"], [u], 1.0)
    elif kind in ("event",) and not doc.has_links:
        notes.append(
            "document has no temporal/modal/coref links: sentences that depend on the target cannot be listed (no 'linked' targets)"
        )
    ts = sorted(targets.values(), key=lambda t: t.sent_idx)
    preserve = [i for i in range(n) if i not in targets] if tool != "reorder_sentences" else []
    return ts, preserve


def sites_for(doc, tool, targets):
    """Nodes of the targets where the tool can act: matched nodes first; none matched (position /
    whole-document targets) = left to the planner."""
    out = []
    for t in targets:
        s = doc.sentences[t.sent_idx]
        among = (
            t.nodes
            if t.nodes
            else (
                list(s.nodes)
                if t.reasons and t.reasons[0].startswith(("whole-document", "position"))
                else []
            )
        )
        out += [Site(t.sent_idx, v, s.nodes[v]) for v in applicable_nodes(s, tool, among)]
    return out


# ---------------------------------------------------------------- tool choice
def rank_tools(clause, index):
    """[(tool, probability)] by meaning; [] if no embeddings."""
    if index is None or not index.dense_ready():
        return []
    sel = getattr(index, "_sel", None) or ToolSelector(index)
    index._sel = sel
    return sel.rank(clause)


def build_edit(doc, clause, index, notes, llm=None, stages=()):
    rank = rank_tools(clause, index)
    if not rank:
        notes.append(
            "no embedding model: cannot rank tools (build the index with dense enabled, or pass llm=)"
        )
        return Edit(
            "clarify",
            clause,
            confidence=0.0,
            needs_clarification="I cannot interpret the request without the embedding model.",
        )
    cand = []
    for tool, sc in rank[:5]:
        if tool == "clarify":
            cand.append((tool, sc, [], [], [], [], {}))
            continue
        tnotes, info = [], {}
        targets, preserve = route_targets(doc, clause, tool, index, tnotes, info)
        sites = sites_for(doc, tool, targets)
        adj = sc
        if TOOLS[tool].level == "node" and targets and any(t.nodes for t in targets) and not sites:
            adj *= GATE  # the tool cannot act on the nodes the prompt is about
        cand.append((tool, adj, targets, sites, preserve, tnotes, info))
    cand.sort(key=lambda c: -c[1])
    best, second = cand[0], cand[1]
    s1, s2 = best[1], second[1]
    if best[0] == "clarify":
        return Edit(
            "clarify",
            clause,
            confidence=round(min(1.0, s1), 2),
            alternatives=[(c[0], round(c[1], 2)) for c in cand[:3]],
            needs_clarification="I could not tell what kind of change you want.",
        )
    tool, _, targets, sites, preserve, tnotes, info = best
    notes.extend(n for n in tnotes if n not in notes)
    if llm is not None and "filter" in stages:
        n0 = len(targets)
        targets = llm_filter(doc, clause, tool, index, targets, llm, notes)
        if len(targets) != n0 or True:
            tset = {t.sent_idx for t in targets}
            preserve = (
                [i for i in range(len(doc.sentences)) if i not in tset]
                if tool != "reorder_sentences"
                else []
            )
            sites = sites_for(doc, tool, targets)
    grounding = (
        "strong"
        if any(
            r.startswith(
                ("name", "number", "concept", "entity", "frame", "position", "quote", "p=")
            )
            for t in targets
            for r in t.reasons
        )
        else ("weak" if targets else "none")
    )
    e = Edit(
        tool,
        clause,
        targets,
        sites,
        [(c[0], round(c[1], 2)) for c in cand[1:4]],
        preserve,
        round(min(1.0, s1), 2),  # the calibrated probability of the tool (cli/calibrate.py)
        grounded=info.get("grounded", []),
        novel=info.get("novel", []),
        grounding=grounding,
    )
    if TOOLS[tool].level == "node" and targets and any(t.nodes for t in targets) and not sites:
        e.notes.append(
            f"{tool} cannot act on the matched nodes ({', '.join(doc.sentences[t.sent_idx].nodes[v] for t in targets for v in t.nodes[:2])}); see alternatives"
        )
    if not targets and tool not in ("clarify",):
        e.needs_clarification = (
            "Nothing in the document matches this request; which part do you mean?"
        )
    return e


def route(doc, prompt, llm=None, index=None, stages=("tool",)):
    """llm: optional callable str -> str (a light local model). stages: "filter" (yes/no per
    retrieved sentence) and/or "tool" (choice among the top tools when the classifier is unsure).
    Both are OFF by default in the CLI: measured worse than retrieval + classifier alone (README).
    Without llm nothing external is called.
    """
    index = index if index is not None else getattr(doc, "_index", None)
    if index is None:
        index = doc._index = GraphIndex([doc], dense=None)
    plan = EditPlan(prompt, doc.doc_id)
    clauses = split_clauses(prompt)
    if len(clauses) > 1:
        plan.notes.append(f"split into {len(clauses)} requests")
    for cl in clauses:
        plan.edits.append(build_edit(doc, cl, index, plan.notes, llm, stages))
    if (
        llm is None
        or "tool" not in stages
        or not plan.edits
        or min(e.confidence for e in plan.edits) >= LLM_BELOW
    ):
        return plan
    try:
        return _refine_with_llm(doc, prompt, plan, llm, index)
    except Exception as e:  # invalid answer: never trust it, keep the deterministic plan
        plan.notes.append(f"llm answer rejected ({type(e).__name__}: {e}); semantic plan kept")
        return plan


# ---------------------------------------------------------------- optional LLM layer: sentence
# filter (very light model)
# candidate pool for the filter: everything scoring at least this fraction of the best (the filter
# can only REMOVE, so the pool is wider than the plain cutoff)
POOL_RATIO = 0.35
POOL_MAX = 8
FILTER_TOOLS = (
    "best",
    "best_or_doc",
    # tools whose targets are chosen by ranking; tools that take EVERY mention (rename, number) are
    # exact and not filtered
)
FILTER_PROMPT = """A user asked to edit a text. Decide if THIS sentence has to change.

Kind of edit: {summary}
Request: {prompt}
Sentence: {sentence}

Does this request require changing this sentence? Answer only yes or no."""


def llm_filter(doc, clause, tool, index, targets, llm, notes):
    """Ask a very light model, one closed yes/no question per candidate sentence, which of the
    retrieved sentences the request really affects.
    Pool = the wider candidate list (retrieval already ranked it); the model can only remove; if it
    says no to everything its answer is ignored.
    """
    spec = TOOLS[tool]
    if spec.select not in FILTER_TOOLS or any(
        r.startswith(("position", "whole-document")) for t in targets for r in t.reasons
    ):
        return targets
    pool = score_sentences(doc, clause, tool, index, None, ratio=POOL_RATIO)
    cand = [i for i, _ in sorted(pool.items(), key=lambda kv: -kv[1][0])[:POOL_MAX]]
    if len(cand) < 2:
        return targets
    kept = []
    for i in cand:
        ans = (
            llm(
                FILTER_PROMPT.format(
                    summary=spec.summary, prompt=clause, sentence=doc.sentences[i].text[:300]
                )
            )
            .strip()
            .lower()
        )
        if ans.startswith("yes"):
            kept.append(i)
    if not kept:
        notes.append("llm filter said no to every candidate: ignored")
        return targets
    by = {t.sent_idx: t for t in targets}
    out = []
    for i in kept:
        sc, why, nodes = pool[i]
        t = by.get(i) or Target(i, "direct", why, nodes, sc)
        out.append(t)
    out += [t for t in targets if t.role != "direct"]  # linked / anchor targets are not touched
    notes.append(f"llm filter: kept {len(kept)} of {len(cand)} candidates")
    return sorted(out, key=lambda t: t.sent_idx)


# ---------------------------------------------------------------- optional LLM layer: tool choice
PROMPT_FILE = Path(__file__).resolve().parents[1] / "prompts" / "router.md"
LINE_RE = re.compile(r"^\s*([a-z_]+)\s*\|\s*([\d,\s]*)\|?\s*(.*)$")


def build_llm_prompt(doc, prompt, idx, candidates):
    """Short prompt for a small model: ~4 candidate tools with one line each, a few sentences, a
    line format."""
    tools = "\n".join(f"{n}: {TOOLS[n].summary}" for n in candidates)
    sents = "\n".join(f"[{i}] {doc.sentences[i].text[:160]}" for i in idx)
    return (
        PROMPT_FILE.read_text()
        .replace("{{TOOLS}}", tools)
        .replace("{{SENTENCES}}", sents)
        .replace("{{PROMPT}}", prompt)
    )


def parse_llm_lines(raw, n):
    """'tool | 3,5 | part of the request' per line -> [(tool, [idx], request)]; raises if nothing
    valid."""
    out = []
    for line in raw.splitlines():
        m = LINE_RE.match(line)
        if m and m.group(1) in TOOLS:
            out.append(
                (
                    m.group(1),
                    [int(x) for x in re.findall(r"\d+", m.group(2)) if int(x) < n],
                    m.group(3).strip(),
                )
            )
    if not out:
        raise ValueError("no valid 'tool | sentences | request' line")
    return out


def _refine_with_llm(doc, prompt, plan, llm, index):
    idx = sorted({t.sent_idx for e in plan.edits for t in e.targets[:8]})[:8]
    cands = []
    for e in plan.edits:
        for a in [e.tool] + [x[0] for x in e.alternatives]:
            if a not in cands and a != "clarify":
                cands.append(a)
    items = parse_llm_lines(
        llm(build_llm_prompt(doc, prompt, idx, cands[:4] + ["clarify"])), len(doc.sentences)
    )
    out = EditPlan(prompt, doc.doc_id, source="llm+semantic", notes=plan.notes)
    for tool, sent, req in items:
        req = req or prompt
        targets, preserve = route_targets(doc, req, tool, index, out.notes)
        for i in sent:
            if i not in {t.sent_idx for t in targets}:
                targets.append(Target(i, "direct", ["llm"], [], 1.0))
        targets.sort(key=lambda t: t.sent_idx)
        tset = {t.sent_idx for t in targets}
        out.edits.append(
            Edit(
                tool,
                req,
                targets,
                sites_for(doc, tool, targets),
                [],
                [i for i in range(len(doc.sentences)) if i not in tset],
                0.5,
            )
        )
    return out
