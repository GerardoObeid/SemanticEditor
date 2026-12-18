"""Rule audit of v2 document-level annotations: what a program can find, for the revision pass.

    venv/bin/python dataset/code/v2/doc_audit.py WORKDIR DOC ...   # writes WORKDIR/audit/<doc>.json

Each finding is a candidate, not a verdict: the reviser fixes it or keeps the annotation with a
reason. The checks follow DOC_REVIEW_SHEET.md and the error types the first run's checker found.
  T-GOV     a subordinate event (it has an event above it in its sentence graph) is not linked to
            that governing event (sheet 1: anchors). Kept only with an order word or tense reason.
  T-MAIN    the main event of sentence n is anchored in a sentence before n-1, and sentence n has no
            time expression (:temporal/:time node or a year in the text).
  M-NEW     a conceiver link the extended attribution list (doc_prepare v1.2) now makes; check that
            the event really is what that conceiver says/finds/holds (non-factive).
  M-QUOTE   a sentence that opens with a quotation mark and has no speech event, after a sentence
            whose speaker is known: the quote may continue that speaker.
  C-PRON    a 3rd-person pronoun node in no chain.
  C-ADDR    1st/2nd-person nodes of several sentences that are not all in one chain.
  C-NAME    a same-name group whose nodes are not all in one chain.
  C-DEF     a common-noun entity concept repeated in later sentences with no chain (definite
            description candidates: the later mention has the/this/its...; at most 8 per document).
  E-GEN     a same_event chain with a habitual, hypothetical or negated member.
  R-CUE     a sentence starting with a cue (cue_sentences) with no cross-sentence relation.
"""

import json
import os
import re
import sys
from pathlib import Path

os.environ["SEMPROJ_DOC_SOURCE"] = "v2"
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "doclevel"))
sys.path.insert(0, str(HERE.parent / "gate"))
import penman  # noqa: E402
from penman.models.noop import model as NOOP  # noqa: E402
import doc_view as V  # noqa: E402
from check import is_event  # noqa: E402

GENERIC = {"thing", "person", "name", "and", "or", "date-entity", "temporal-quantity", "monetary-quantity",
           "percentage-entity", "ordinal-entity", "time", "way", "one", "other", "this", "that", "it", "all"}


def sent(v):
    return int(re.match(r"s(\d+)", v).group(1))


def graph_info(graph):
    g = penman.decode(graph, model=NOOP)
    inst = {v: c for v, _, c in g.instances()}
    att = {}
    for s, r, t in g.attributes():
        att.setdefault(s, {})[r] = t
    gov = {}
    tree = penman.parse(graph)

    def walk(node, above):
        v, br = node
        if is_event(inst.get(v)):
            gov[v] = above
            above = v
        for r, t in br:
            if isinstance(t, tuple):
                walk(t, above)

    walk(tree.node, None)
    has_time = any(r in (":temporal", ":time") for _, r, _ in g.edges())
    return inst, att, gov, has_time


