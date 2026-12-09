"""CORRECTOR (used as a library by code/improve: Client, process, SYSTEM, set_aspects). Its own
command line (main) is the OLD gated run: it reads the archived
_archive/2026-11-22_rule_stages/pipeline/4_finish/out/*.jsonl (the pre-v2 graphs).

Bring sentence graphs into line with guidelines/OUR_GUIDELINES.md: one model call per sentence
(few-shot with guidelines/examples.jsonl),
then canonical form + checker; failures are sent back with the exact issues (max 2 retries); still
failing -> flagged, best graph kept.
Resumable ledger. Live only with UMR_LLM_LIVE=1 AND --live. Key from the environment/.env, never printed.

  venv/bin/python dataset/code/gate/standardize.py --n 10 --live            # first 10 sentences of the gated documents
  venv/bin/python dataset/code/gate/standardize.py --docs gated --live --cap 6
"""

import argparse, collections, json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DG = ROOT / "dataset"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(DG / "code/gate"))
import penman
from check import check, FRAMES, ABSTRACT
import canonicalize as C

MODEL = "GPT-5.4-mini"  # set by --model (gpt-4.1-mini was undeployed on 2026-11-25)
PRICES = {
    "GPT-5.4-mini": {"in": 0.68, "cached": 0.07, "out": 4.04},
    "gpt-4.1-mini": {"in": 0.40, "cached": 0.10, "out": 1.60},
    "gpt-4.1": {"in": 2.00, "cached": 0.50, "out": 8.00},
}  # USD per 1M tokens
NAMES = {}
for l in open(ROOT / "propbank/data/frames.jsonl"):
    r = json.loads(l)
    NAMES.setdefault(r["lemma"], []).append((r["frame_id"], r["name"], r["roles_list"]))
EXAMPLES = [json.loads(l) for l in open(DG / "guidelines/examples.jsonl")]

