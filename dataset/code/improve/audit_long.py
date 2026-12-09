"""Long-context rule audit (read-only on the data): one call per DOCUMENT (all its sentences +
graphs); the model returns rule violations as JSON, never a rewritten graph.
The deterministic gate (check.py) runs first and its findings are given as "already known", so the
model looks for what the gate cannot see (wrong sense, wrong role, uncovered words,
polarity/modal/aspect, cross-sentence consistency).
Sets: new20 = judge/final_phase1.jsonl, new40 = judge/final_phase2.jsonl, old40 =
data/frozen_40_v0/*.jsonl (frozen copy, only read).
Output: data/v1/audit/findings_<set>.jsonl (one row per document, resumable). Dry run by default
(token estimate only).
    set -a; . ./.env; set +a   # or: export EURECOM_LLM_KEY=...   (never written to disk)
    UMR_LLM_LIVE=1 HF_HUB_OFFLINE=1 venv/bin/python -B dataset/code/improve/audit_long.py --set new20 --docs d0045,d0193 --live --max-tokens 150000
"""

import argparse, collections, json, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
ROOT = DG.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "dataset/code/gate"))
import check as C
import judge as I

ap = argparse.ArgumentParser()
ap.add_argument("--set", required=True, choices=["new20", "new40", "old40"])
ap.add_argument("--docs", default="")
ap.add_argument("--limit-docs", type=int, default=0)
ap.add_argument("--live", action="store_true")
ap.add_argument("--max-tokens", type=int, default=150000)
ap.add_argument("--reasoning", default="low")
ap.add_argument(
    "--profile",
    default="v1",
    choices=["v1", "v2"],
    help="v2 = focused prompt for the error kinds the verifier confirmed (names, polarity, roles, content, consistency), no implicit-argument or embedded-modal complaints",
)
ap.add_argument("--base", default="orig", choices=["orig", "v1"])
ap.add_argument("--out-tag", default="")
ap.add_argument("--max-calls", type=int, default=400)
ap.add_argument("--provider", default="glm", choices=["glm", "azure", "gemini"])
ap.add_argument("--model", default="GPT-5.4-mini")
ap.add_argument("--max-eur", type=float, default=1.0)
ap.add_argument("--workers", type=int, default=4)
ap.add_argument(
    "--max-words-per-call",
    type=int,
    default=9000,
    help="split a document that is longer than this (words of text+graphs)",
)
A = ap.parse_args()
J = DG / "data/new_docs/judge"
F = DG / "data/frozen_40_v0"
OUT = DG / "data/v1/audit"
OUT.mkdir(parents=True, exist_ok=True)


def load(name):
    if A.base == "v1":
        V1D = DG / "data/v1"
        for f in (
            [V1D / "old40" / f"{x}.jsonl" for x in ("train", "dev", "ours_test")]
            if name == "old40"
            else [V1D / name / ("final_phase1.jsonl" if name == "new20" else "final_phase2.jsonl")]
        ):
            for l in open(f):
                d = json.loads(l)
                yield {
                    "sent_id": d.get("sent_id") or d["uid"],
                    "doc_id": d["doc_id"],
                    "text": d["text"],
                    "graph": d["graph"],
                }
        return
    if name == "old40":
        for f in ("train", "dev", "ours_test"):
            for l in open(F / f"{f}.jsonl"):
                d = json.loads(l)
                yield {
                    "sent_id": d["uid"],
                    "doc_id": d["doc_id"],
                    "text": d["text"],
                    "graph": d["graph"],
                }
    else:
        for l in open(J / ("final_phase1.jsonl" if name == "new20" else "final_phase2.jsonl")):
            d = json.loads(l)
            yield {
                "sent_id": d["sent_id"],
                "doc_id": d["doc_id"],
                "text": d["text"],
                "graph": d["graph"],
            }


skey = lambda s: [int(x) for x in re.findall(r"\d+", s)]
docs = collections.defaultdict(list)
for r in load(A.set):
    docs[r["doc_id"]].append(r)
for d in docs.values():
    d.sort(key=lambda r: skey(r["sent_id"]))
DOCCTX = docs
ids = sorted(docs)
if A.docs:
    ids = [i for i in A.docs.split(",") if i in docs]
if A.limit_docs:
    ids = ids[: A.limit_docs]