def audit(W, doc):
    pk = json.loads((W / "packets" / f"{doc}.json").read_text())
    ann = json.loads((W / "assembled" / f"{doc}.json").read_text())["annotation"]
    old = json.loads((W / "annotate" / f"{doc}.json").read_text())
    S = V.load_doc(doc)
    text = {n: t for n, t, _ in S}
    inst, att, gov, timed = {}, {}, {}, {}
    for n, t, g in S:
        i, a, gv, ht = graph_info(g)
        inst.update(i), att.update(a), gov.update(gv)
        timed[n] = ht or bool(re.search(r"\b(1[5-9]|20)\d\d\b", t))
    out = []
    link = {t["event"]: t for t in ann["temporal"]}
    for e, t in link.items():
        g = gov.get(e)
        if g and t["other"] != g:
            out.append({"code": "T-GOV", "item": t, "governor": g, "concepts": [inst.get(e), inst.get(t["other"]), inst.get(g)]})
        if not g and sent(e) > 1 and sent(t["other"]) < sent(e) - 1 and not timed[sent(e)]:
            out.append({"code": "T-MAIN", "item": t, "concepts": [inst.get(e), inst.get(t["other"])]})
    corrected = {c["event"] for c in old.get("conceivers", [])}
    for c in pk["conceiver_candidates"]:
        if c["event"] not in corrected and not re.match(
                r"(say|tell|state|report|claim|announce|add|reply|explain|write|ask|insist|argue|warn|think|believe|"
                r"know|suspect|doubt|feel|consider|assume|guess|suppose|realize|hope|want|wish|fear|expect|predict|"
                r"suggest|allege|confirm|deny|admit|promise)-", inst.get(c["speech_event"], "")):
            out.append({"code": "M-NEW", "item": c, "concepts": [inst.get(c["event"]), inst.get(c["speech_event"])]})
    speaker = {}
    for c in pk["conceiver_candidates"]:
        speaker.setdefault(sent(c["event"]), c["conceiver"])
    for n, t, g in S:
        has_speech = any(sent(c["event"]) == n for c in pk["conceiver_candidates"])
        if n > 1 and re.match(r"^\s*[\"“']", t) and not has_speech and speaker.get(n - 1):
            out.append({"code": "M-QUOTE", "sentence": n, "previous_speaker": speaker[n - 1]})
    chained = {v for ch in ann["coref"] for v in ch}
    chain_of = {v: i for i, ch in enumerate(ann["coref"]) for v in ch}
    pers = {}
    for v, a in att.items():
        p = a.get(":refer-person")
        if p == "3rd" and v not in chained and sent(v) > 1:
            out.append({"code": "C-PRON", "node": v, "concept": inst.get(v)})
        if p in ("1st", "2nd"):
            pers.setdefault((p, a.get(":refer-number")), []).append(v)
    for k, vs in pers.items():
        if len({sent(v) for v in vs}) > 1 and len({chain_of.get(v, -1 - i) for i, v in enumerate(vs)}) > 1:
            out.append({"code": "C-ADDR", "person": k, "nodes": vs,
                        "not_in_main_chain": [v for v in vs if v not in chained]})
    for grp in pk["same_name_groups"]:
        if len({chain_of.get(v, -1 - i) for i, v in enumerate(grp)}) > 1:
            out.append({"code": "C-NAME", "nodes": grp, "concept": inst.get(grp[0])})
    seen, defs = {}, []
    names = {v for grp in pk["same_name_groups"] for v in grp}
    for v in sorted(inst, key=sent):
        c = inst[v]
        if not isinstance(c, str) or is_event(c) or c in GENERIC or v in att and ":refer-person" in att[v] or v in names:
            continue
        lemma = c.split("-")[0].replace("_", " ")
        det = re.search(rf"\b(the|this|that|these|those|its|their|his|her)\s+(\w+\s+)?{re.escape(lemma)}",
                        text[sent(v)], re.I)
        if det and c in seen and sent(v) > sent(seen[c]) and v not in chained and seen[c] not in chained:
            defs.append({"code": "C-DEF", "nodes": [seen[c], v], "concept": c})
        seen.setdefault(c, v)
    out += defs[:8]
    for ch in ann["same_event"]:
        odd = [v for v in ch if att.get(v, {}).get(":aspect") == "habitual"
               or str(att.get(v, {}).get(":modal-strength", "")).startswith(("neutral", "partial"))
               or str(att.get(v, {}).get(":modal-strength", "")).endswith("negative")]
        if odd:
            out.append({"code": "E-GEN", "chain": ch, "odd": odd})
    with_rel = {sent(r["from"]) for r in ann["relations"]} | {sent(r["to"]) for r in ann["relations"]}
    for c in pk["cue_sentences"]:
        if c["sentence"] not in with_rel:
            out.append({"code": "R-CUE", "sentence": c["sentence"], "cue": c["cue"], "text": text[c["sentence"]][:120]})
    (W / "audit").mkdir(exist_ok=True)
    (W / "audit" / f"{doc}.json").write_text(json.dumps({"doc_id": doc, "findings": out}, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    import collections
    W = Path(sys.argv[1])
    tot = collections.Counter()
    for d in sys.argv[2:]:
        tot.update(f["code"] for f in audit(W, d))
    print(dict(tot), sum(tot.values()))