RULES = """You rewrite one English sentence-level UMR graph (PENMAN) so that it follows OUR guidelines exactly. Keep the meaning and the content of the input graph; change only what a rule requires. Answer with JSON {"graph": "<penman>", "notes": "<one short line>"}.

RULES
1. One rooted tree, unique variables, re-entrancy by repeating a variable. Lowercase relation names and attribute values. No :wiki, :modstr, :modpred, :quot. :modal-strength (six values) stays on event nodes beside :aspect: keep it.
2. Events: concept = lemma-NN (PropBank id, must exist) ; arguments use :ARG0..:ARG6 of that frame only. If no suitable frame exists use lemma-00 (never invent a sense). Candidate frames are given when the current sense does not exist.
3. EVERY event node (any lemma-NN, lemma-00, and every abstract predicate) has exactly one :aspect: state, habitual, activity, endeavor, performance or process.
   Decide in order: noun naming an event -> process; habitual reading (every X, used to, always, simple present dynamic verb) -> habitual; state (abstract predicate, adjective, stative verb: be, know, love, want, have, believe, seem, own, need) -> state; ongoing with no end (progressive, keep/continue/start + -ing) -> activity; ended with explicit marking ('for 30 minutes', stop + -ing) -> endeavor (never the default); any other completed/past/future event -> performance.
4. Auxiliaries and modals (will, may, should, have-perfect, be-progressive, do) are not nodes. Phasal verbs (begin, start, stop, continue, finish) may stay as event nodes (:ARG1 = the governed event, each with its own :aspect): never remove an existing one and never add one the graph does not have.
5. Non-verbal clauses use ONLY: have-91 (X has Y), belong-91, exist-91, have-place-91 (X in Y), have-mod-91 (X is a property: ARG1 theme, ARG2 property), have-role-91 (X is a Y: ARG1, ARG3 category), have-org-role-92 (ARG1, ARG2 org, ARG3 title), have-rel-role-92, identity-91 (X is the specific Y). Never :domain, never have-condition-91 / have-concession-91, never a 'be' concept.
6. Adjuncts: :temporal :duration :frequency :place :direction :path :goal :source :extent :manner :instrument :companion :affectee :material :purpose :cause (because/since/due to; also old :reason) :condition (if/unless) :concession (although/though) :mod :poss :part :age :group :topic :medium :example. Connectives: and/or = concept with :op1..; but = but-91 (:ARG1 :ARG2); pure contrast while/whereas = contrast-91. No other relation names.
7. Degree words (very, so, really, extremely, slightly...) are not nodes: use :degree intensifier|downtoner|equal on the modified word.
8. Pronouns/unspecified referents: person or thing with :refer-person (1st|2nd|3rd) and :refer-number (singular|plural) together. Plural common nouns get :refer-number plural. Concepts are lowercase singular lemmas with no spaces.
9. Named entity: type node from the UMR list (person, country, city, organization, company, ...) with (n / name :op1 "..." :op2 "..."), one op per word, quoted exactly as written; never a multi-word concept. Nationality adjective: (n / nationality :name (m / name :op1 "Canada")).
10. Dates: date-entity with :year :month :day :weekday :time :season etc. (numbers unquoted). Quantities: <kind>-quantity with :quant and :unit. :quant is a number or one of many much few little several some all most any each every no; approximations as (m / more-than :op1 3).
11. Polarity: :polarity - only for an overt negator (not, n't, never, no, nobody, without + gerund). Questions: :mode interrogative on the main event; yes/no questions are :mode interrogative ALONE (no :polarity); a wh-question word becomes the concrete node it asks about (person, thing, place, date-entity...) in its role. NEVER write umr-unknown. Imperative: :mode imperative with explicit 2nd person singular person node as agent. Declarative has no :mode.
12. Never add a say-01 wrapper unless the sentence has an explicit speech verb or attribution phrase. Do not add implicit participants (except imperative subject and control re-entrancy).
13. Role phrase 'X's Minister of Health' = have-org-role-92 (:ARG1 person, :ARG2 organisation node keeping every word, e.g. (m / ministry :mod (h / health) :poss (c / country :name ...)), :ARG3 title). Never drop a word of the phrase.
14. Decompose a noun into a verb frame only if the meaning is identical: 'Canadian suppliers' = (s / supplier :mod (n / nationality :name (m / name :op1 "Canada"))). 'a number of / a lot of' = :quant several/many (no number, include-01 or multiple node).
15. A person/thing node with no children at all is a forbidden placeholder: delete it (agentless passive = no agent node). Pronouns carry :refer-person and :refer-number.
16. Keep every name string and every content word of the input unless a rule above removes it.
17. Approximations: around/about/almost/nearly -> (a / approximately :op1 N), over/more than -> more-than, written INSIDE the :quant/:value of the quantity; 'a couple' = 2. A percentage has the approximator around the node.
18. Causal connectives because/so/owing to/given are the :cause relation of the EFFECT clause; cause-01 only for 'X causes Y'. although/though/despite are :concession. 'According to X' is :source X on the clause, never a say-01 wrapper.
19. Attributive adjective (a red car, a famous singer) is a lexical :mod (concept = the adjective lemma, no frame, no aspect). A predicative adjective (the car is red) is a have-mod-91 / state frame. Nationality adjective (Ukrainian, Canadian) = (n / nationality :name (m / name :op1 "Ukraine")) with the COUNTRY name, not the adjective.
20. Names carry no :refer-number (also plural groups). Entity types come from the UMR list: bands, labels, media outlets -> organization/company; species -> plant/animal; towns and villages -> city; deities, spirits, indexes -> thing.
21. Affix negation (noncompliance, unchanging, unfairly, impractical) is NOT annotated (no :polarity); 'rather than' is not a negator.
22. Embedded questions (wonder if, know what, how they ...) take :mode interrogative; yes/no: :mode interrogative alone. Never write umr-unknown or amr-unknown.
23. A noun that names a thing (not an event: car, report, house) is not an event node and gets no :aspect; a noun naming an event (the attack, a meeting) is an event with :aspect process. Prefer PropBank senses; lemma-00 only when no sense fits.
"""


def shots():
    out = []
    for e in EXAMPLES:
        out.append(f'Sentence: {e["sentence"]}\nGraph:\n{e["graph"]}')
    return "\n\n".join(out)


SYSTEM = RULES + "\nWORKED EXAMPLES (target style):\n\n" + shots()


