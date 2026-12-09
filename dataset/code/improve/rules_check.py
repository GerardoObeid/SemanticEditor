"""Program detectors for the rule violations that the review of 2026-11-25 found most often
(guidelines/REVIEW_RUBRICS.md). flags(text, graph) -> list of 'code: detail'. They are FLAGS for a
reviewer or a judge,
not proof (a few can be legitimate); the gate (build_ours_gold.gate) stays the structure contract.
Import faiss before torch is not needed here (no torch).
"""

import collections, json, re
from pathlib import Path
import penman

ROOT = Path(__file__).resolve().parents[3]
_BYLEMMA = collections.defaultdict(list)
for _l in open(ROOT / "propbank/data/frames.jsonl"):
    _r = json.loads(_l)
    _BYLEMMA[_r["lemma"]].append(_r["frame_id"])
HEADING = re.compile(
    r"^\s*(Step\s*\d+|Conclusion|Introduction|Tip|Tips|Note|Summary|Overview)\s*:", re.I
)
INIT_DISC = re.compile(
    r"^\s*[\"'“]?\s*(But|However|Yet|Still|Well|So|And so|Moreover|Furthermore|Therefore|Meanwhile)\b[ ,]",
    re.I,
)
MODAL_NODES = {
    "possible-01",
    "obligate-01",
    "permit-01",
    "probable-01",
    "likely-01",
    "may-00",
    "can-00",
    "should-00",
    "must-00",
    "possible-00",
}
HEDGES = {"just", "possibly", "probably", "perhaps", "simply", "merely", "even", "potentially"}


def flags(text, graph):
    out = []
    try:
        g = penman.decode(graph)
    except Exception:
        return ["decode_error"]
    inst = {t[0]: t[2] for t in g.triples if t[1] == ":instance"}
    edges = [(s, r, t) for s, r, t in g.triples if r != ":instance"]
    root = g.top
    if HEADING.match(text):
        out.append("heading_in_text: heading words must not be annotated (S1)")
    cons = [c for c in inst.values()]
    if (
        "contrast-91" in cons
        and INIT_DISC.match(text)
        and inst.get(root) == "contrast-91"
        and sum(1 for s, r, t in edges if s == root and r in (":ARG1", ":ARG2")) < 2
    ):
        out.append(
            "initial_discourse_wrapper: a sentence-initial discourse marker gets no contrast-91 wrapper (R13)"
        )
    if "contrast-91" in cons and "but-91" not in cons and re.search(r"\bbut\b", text):
        out.append("but_as_contrast: `but` is but-91; contrast-91 is for while/whereas (R14)")
    for c in cons:
        if c in MODAL_NODES:
            out.append(f"modal_node: {c} (modals are not nodes, R13/X5)")
        if c in HEDGES:
            out.append(f"hedge_node: {c} (hedge/focus adverbs are not nodes, X5)")
        if re.fullmatch(r"\d{4}", str(c)):
            out.append(f"bare_year: {c} must be inside date-entity :year (C27)")
        if c == "couple":
            out.append("couple_node: `a couple` = 2 (C30)")
        if c == "amr-unknown":
            out.append("amr_unknown: use umr-unknown")
        m = re.fullmatch(r"(.+)-00", str(c))
        if m:
            w = m.group(1)
            if re.search(r"(ing|ed|s)$", w) and (
                w[:-3] in _BYLEMMA
                or w[:-2] in _BYLEMMA
                or w[:-1] in _BYLEMMA
                or w[:-3] + "e" in _BYLEMMA
            ):
                out.append(
                    f"inflected_lemma00: {c} (use the lemma; an inflected form is not a concept)"
                )
            elif w in _BYLEMMA:
                out.append(
                    f"lemma00_with_sense: {c} but PropBank has {', '.join(sorted(_BYLEMMA[w])[:6])} (C11)"
                )
    perparent = collections.Counter((s, r) for s, r, t in edges if re.fullmatch(r":ARG\d", r))
    for (s, r), n in perparent.items():
        if n > 1:
            out.append(f"duplicate_role: {inst.get(s, s)} has {n} x {r} (R1)")
    ar = {(s, r, t) for s, r, t in edges}
    for s, r, t in edges:
        m = re.fullmatch(r":(ARG\d)-of", r)
        if m and (t, ":" + m.group(1), s) not in ar:
            for s2, r2, t2 in edges:
                if s2 == t and t2 == s and re.fullmatch(r":ARG\d", r2) and t2 != s2:
                    out.append(
                        f"self_loop: {inst.get(s, s)} {r} {inst.get(t, t)} and {inst.get(t, t)} {r2} {inst.get(s, s)} (choose one direction)"
                    )
                    break
    named = {s for s, r, t in edges if r == ":name"}
    for s, r, t in edges:
        if r == ":refer-number" and s in named:
            out.append(
                f"refer_number_on_name: {inst.get(s, s)} (names carry no :refer-number, A10)"
            )
    for s, r, t in edges:
        if r == ":mode" and t == "imperative":
            c = inst.get(s, "")
            parents = [(p, pr) for p, pr, ch in edges if ch == s]
            if c in ("and", "or", "contrast-91", "but-91") or any(
                pr in (":purpose", ":manner", ":temporal", ":condition", ":cause", ":concession")
                for p, pr in parents
            ):
                out.append(
                    f"imperative_misplaced: :mode imperative on {c} (only the main imperative event, A7)"
                )
    return out


if __name__ == "__main__":
    import sys

    rows = [json.loads(l) for l in open(sys.argv[1])]
    cnt = collections.Counter()
    n = 0
    for r in rows:
        f = flags(r["text"], r["graph"])
        n += bool(f)
        cnt.update(x.split(":")[0] for x in f)
    print(f"{n}/{len(rows)} sentences flagged")
    print(cnt.most_common())
