"""Consult Gemini on the sentences where GLM and Gemini both flagged the same node in the final
audit and nothing was applied yet.
Gemini proposes the corrected graph (it may add a missing participant); the rules check it (gate, no
duplicate :ARGn, modal not lost, Smatch to the current graph >= 0.70);
GLM then confirms or rejects the BEFORE/AFTER. Output data/v1/fix/consult.jsonl (the data is not
changed here).
    GEMINI_API_KEY in the shell, EURECOM_LLM_KEY from .env.    venv/bin/python -B dataset/code/improve/consult_findings.py [--live]
"""

import json, os, re, sys, collections, difflib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
ROOT = DG.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(DG / "code/gate"))
for line in (ROOT / ".env").read_text().splitlines():
    k, _, v = line.partition("=")
    if k.strip() in ("EURECOM_LLM_KEY", "EURECOM_LLM_URL") and not os.environ.get(k.strip()):
        os.environ[k.strip()] = v.strip().strip('"').strip("'")
import check, penman, repair_loop as R, build_ours_gold as B

A = DG / "data/v1/audit"
FIX = DG / "data/v1/fix"


def load(f):
    out = {}
    for l in open(f):
        r = json.loads(l)
        for x in r.get("findings") or []:
            out.setdefault((x.get("sent_id"), x.get("node")), []).append(x)
    return out


G, M = {}, {}
for s in ("new20", "new40", "old40"):
    G.update(load(A / f"findings_{s}_final.jsonl"))
    M.update(load(A / f"findings_{s}_gemini_final.jsonl"))
applied = set(json.load(open(FIX / "applied_findings.json")))
by = collections.defaultdict(list)
for k in sorted(set(G) & set(M)):
    if k[0] not in applied:
        by[k[0]].append((k[1], G[k][0].get("problem"), M[k][0].get("problem")))
rows = {}
for f, k in [
    ("data/v1/new20/final_phase1.jsonl", "sent_id"),
    ("data/v1/new40/final_phase2.jsonl", "sent_id"),
] + [(f"data/v1/old40/{s}.jsonl", "uid") for s in ("train", "dev", "ours_test")]:
    for l in open(DG / f):
        r = json.loads(l)
        rows[r[k]] = r
print(len(by), "sentences with open agreed findings;", sum(len(v) for v in by.values()), "findings")
if "--live" not in sys.argv:
    sys.exit("dry run (add --live)")
SYS = (
    'You correct UMR sentence graphs (PENMAN). Return ONLY JSON {"graph": "<the full corrected graph>", "note": "<what you changed, one sentence>"}. Fix ONLY the listed problems and change as little as possible: keep every other variable, name, :aspect, :modal-strength, :mode, :polarity. '
    "You may add a missing participant or clause if the sentence clearly has it (new variables must be unique), but never invent content that is not in the sentence. Conventions: PropBank frames with numbered roles that exist for that sense; non-core relations (:goal :source :path :place :temporal :manner :extent :purpose :cause :companion :topic :affectee :mod :poss :part); "
    "events need :aspect (performance, activity, state, habitual, endeavor, process) and :modal-strength; modal values: will/certainly full-affirmative, must/should/probably partial-affirmative, may/might/can/could/maybe neutral-affirmative; negation makes it full-negative (or partial/neutral-negative) and puts :polarity - on the negated node; "
    'names are one :opN per word as written in the text; never use the same :ARGn twice on a node; no umr-unknown; no bare person/thing node without any child. If the problem is not real or you cannot fix it safely, return {"graph": null, "note": "why"}.'
)
from llm_providers import Gemini

gem = Gemini("gemini-3.5-flash-lite")
from openai import OpenAI

glm = OpenAI(
    base_url=os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1"),
    api_key=os.environ["EURECOM_LLM_KEY"],
    timeout=150,
    max_retries=1,
)


def js(out):
    m = re.search(r"\{.*\}", out, re.S)
    return json.loads(m.group(0)) if m else {}


nodes = lambda g: len(re.findall(r"\((\w+) /", g))
modal = lambda g: g.count(":modal-strength")
dup = lambda g: {
    k
    for k, v in collections.Counter(
        (a, r) for a, r, t in penman.decode(g).triples if re.fullmatch(r":ARG\d", r)
    ).items()
    if v > 1
}
res = []
for sid, fl in by.items():
    r = rows[sid]
    probs = "\n".join(f"- node {n}: {p1} || {p2}" for n, p1, p2 in fl)
    try:
        ans = js(
            gem(
                [
                    {"role": "system", "content": SYS},
                    {
                        "role": "user",
                        "content": f"Sentence: {r['text']}\nProblems both reviewers found:\n{probs}\nCurrent graph:\n{r['graph']}",
                    },
                ]
            )
        )
    except Exception as e:
        ans = {}
    raw = ans.get("graph")
    status, new = "no_answer", None
    if raw is None and ans:
        status = "gemini_declined"
    elif raw:
        try:
            c = R.normalise(raw, r["text"], sid)
            p = B.gate(c, r["text"])
            if p:
                status = f"gate {p[:2]}"
            elif dup(c) - dup(r["graph"]):
                status = "duplicate ARGn"
            elif (
                modal(c) < modal(r["graph"])
                and "modal" not in probs.lower()
                and "polarity" not in probs.lower()
            ):
                status = "modal lost"
            elif R.flat(c) == R.flat(r["graph"]):
                status = "no change"
            else:
                try:
                    sm = R.f1([(c, r["graph"])])[0]
                except Exception:
                    sm = None
                status, new = ("too different" if (sm is not None and sm < 0.70) else "proposed"), c
                if status != "proposed":
                    new = None
        except Exception as e:
            status = "unparsable"
    verdict = None
    if new:
        diff = "\n".join(
            d[:140]
            for d in difflib.unified_diff(
                [s.strip() for s in r["graph"].split("\n")],
                [s.strip() for s in new.split("\n")],
                lineterm="",
                n=1,
            )
            if d[:3] not in ("---", "+++")
        )[:3500]
        try:
            v = js(
                glm.chat.completions.create(
                    model="glm-5.3-flash",
                    messages=[
                        {
                            "role": "system",
                            "content": 'You check a correction of a UMR sentence graph. Answer JSON {"ok": true|false, "reason": "<one sentence>"}. ok=true only if the AFTER fixes the problem correctly for the sentence, loses nothing and changes nothing else wrongly.',
                        },
                        {
                            "role": "user",
                            "content": f"Sentence: {r['text']}\nProblems: {probs}\nChange (- before, + after):\n{diff}",
                        },
                    ],
                    temperature=0,
                    max_tokens=1500,
                    extra_body={"reasoning_effort": "low"},
                )
                .choices[0]
                .message.content
                or ""
            )
            verdict = v
        except Exception:
            verdict = None
    res.append(
        {
            "sent_id": sid,
            "status": status,
            "note": ans.get("note"),
            "glm": verdict,
            "graph": new,
            "problems": [(n, p1) for n, p1, p2 in fl],
        }
    )
    print(sid, status, "| GLM:", (verdict or {}).get("ok"), flush=True)
open(FIX / "consult.jsonl", "w").write(
    "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res)
)
print(collections.Counter((x["status"], (x["glm"] or {}).get("ok")) for x in res), gem.tok)