def candidates(graph, issues):
    out = []
    for i in issues:
        m = re.match(r"frame_unknown:(.+)-(\d\d)$", i)
        if m:
            cs = NAMES.get(m.group(1), [])[:8]
            out.append(
                f"- concept {m.group(1)}-{m.group(2)} does not exist. Candidate frames: "
                + (
                    "; ".join(f"{f} '{n}' roles {','.join(r)}" for f, n, r in cs)
                    if cs
                    else "none in the inventory: use " + m.group(1) + "-00 or a lexical concept"
                )
            )
        m = re.match(r"role_not_in_frame:(.+?):(ARG\d)$", i) or re.match(
            r"role_not_in_frame:(.+)(:ARG\d)$", i
        )
        if m:
            f = m.group(1)
            out.append(
                f"- {f} has no :{m.group(2).lstrip(':')} ; its roles are: {','.join(sorted(FRAMES.get(f, [])))}. Change the role, the frame, or the attachment."
            )
    return out


def missing_aspect(graph):
    g = penman.decode(graph)
    has = {s for s, r, _ in g.triples if r == ":aspect"}
    from check import is_event

    return [
        f"{s} ({c})" for s, r, c in g.triples if r == ":instance" and is_event(c) and s not in has
    ]


def user_msg(text, graph, issues):
    L = [f"Sentence: {text}", "Current graph:", graph, ""]
    try:
        ma = missing_aspect(graph)
    except Exception:
        ma = []
    if ma:
        L += [
            "Event nodes that need an :aspect (decide each one with rule 3; give :aspect to these and to no other node): "
            + ", ".join(ma)
        ]
    L += ["Do not change names, do not drop or invent content, do not lowercase quoted names."]
    if issues:
        L += ["Checker issues to fix: " + ", ".join(issues)]
        L += candidates(graph, issues)
    else:
        L += ["No checker issues; still verify rules 3-12 and fix anything that is wrong."]
    return "\n".join(L)


def lemmas(g):
    try:
        t = penman.decode(g)
    except Exception:
        return set()
    return {
        re.sub(r"-\d\d$", "", c)
        for _, r, c in t.triples
        if r == ":instance" and isinstance(c, str) and c not in ABSTRACT and c != "name"
    }


def strings(g):
    return set(re.findall(r'"([^"]*)"', g))


def drift(a, b):
    out = []
    if not strings(a) <= strings(b):
        out.append("name_string_lost")
    la, lb = lemmas(a), lemmas(b)
    if la and len(la & lb) / len(la | lb) < 0.5:
        out.append("content_drift")
    return out


class Client:
    def __init__(self):
        if os.environ.get("UMR_LLM_LIVE") != "1":
            raise SystemExit("live mode OFF: set UMR_LLM_LIVE=1 and pass --live")
        from dotenv import load_dotenv, find_dotenv

        load_dotenv(find_dotenv(usecwd=True) or str(ROOT / ".env"), override=False)
        from openai import OpenAI

        ep = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
        ep = ep if ep.endswith("/v1") else ep + "/openai/v1"
        self.c = OpenAI(
            base_url=ep, api_key=os.environ["AZURE_OPENAI_API_KEY"], timeout=60, max_retries=0
        )

    def chat(self, msgs, model=None, temperature=0):
        model = model or MODEL
        for a in range(8):
            try:
                kw = dict(model=model, messages=msgs, response_format={"type": "json_object"})
                if model.lower().startswith("gpt-5"):
                    kw.update(
                        max_completion_tokens=6000,
                        reasoning_effort="low",
                        # GPT-5 family: no temperature, no max_tokens; reasoning tokens bill as output
                    )
                else:
                    kw.update(temperature=temperature, max_tokens=3000)
                r = self.c.chat.completions.create(**kw)
                u = r.usage
                cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
                PR = PRICES[model]
                usd = (
                    (u.prompt_tokens - cached) * PR["in"]
                    + cached * PR["cached"]
                    + u.completion_tokens * PR["out"]
                ) / 1e6
                return r.choices[0].message.content, usd
            except Exception as e:
                s = str(e).lower()
                if a == 7 or not any(
                    x in s
                    for x in (
                        "429",
                        "rate",
                        "timed out",
                        "timeout",
                        "500",
                        "502",
                        "503",
                        "connection",
                    )
                ):
                    raise
                time.sleep(min(60, 2**a * 2))


