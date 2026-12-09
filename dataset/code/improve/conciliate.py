"""Two independent models (GLM and Gemini) each propose the corrected graph for every sentence that
still fails the gate; a fix is ACCEPTED only when BOTH
pass the acceptance rules (gate, no node dropped, no :ARGn used twice, modal not lost, Smatch to the
current graph >= 0.80) AND agree with each other (Smatch >= 0.90).
Otherwise the sentence stays open with both proposals written down. Output:
data/v1/fix/conciliation.jsonl. The data is not changed here (apply_conciliation does it).
    GEMINI_API_KEY in the shell, EURECOM_LLM_KEY from .env.   venv/bin/python -B dataset/code/improve/conciliate.py [--live]
"""

import json, os, re, sys, glob, time, collections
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
import check, penman, frame_hints as FH, repair_loop as R, build_ours_gold as B

OUT = DG / "data/v1/fix/conciliation.jsonl"
SYS = (
    'You correct UMR sentence graphs (PENMAN). Return ONLY JSON {"graph": "<the full corrected graph>"}. Change as little as possible: keep every variable, name, :aspect, :modal-strength, :mode, :polarity and every participant. '
    "Fix only the listed gate failures: a numbered role the frame does not define -> rename it to the right number, or move the participant to the best non-core relation (:goal destination, :source, :path route, :place location, :temporal, :manner how, :extent degree/amount, :purpose, :cause, :companion, :instrument, :affectee beneficiary, :topic about, :mod last resort), or change the sense only if another sense of the lemma clearly fits; "
    "never use the same :ARGn twice on a node; an event node needs :aspect (performance, activity, state, habitual, endeavor, process) and :modal-strength full-affirmative; a name node has only :opN children; "
    "a bare `person`/`thing` node without any children is not allowed (drop it); never write umr-unknown; valid modal values: full-affirmative, partial-affirmative, neutral-affirmative, full-negative, partial-negative, neutral-negative."
)
rows = {}
for f, k in [
    ("data/v1/new20/final_phase1.jsonl", "sent_id"),
    ("data/v1/new40/final_phase2.jsonl", "sent_id"),
] + [(f"data/v1/old40/{s}.jsonl", "uid") for s in ("train", "dev", "ours_test")]:
    for l in open(DG / f):
        r = json.loads(l)
        rows[r[k]] = r
fail = {s: check.check(r["graph"]) for s, r in rows.items() if check.check(r["graph"])}
print(len(fail), "failing sentences")
if "--live" not in sys.argv:
    sys.exit("dry run (add --live)")


def prompt(sid):
    r = rows[sid]
    fr = {
        m.group(1)
        for i in fail[sid]
        for m in [re.match(r"role_not_in_frame:([a-z0-9_-]+-\d\d)", i)]
        if m
    }
    desc = "\n".join(
        " | ".join(FH.hints(f"(a / {f})")[:2]).replace("\n", " ")[:500] for f in sorted(fr)
    )
    return f"Sentence: {r['text']}\nGate failures: {fail[sid]}\nFrame descriptions:\n{desc or '(none)'}\nCurrent graph:\n{r['graph']}"


from llm_providers import Gemini

gem = Gemini("gemini-3.5-flash-lite")
from openai import OpenAI

glm = OpenAI(
    base_url=os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1"),
    api_key=os.environ["EURECOM_LLM_KEY"],
    timeout=150,
    max_retries=1,
)


def ask(which, p):
    try:
        if which == "gemini":
            out = gem([{"role": "system", "content": SYS}, {"role": "user", "content": p}])
        else:
            out = (
                glm.chat.completions.create(
                    model="glm-5.3-flash",
                    messages=[{"role": "system", "content": SYS}, {"role": "user", "content": p}],
                    temperature=0,
                    max_tokens=3000,
                    extra_body={"reasoning_effort": "low"},
                )
                .choices[0]
                .message.content
                or ""
            )
        m = re.search(r"\{.*\}", out, re.S)
        return json.loads(m.group(0)).get("graph")
    except Exception as e:
        return None


frames = lambda g: set(re.findall(r"/ ([a-z0-9_-]+-\d\d)\b", g))
nodes = lambda g: len(re.findall(r"\((\w+) /", g))
modal = lambda g: g.count(":modal-strength")


def dup(g):
    return {
        k
        for k, v in collections.Counter(
            (a, r) for a, r, t in penman.decode(g).triples if re.fullmatch(r":ARG\d", r)
        ).items()
        if v > 1
    }


def accept(sid, raw):
    old, text = rows[sid]["graph"], rows[sid]["text"]
    if not raw:
        return None, "no answer"
    try:
        c = R.normalise(raw, text, sid)
    except Exception:
        return None, "unparsable"
    p = B.gate(c, text)
    if p:
        return None, f"gate {p[:2]}"
    if nodes(c) < nodes(old):
        return None, "nodes dropped"
    try:
        if dup(c) - dup(old):
            return None, "duplicate :ARGn"
    except Exception:
        pass
    if modal(c) < modal(old):
        return None, "modal lost"
    if R.flat(c) == R.flat(old):
        return None, "no change"
    try:
        sm = R.f1([(c, old)])[0]
    except Exception:
        sm = None
    if sm is not None and sm < 0.80:
        return None, f"too different ({sm})"
    return c, "ok"


res = []
for sid in sorted(fail):
    p = prompt(sid)
    a = {w: accept(sid, ask(w, p)) for w in ("glm", "gemini")}
    g, m = a["glm"][0], a["gemini"][0]
    agree = None
    if g and m:
        try:
            agree = R.f1([(g, m)])[0]
        except Exception:
            agree = None
    status = (
        "consensus"
        if (g and m and agree is not None and agree >= 0.90)
        else ("one_only" if (g or m) else "none")
    )
    res.append(
        {
            "sent_id": sid,
            "status": status,
            "agree": agree,
            "glm": a["glm"][1],
            "gemini": a["gemini"][1],
            "graph": g if status == "consensus" else None,
            "glm_graph": g,
            "gemini_graph": m,
            "frame_changed": (
                sorted(frames(rows[sid]["graph"]) - frames(g)) if status == "consensus" else []
            ),
        }
    )
    print(sid, status, agree, "| glm:", a["glm"][1], "| gemini:", a["gemini"][1], flush=True)
open(OUT, "w").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in res))
print(collections.Counter(r["status"] for r in res), "gemini", gem.tok)