SYS = """You audit sentence-level UMR graphs (PENMAN) of one DOCUMENT against fixed rules. You only REPORT violations as JSON; never rewrite a graph.
RULES
R1 Every event (sense id like eat-01, and abstract predicates -91/-92) has exactly one :aspect (state|habitual|activity|endeavor|performance|process) and, when finite/asserted, one :modal-strength (full-affirmative|partial-affirmative|neutral-affirmative|full-negative|partial-negative|neutral-negative). Non-events (no sense id) carry neither.
R2 No `umr-unknown` anywhere. A yes/no question is :mode interrogative alone. :polarity takes only `-`, on the node the negator governs; a negated event has a NEGATIVE :modal-strength.
R3 Concepts: PropBank senses (lemma-NN); unknown sense = lemma-00; abstract predicates (ANY concept ending in -91 or -92, e.g. have-91, belong-91, include-91, contrast-91, have-degree-91, have-role-91, have-org-role-92, have-rel-role-92, identity-91; they are valid UMR) are events with :aspect state. Do NOT report a -91/-92 concept as invalid. Core roles :ARGn must exist in the frame (the roles allowed per frame are listed below); other roles must be UMR non-core roles. No :wiki. No bare person/thing placeholder without content when the text names something.
R4 No say-01 wrapper without a speech cue in the text. Names: (name :op1 "A" :op2 "B"), the :name edge points to a name node.
R5 Coverage: every content word of the sentence (verbs, nouns, adjectives, numbers, dates, names) is represented; nothing is invented.
R6 Correct sense and correct role assignment (agent/patient not swapped, right ARGn, right non-core role such as :temporal/:place/:manner/:cause), correct polarity, aspect that fits the event, modal value that fits (e.g. 'may' partial, 'will' full).
R7 Cross-sentence consistency inside the document: the same entity must get the same concept/name; :refer-person and :refer-number must fit the text.
"ALREADY KNOWN" lists what the deterministic gate found for a sentence: do not repeat those, look for the rest. If a sentence has no further problem, report nothing for it. Be precise and conservative: report only what you are sure of.
OUTPUT: one JSON object {"findings":[{"sent_id":"...","rule":"R1..R7","node":"variable or edge","problem":"short evidence","severity":"high|low"}]}. Empty list if none."""

SYS2 = """You are a careful reviewer of sentence-level UMR graphs (PENMAN). You receive part of a DOCUMENT: the full document text for context, and the sentences to review with their graphs. Review ONLY the listed sentences, one by one, in order. You only REPORT errors as JSON; never rewrite a graph.
For each sentence check, in this order:
 N  names, numbers, dates and spelling in the graph against the text (a name string altered, truncated or with a typo; a wrong weekday, month or number);
 P  polarity and negation: a negator in the text with no :polarity -, :polarity - with no negator, negation on the wrong node, a negated event with an affirmative modal value (or the reverse);
 A  agent and patient: ARG0/ARG1/ARG2 on the wrong participants (swapped roles), a passive read as active, the wrong participant as the thing created, consumed, owned, said;
 R  non-core roles: :temporal vs :place vs :manner vs :cause vs :purpose chosen wrongly; a modifier attached to the wrong node;
 S  sense: the event concept does not mean what the sentence says (wrong PropBank sense, a noun made into an event with the wrong meaning);
 C  content: a content word of the sentence (verb, noun, adjective, number, name) missing from the graph, or a node that is invented and not in the sentence;
 D  document consistency: the same entity with a different concept, name spelling, :refer-person or :refer-number than in the other sentences.
DO NOT report: a missing ARG0 or other argument that is simply not expressed (passives, infinitives, nominal events, imperatives, generic statements: implicit arguments are allowed); a missing :modal-strength on an embedded or non-finite event; any -91/-92 concept (all are valid); phasal verbs as events; style choices where two readings are acceptable; words that carry no meaning (articles, 'also', 'only'). Report only what you are sure of.
For each error give: "sent_id", "rule" (map N->R4, P->R2, A->R6, R->R6, S->R3, C->R5, D->R7), "node" (variable), "problem" (one short line with the text evidence), "evidence_graph" (an exact fragment copied from the graph).
Answer JSON only: {"findings":[...]} (empty list if none)."""
if A.profile == "v2":
    SYS = SYS2


def frame_roles(graph):
    out = []
    for c in dict.fromkeys(re.findall(r"/ ([a-z0-9_-]+-\d\d)\b", graph)):
        if c in C.FRAMES:
            out.append(
                f"{c}: {' '.join('ARG' + r if r.isdigit() else r for r in sorted(C.FRAMES[c]))}"
            )
    return out