class LocalClient:
    """Same interface as Client, but the model runs in Ollama on this machine (no key, no cost).
    Greedy decoding, JSON mode, thinking off."""

    def __init__(self, num_ctx=16384):
        import urllib.request

        self.rq = urllib.request
        self.num_ctx = num_ctx

    def chat(self, msgs, model=None):
        body = {
            "model": model or MODEL,
            "messages": msgs,
            "stream": False,
            "think": False,
            "format": "json",
            "options": {"temperature": 0, "num_ctx": self.num_ctx, "num_predict": 3000, "seed": 7},
        }
        for a in range(3):
            try:
                r = json.load(
                    self.rq.urlopen(
                        self.rq.Request(
                            "http://localhost:11434/api/chat",
                            data=json.dumps(body).encode(),
                            headers={"Content-Type": "application/json"},
                        ),
                        timeout=1800,
                    )
                )
                return r["message"].get("content") or "", 0.0
            except Exception:
                if a == 2:
                    raise
                time.sleep(5)


def set_aspects(graph, values, strip_all=False):
    """Deterministic insertion: drop :aspect from non-events, add the given values to the event
    variables."""
    from check import is_event

    g = penman.decode(graph)
    inst = {s: c for s, r, c in g.triples if r == ":instance"}
    tr = [
        x
        for x in g.triples
        if not (x[1] == ":aspect" and (strip_all or not is_event(inst.get(x[0], ""))))
    ]
    tr = list(dict.fromkeys(tr))  # N3: no duplicate triple (deterministic)
    has = {s for s, r, _ in tr if r == ":aspect"}
    for v, val in values.items():
        if (
            v in inst
            and is_event(inst[v])
            and v not in has
            and val in {"state", "habitual", "activity", "endeavor", "performance", "process"}
        ):
            tr.append((v, ":aspect", val))
    return penman.encode(penman.Graph(tr, top=g.top))


def ask_aspect(client, text, graph, usd):
    ma = missing_aspect(graph)
    if not ma:
        return graph, 0.0
    msg = (
        f"Sentence: {text}\nGraph:\n{graph}\n\nDecide :aspect (rule 3, in order) for exactly these event nodes: "
        + ", ".join(ma)
        + '\nAnswer JSON {"aspect": {"<variable>": "<value>"}} with one entry per listed variable and nothing else.'
    )
    raw, u = client.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": msg}])
    try:
        vals = json.loads(raw)["aspect"]
        return set_aspects(graph, {k.split()[0]: v for k, v in vals.items()}), u
    except Exception:
        return graph, u


STRUCT = lambda iss: [i for i in iss if not i.startswith("aspect_")]


def process(row, client, retries=2):
    sid = row["sent_id"]
    text = row.get("text_norm") or row["text"]
    sn = C.sent_no(sid)
    cur = row["graph"]
    start_issues = check(cur)
    spent = 0.0
    calls = 0
    notes = ""
    try:
        best = set_aspects(
            cur, {}, strip_all=True
        )  # the parser's aspect values are not trusted: all are decided again
    except Exception:
        best = cur
    best_iss = check(best)
    for attempt in range(retries + 1):
        st = STRUCT(best_iss)
        if (
            st or attempt == 0 and not best_iss
        ):  # structural repair (or one verification pass of a clean graph on the first try)
            if not st:
                break
            msgs = [
                {"role": "system", "content": SYSTEM},
                {
                    "role": "user",
                    "content": user_msg(text, best, st)
                    + "\nAspect is handled separately: leave existing :aspect values as they are and do not add new ones.",
                },
            ]
            raw, usd = client.chat(msgs)
            spent += usd
            calls += 1
            try:
                d = json.loads(raw)
                g = d["graph"]
                notes = d.get("notes", "")
                g, _, _ = C.canonicalise(g, sn)
                g = set_aspects(g, {})
            except Exception as e:
                best_iss = best_iss + [f"bad_output:{type(e).__name__}"]
                continue
            iss = check(g) + drift(row["graph"], g)
            if len(STRUCT(iss)) < len(st) or not STRUCT(iss):
                best, best_iss = g, iss
        else:
            break
    try:  # aspect, closed task, inserted by program
        g, usd = ask_aspect(client, text, best, 0)
        spent += usd
        calls += 1 if usd else 0
        g, _, _ = C.canonicalise(g, sn)
        best, best_iss = g, check(g) + drift(row["graph"], g)
    except Exception as e:
        best_iss = best_iss + [f"aspect_error:{type(e).__name__}"]
    ok = not best_iss
    if not ok and len(best_iss) > len(start_issues):
        best, best_iss = cur, start_issues
    return {
        "sent_id": sid,
        "doc_id": row["doc_id"],
        "text": text,
        "graph_in": row["graph"],
        "graph": best,
        "status": "ok" if ok else "flagged",
        "issues_in": start_issues,
        "issues_out": best_iss,
        "calls": calls,
        "usd": round(spent, 5),
        "notes": notes,
        "model": MODEL,
    }


