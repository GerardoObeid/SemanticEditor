"""Document-level annotation of whole documents with an LLM (whole-document mode, DL9). Dry run by
default (shows the prompt size).
    export GEMINI_API_KEY=...                       # never written to disk
    venv/bin/python -B dataset/code/doclevel/annotate_doc.py --docs d0148,d0017 [--live] [--model gemini-3.5-flash-lite]
Writes data/v1/doclevel/<doc>.json: the annotation, the validator's problems and the mode ("whole").
Silver: never gold (DL5).
"""

import argparse, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(DG / "code/improve"))
import doc_view as V, validate_doc as VD

SYSTEM = """You annotate the DOCUMENT LEVEL of a text whose sentence graphs are already written. You get the sentences and, for each, its nodes (variable, concept, EVENT or ENTITY, main arguments). Variables are unique in the whole document. Return ONLY JSON; use only the variables shown. A link must be supported by the text; when in doubt, write no link.

Write these parts:
1. "temporal": every EVENT except one (the root: the first main event of the document) has exactly ONE link {"event": X, "rel": R, "other": Y} to another event of the document, R in before|after|overlap|contained (X happens before / after / during the same time as / inside the time of Y). The links form ONE tree rooted at the root event. A link to an event that is not realised (negated, hypothetical, wanted) is still written. There is NO document-creation-time node.
2. "modal": every EVENT has exactly ONE link {"source": S, "strength": T, "event": X}. S is "author", or an event that introduces another speaker or believer (say, think, claim, believe, want...) when X belongs to what that person says or holds. T is one of full-affirmative, partial-affirmative, neutral-affirmative, full-negative, partial-negative, neutral-negative. A negated event is full-negative (partial- or neutral-negative if a modal word says so). The links form a tree rooted at author.
3. "coref": chains of ENTITY variables (never events) from at least two DIFFERENT sentences that denote the same entity: a repeated name, a pronoun and its antecedent, a definite description and its antecedent. A variable is in at most one chain. Generic or merely similar entities are not chained. Do not annotate parts, members or sets that are only mentioned indirectly.
4. "same_event": chains of nodes from at least two DIFFERENT sentences that refer to the same event: an event node, a nominalisation of it ("the crash"), or a pronoun or demonstrative that stands for the event or a whole earlier sentence ("this", "that"). The EARLIEST node must be an EVENT. A variable is not in both a coref chain and a same_event chain.
5. "relations": links between events of DIFFERENT sentences {"rel": R, "from": X, "to": Y, "cue": "<exact words of the text>"}, R in cause|condition|contrast. cause: X is the effect and Y its cause. condition: X holds only if Y does. contrast: X and Y are opposed, written once, from the later event to the earlier. Only when the text has an explicit cue across the sentence boundary (so, therefore, because of this, as a result, otherwise, however, but at the start of a sentence) or a predicate that states the relation (cause, lead to, result in). A relation known only from world knowledge is NOT linked.
6. "notes": short list of doubtful cases (strings), may be empty.

Output exactly: {"temporal": [...], "modal": [...], "coref": [[...]], "same_event": [[...]], "relations": [...], "notes": [...]}"""

ap = argparse.ArgumentParser()
ap.add_argument("--docs", required=True)
ap.add_argument(
    "--out-dir",
    default="",
    help="write here instead of data/v1/doclevel (a repair reads the files already there)",
)
ap.add_argument("--live", action="store_true")
ap.add_argument("--provider", default="gemini")
ap.add_argument("--model", default="gemini-3.5-flash-lite")
ap.add_argument("--max-calls", type=int, default=10)
ap.add_argument(
    "--repair",
    action="store_true",
    help="second pass: send each annotation with the validator problems and the exact list of events that miss a link",
)
A = ap.parse_args()
docs = A.docs.split(",")
OUT = Path(A.out_dir) if A.out_dir else DG / "data/v1/doclevel"
OUT.mkdir(parents=True, exist_ok=True)
views = {d: V.view(d) for d in docs}
for d in docs:
    print(
        f"{d}: {len(views[d])} chars of view, about {len(views[d]) // 4 + len(SYSTEM) // 4} prompt tokens"
    )
if not A.live:
    sys.exit("dry run (add --live; GEMINI_API_KEY must be exported)")
if len(docs) > A.max_calls:
    sys.exit(f"{len(docs)} documents > --max-calls {A.max_calls}")
from llm_providers import make_chat

if A.provider == "glm" and A.model.startswith("gemini"):
    A.model = "glm-5.3-flash"  # the default model name is Gemini's
chat = make_chat(A.provider, A.model)


def missing(d, ann):
    ev = {v for n, t, g in V.load_doc(d) for v, c, e, nm, a, at in V.nodes_of(g) if e}
    tl = {l.get("event") for l in ann.get("temporal", [])}
    ml = {l.get("event") for l in ann.get("modal", [])}
    return sorted(ev - tl), sorted(ev - ml), len(ev)


for d in docs:
    f = OUT / f"{d}.json"
    if A.repair:
        if not f.exists():
            continue
        old = json.load(open(f))
        if not old["problems"]:
            print(d, "no problems, kept")
            continue
        nt, nm, nev = missing(d, old["annotation"])
        msg = (
            f"Document {d}.\n\n{views[d]}\n\nYour previous annotation is below. It has validator problems; return the COMPLETE corrected annotation (same JSON format).\n"
            f'The document has {nev} EVENT nodes: you must write exactly {nev - 1} temporal links (one per event except one root) and exactly {nev} modal links (one per event, strength only from full-affirmative, partial-affirmative, neutral-affirmative, full-negative, partial-negative, neutral-negative; "author" is only a SOURCE).\n'
            f"Events still without a temporal link: {nt}\nEvents without a modal link: {nm}\nProblems:\n"
            + "\n".join(old["problems"][:25])
            + "\nChains must contain nodes of at least two different sentences. Previous annotation:\n"
            + json.dumps(old["annotation"], ensure_ascii=False)
        )
    else:
        if f.exists():
            print(d, "exists, skipped")
            continue
        msg = f"Document {d}.\n\n{views[d]}"
    try:
        raw = chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": msg}])
    except RuntimeError as e:
        print(d, "call failed, skipped:", e, flush=True)
        continue
    try:
        ann = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
    except Exception as e:
        f.with_suffix(".raw.txt").write_text(raw)
        print(d, "invalid JSON", e)
        continue
    probs = VD.validate(d, ann)
    if A.repair and len(probs) >= len(old["problems"]):
        print(d, "repair did not help:", len(old["problems"]), "->", len(probs))
        continue
    json.dump(
        {
            "doc_id": d,
            "mode": "whole",
            "model": A.model,
            "annotation": ann,
            "problems": probs,
            "silver": True,
            "repaired": bool(A.repair),
        },
        open(f, "w"),
        indent=1,
    )
    print(
        d,
        "links temporal",
        len(ann.get("temporal", [])),
        "modal",
        len(ann.get("modal", [])),
        "coref",
        len(ann.get("coref", [])),
        "| problems:",
        len(probs),
        flush=True,
    )
print("tokens", chat.tok)