def pack(rows):
    parts, frames, k = [], {}, 0
    for r in rows:
        known = C.check(r["graph"])
        r["known"] = known
        for fl in frame_roles(r["graph"]):
            frames[fl.split(":")[0]] = fl
        parts.append(
            f"## {r['sent_id']}\nTEXT: {r['text']}\nGRAPH: {re.sub(chr(10) + ' *', ' ', r['graph'])}\nALREADY KNOWN: {', '.join(known) if known else 'none'}"
        )
    return (
        "FRAME ROLES (ARGn allowed per frame used here):\n"
        + "\n".join(sorted(frames.values()))
        + "\n\n"
        + (
            "DOCUMENT TEXT (context only):\n"
            + "\n".join(f"{r2['sent_id']}: {r2['text']}" for r2 in DOCCTX[rows[0]["doc_id"]])
            + "\n\nSENTENCES TO REVIEW\n"
            if A.profile == "v2"
            else "DOCUMENT\n"
        )
        + "\n\n".join(parts)
    )


def chunks(rows):
    cur, w = [], 0
    for r in rows:
        n = len(r["text"].split()) + len(r["graph"].split())
        if cur and w + n > A.max_words_per_call:
            yield cur
            cur, w = [], 0
        cur.append(r)
        w += n
    if cur:
        yield cur


jobs = [(d, i, pack(c), c) for d in ids for i, c in enumerate(chunks(docs[d]))]
est = sum((len(SYS) + len(p)) // 3 for _, _, p, _ in jobs)
print(
    f"{A.set}: {len(ids)} documents, {sum(len(docs[d]) for d in ids)} sentences, {len(jobs)} calls, estimated prompt tokens ~{est}, token cap {A.max_tokens}"
)
out = (
    OUT
    / f"findings_{A.set}{'_azure' if A.provider == 'azure' else '_gemini' if A.provider == 'gemini' else ''}{A.out_tag}.jsonl"
)
done = (
    {(json.loads(l)["doc_id"], json.loads(l)["part"]) for l in open(out)} if out.exists() else set()
)
if not A.live:
    print("dry run (add --live)")
    sys.exit()
import threading
from concurrent.futures import ThreadPoolExecutor

lock = threading.Lock()
tok = [0, 0, 0]
stop = [False]
if A.provider in ("azure", "gemini"):
    import llm_providers as LP

    chat = LP.make_chat(
        A.provider,
        A.model if (A.provider == "azure" or A.model.startswith("gemini")) else None,
        A.reasoning,
        12000,
    )

    def ask(msgs):
        raw = chat(msgs)
        return I.parse_json(raw).get("findings") or []

    spent = lambda: chat.usd
else:
    g = I.Glm(A.reasoning)

    def ask(msgs):
        r = g.c.chat.completions.create(
            model=I.GLM_MODEL,
            messages=msgs,
            temperature=0,
            max_tokens=12000,
            extra_body={"reasoning_effort": A.reasoning},
        )
        with lock:
            tok[0] += r.usage.prompt_tokens
            tok[1] += r.usage.completion_tokens
            tok[2] += 1
        return I.parse_json(r.choices[0].message.content or "").get("findings") or []

    spent = lambda: 0.0


def work(job):
    d, i, prompt, rows = job
    if (d, i) in done or stop[0]:
        return
    if A.provider == "azure" and spent() >= A.max_eur:
        stop[0] = True
        return
    if A.provider == "gemini" and chat.tok["calls"] >= A.max_calls:
        stop[0] = True
        return
    if A.provider == "glm" and tok[0] + tok[1] >= A.max_tokens:
        stop[0] = True
        return
    msgs = [{"role": "system", "content": SYS}, {"role": "user", "content": prompt}]
    res = None
    err = None
    for a in range(4):
        try:
            res = ask(msgs)
            break
        except Exception as e:
            err = str(e)[:200]
            time.sleep(min(30, 2**a * 2))
    row = {
        "doc_id": d,
        "part": i,
        "set": A.set,
        "provider": A.provider,
        "n_sent": len(rows),
        "gate_known": {r["sent_id"]: r["known"] for r in rows if r["known"]},
        "findings": res,
        "error": None if res is not None else err,
    }
    with lock:
        with open(out, "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(
            d,
            i,
            "findings" if res is not None else "ERROR",
            len(res or []),
            (
                f"EUR {spent():.3f}"
                if A.provider == "azure"
                else (
                    f"calls {chat.tok['calls']} 429s {chat.tok['n429']}"
                    if A.provider == "gemini"
                    else f"tokens {tok[0] + tok[1]}"
                )
            ),
            flush=True,
        )


with ThreadPoolExecutor(A.workers) as ex:
    list(ex.map(work, jobs))
if stop[0]:
    print("cap reached, stopped")
if A.provider in ("azure", "gemini"):
    print("EUR", round(chat.usd, 4), chat.tok)
else:
    print(f"tokens prompt {tok[0]} completion {tok[1]} calls {tok[2]}")