def pick(rows, n, docs):
    gate = {
        x["doc"]
        for x in json.load(
            open(DG / "_archive/2026-11-22_rule_stages/pipeline/4_finish/out/doc_gate.json")
        )
        if x["ok_for_model_stage"]
    }
    rows = [r for r in rows if r["doc_id"] in gate]
    if docs not in ("gated", None):
        rows = [r for r in rows if r["doc_id"] in set(docs.split(","))]
    if n:  # a spread over issue types, not the first n: take sentences with different problems
        seen, out = set(), []
        for r in rows:
            key = tuple(sorted({re.sub(r":.*", "", i) for i in check(r["graph"])}))
            if key not in seen and 25 < len(r["text"]) < 220:
                seen.add(key)
                out.append(r)
            if len(out) == n:
                break
        return out
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--docs", default="gated")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--cap", type=float, default=2.0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="out/run.jsonl")
    ap.add_argument("--model", default="GPT-5.4-mini")
    ap.add_argument(
        "--redo", action="store_true", help="only sentences whose last record is flagged/error"
    )
    ap.add_argument(
        "--local",
        action="store_true",
        help="run the model in Ollama (no key, no cost; use --workers 1)",
    )
    a = ap.parse_args()
    global MODEL
    MODEL = a.model
    rows = [
        json.loads(l)
        for l in open(
            DG / "_archive/2026-11-22_rule_stages/pipeline/4_finish/out/standardized.jsonl"
        )
    ]
    rows = pick(rows, a.n, a.docs)
    led = HERE / a.out
    led.parent.mkdir(exist_ok=True)
    done = (
        {d["sent_id"] for d in map(json.loads, open(led)) if d["status"] != "error"}
        if led.exists()
        else set()
    )
    if a.redo:
        last = {}
        for l in open(led):
            d = json.loads(l)
            last[d["sent_id"]] = d
        done = {s for s, d in last.items() if d["status"] == "ok"}
    todo = [r for r in rows if r["sent_id"] not in done]
    print(
        f"{len(rows)} sentences selected, {len(done)} already done, {len(todo)} to do; cap ${a.cap}"
    )
    if not a.live:
        print("dry run (no --live): nothing sent")
        return
    client = LocalClient() if a.local else Client()
    lock = threading.Lock()
    tot = [0.0, 0]

    def work(r):
        if tot[0] >= a.cap:
            return
        try:
            rec = process(r, client)
        except Exception as e:
            rec = {
                "sent_id": r["sent_id"],
                "doc_id": r["doc_id"],
                "status": "error",
                "error": f"{type(e).__name__}: {str(e)[:150]}",
                "usd": 0,
            }
        with lock:
            tot[0] += rec.get("usd", 0)
            tot[1] += 1
            with open(led, "a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if tot[1] % 25 == 0:
                print(f"  {tot[1]}/{len(todo)} spent ${tot[0]:.3f}", flush=True)

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, todo))
    print(f"done {tot[1]} sentences, spent ${tot[0]:.3f}")


if __name__ == "__main__":
    main()
