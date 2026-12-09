"""The JUDGE of the flow: the prompt, the evidence it sees, and the client of the school server
(glm-5.3-flash, reasoning_effort low).

The judge reads ONE sentence and ONE graph and answers with closed errors (missing_participant,
wrong_role, wrong_sense, wrong_entity, person_number, polarity_mode,
extra_content, missing_content, structure, other). For every event frame of the graph it is shown
the PropBank index entry (name and role meanings) or the frames of the lemma,
and the hints of the program (person pronouns without :refer-person, checker issues). Absent frames
are not errors by themselves (abstract predicates, lemma-00).
Keys come from the environment only: EURECOM_LLM_KEY (+ optional EURECOM_LLM_URL). Live calls need
UMR_LLM_LIVE=1.
It is NOT repeatable (the same graph judged twice changed verdict in 23% of the cases): the flow
never trusts one judgement alone (consensus of runs, gate).
"""

import collections, json, os, re, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DG = ROOT / "dataset"
sys.path.insert(0, str(DG / "code/gate"))
from check import check, ABSTRACT, COORD

GLM_MODEL = "glm-5.3-flash"

# ---------------------------------------------------------------- data
FR = {}
BYLEMMA = collections.defaultdict(list)
for _l in open(ROOT / "propbank/data/frames.jsonl"):
    _r = json.loads(_l)
    FR[_r["frame_id"]] = _r
    BYLEMMA[_r["lemma"]].append(_r["frame_id"])


def read_jsonl(p):
    return [json.loads(l) for l in open(p)] if p.exists() else []


# ---------------------------------------------------------------- program hints (text-aware, no
# model)
P1 = re.compile(
    r"\bI\b|\b(?i:me|my|mine|myself|we|us|our|ours|ourselves)\b|\b(?:I|(?i:we))['’](?:m|ve|ll|d|re)\b"
)  # "I" case-sensitive, the rest not (We at the start of a sentence)
P2 = re.compile(r"\b(?:you|your|yours|yourself|yourselves)\b|\byou['’](?:re|ve|ll|d)\b", re.I)


def person_hints(text, graph):
    h = []
    if P1.search(text) and ":refer-person 1st" not in graph:
        h.append("person_1st_missing")
    if P2.search(text) and ":refer-person 2nd" not in graph:
        h.append("person_2nd_missing")
    if ":refer-person 1st" in graph and not P1.search(text):
        h.append("person_1st_without_pronoun")
    return h


POSS_WORD = re.compile(r"\b(its|his|their|our|my|your|her|theirs|ours)\b", re.I)
POSS_S = re.compile(
    r"\b(?:([A-Za-z][\w-]*)['\u2019]s|([A-Za-z][\w-]*s)['\u2019])(?=\s+[A-Za-z0-9])", re.I
)  # X's Y  |  Xs' Y  (a bare closing quote after a word, e.g. 'new' logo, is not a possessive)
NOT_POSS = {
    "it",
    "he",
    "she",
    "that",
    "there",
    "what",
    "who",
    "here",
    "let",
    "how",
    "where",
    "when",
    "why",
    "everyone",
    "everybody",
    "somebody",
    "someone",
    "nobody",
    "one",
    "this",
    "which",
}


def possessive_hints(text, graph):
    """A possessive in the text (its/his/her/their/our/my/your, or X's Y / the Xs' Y) should be
    linked in the graph: :poss (possessed -> possessor), :part-of / :part (body parts, parts of
    things) or a
    role frame (have-org-role-92 / have-rel-role-92: 'the clinic's owner'). When the possessor is
    already a node of the graph its variable is REUSED (`:poss s12o`). A possessive inside a quoted
    name
    ("Women's Health Organization", "United States'") is part of the name and is skipped. A hint
    when the graph has fewer such links than the text has possessives. Text-only heuristic (X's can
    be a
    contraction; her can be an object): only a hint."""
    names = {w.lower() for q in re.findall(r'"([^"]*)"', graph) for w in re.split(r"\W+", q) if w}
    sw = lambda m: (m.group(1) or m.group(2))
    n = sum(1 for m in POSS_WORD.finditer(text) if m.group(0).lower() not in names) + sum(
        1
        for m in POSS_S.finditer(text)
        if sw(m).lower() not in NOT_POSS
        and sw(m).lower() not in names
        and not re.match(
            r"['\u2019]s\s+(?:been|going|not|a|an|the|being|got|gonna)\b",
            text[m.start() + len(sw(m)) : m.start() + len(sw(m)) + 14],
            re.I,
        )
    )
    have = len(re.findall(r":poss\b|:part-of\b|:part\b|have-org-role-9\d|have-rel-role-9\d", graph))
    if n > have:
        words = ", ".join(sorted({m.group(0).lower() for m in POSS_WORD.finditer(text)})) or "X's"
        return [
            f"possessive_not_linked (the text has about {n} possessive(s): {words}; the graph links {have}: link each possessor to what it owns with :poss, :part-of or a role frame, reusing the variable of a possessor that is already in the graph)"
        ]
    return []


def frame_evidence(graph):
    """For each event concept: what the PropBank index says. Absent frames are NOT errors by
    themselves (said to the judge)."""
    cs = re.findall(r"\(\S+ / ([^\s()]+)", re.sub(r'"[^"]*"', '"x"', graph))
    out = []
    for c in dict.fromkeys(cs):
        if not re.search(r"-\d\d$", c):
            continue
        if c in FR:
            d = FR[c].get("roles_detail") or {}
            out.append(f"- {c} '{FR[c]['name']}': " + "; ".join(f"{k}={v}" for k, v in d.items()))
        elif c.endswith(("-91", "-92")) or c in ABSTRACT or c in COORD:
            out.append(f"- {c}: UMR abstract predicate (not in PropBank, this is fine)")
        elif c.endswith("-00"):
            out.append(f"- {c}: lemma-00 (used when no frame fits, this is fine)")
        else:
            cand = BYLEMMA.get(c[:-3], [])[:6]
            out.append(
                f"- {c}: NOT in the index. "
                + (
                    "Index frames of this lemma: "
                    + "; ".join(f"{f} '{FR[f]['name']}'" for f in cand)
                    if cand
                    else "No frame of this lemma in the index (lemma-00 would be acceptable)."
                )
            )
    return out


# ---------------------------------------------------------------- judge (GLM)
ERR_TYPES = "missing_participant, wrong_role, wrong_sense, wrong_entity, person_number, polarity_mode, extra_content, missing_content, structure, other"
JUDGE_SYS = f"""You review ONE sentence-level UMR graph (PENMAN) of ONE English sentence. Decide whether the graph says what the sentence says.
Check, in this order:
1. every participant and content word of the sentence is in the graph, and nothing is invented (extra events, extra participants, an unsupported say-01 wrapper)
2. each :ARGn is the right participant for its frame (role meanings are given below; for abstract predicates use common sense)
3. the predicate sense fits the sentence
4. names: the entity type and every :opN string as written in the sentence
5. pronouns: I/me/my/we/us/our = :refer-person 1st; you/your = 2nd; he/she/it/they = 3rd; :refer-number singular|plural; both on the person/thing node that stands for the pronoun
6. negation (:polarity -), questions (:mode interrogative), imperatives (:mode imperative)
ALSO check these standard rules (they are often broken; report each violation you see):
- not annotated on purpose, so never "missing": modals and tense auxiliaries, discourse markers (a sentence-initial But/However/Yet gets NO contrast-91 wrapper), headings and list markers ("Conclusion:", "Step 5:"), hedge/focus adverbs (just, possibly, probably, merely, even: no possible-01 node).
- connectives: but = but-91; while/whereas = contrast-91; because/so = :cause on the effect; although = :concession; if/unless = :condition; by-doing = :manner.
- lemma-00 only when PropBank has NO sense of that lemma (an existing sense must be used); an inflected form is never a concept; the concept `name` is only for :name nodes (a common noun is name-01).
- :mode imperative only on the main imperative event (never on gerunds, infinitives, coordinators or nouns); :mode interrogative also on embedded questions; umr-unknown and amr-unknown are FORBIDDEN placeholders (report a node or value of that kind as an error: it must be a concrete concept, or the argument is dropped; a yes/no question is :mode interrogative alone); no double negation.
- one role per node (no two :ARG1, no self-loop X :ARG1-of E with :ARG0 X); one node per entity (re-use the variable of an antecedent, of a possessor).
- numbers: years/months only inside date-entity; ordinal = :ord (ordinal-entity :value n); a couple = 2; a number of = :quant several; named entities: type from the standard list, one :opN per word as written (eBay, Triple-A), no :refer-number on names; :refer-number plural on plural common nouns, never on singular nouns or events.
- :modal-strength (full-/partial-/neutral-affirmative, full-/partial-/neutral-negative) is part of the standard: it sits on event nodes (those with :aspect) beside :aspect. Report it only when the value clearly contradicts the sentence (a negated event with an affirmative value, may/might/can/could or a question or a conditional with full-affirmative, must/should or an imperative with full-affirmative). Never report it as an unknown or unwanted attribute.
- :aspect: report an :aspect value only when it clearly breaks the procedure (event noun = process; habitual; state/abstract predicate; ongoing = activity; endeavor only with explicit marking; else performance; none on non-events).
Do NOT report: variable names, order of children, a missing :modal-strength, wording preferences, or a frame that is absent from the index when the concept is an abstract predicate or lemma-00.
A frame that is absent from the index although the lemma has index frames is a wrong_sense candidate. Modal and tense auxiliaries (can, could, may, might, should, must, will, would, have, be, do) are NOT nodes in this standard: never report a missing modal. A program hint is only a hint: confirm it against the sentence. Hint possessive_not_linked: report a missing_participant or wrong_role error ONLY if a possessor really is not linked with :poss to the thing it owns (the possessor may be an existing node: its variable is re-used). It is ALSO correct when the possessed word is an event noun and the possessor is one of its arguments (fear-01 :ARG0 Sam for 'his fears'; interest-01 :ARG0 for 'their interest') or when the possessed is a body part or part (:part-of).
Report only real errors that change the meaning or break a rule above; at most 8. If the graph is acceptable, verdict "ok".
Answer with JSON only: {{"verdict": "ok" | "errors", "errors": [{{"type": "<{ERR_TYPES}>", "where": "<variable or words>", "detail": "<at most 25 words>", "fix": "<at most 25 words>"}}]}}"""


def judge_msg(text, graph):
    L = [f"Sentence: {text}", "Graph:", graph, "", "Frame index evidence:"]
    L += frame_evidence(graph) or ["- (no event frames in this graph)"]
    ph = (
        person_hints(text, graph)
        + possessive_hints(text, graph)
        + [f"checker:{i}" for i in check(graph) if not i.startswith("aspect_")]
    )
    L += ["", "Program hints: " + (", ".join(ph) if ph else "none")]
    return "\n".join(L)


def parse_json(s):
    s = re.sub(r"<think>.*?</think>", "", s or "", flags=re.S)
    s = re.sub(r"```(?:json)?", "", s)
    i = s.find("{")
    if i < 0:
        raise ValueError("no json")
    return json.JSONDecoder().raw_decode(s[i:])[0]


class Glm:
    def __init__(self, reasoning):
        if os.environ.get("UMR_LLM_LIVE") != "1":
            raise SystemExit("live mode OFF: set UMR_LLM_LIVE=1 and pass --live")
        if not os.environ.get("EURECOM_LLM_KEY"):
            raise SystemExit(
                "EURECOM_LLM_KEY is not set in this shell (export it; it is never written to disk)"
            )
        from openai import OpenAI

        self.c = OpenAI(
            base_url=os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1"),
            api_key=os.environ["EURECOM_LLM_KEY"],
            timeout=180,
            max_retries=0,
        )
        self.reasoning = reasoning

    def judge(self, text, graph):
        msgs = [
            {"role": "system", "content": JUDGE_SYS},
            {"role": "user", "content": judge_msg(text, graph)},
        ]
        t0 = time.time()
        for a in range(6):
            try:
                r = self.c.chat.completions.create(
                    model=GLM_MODEL,
                    messages=msgs,
                    temperature=0,
                    max_tokens=4000,
                    extra_body={"reasoning_effort": self.reasoning},
                )
                u = r.usage
                rt = (
                    getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", 0)
                    or 0
                )
                raw = r.choices[0].message.content or ""
                try:
                    d = parse_json(raw)
                    d = {"verdict": d.get("verdict"), "errors": d.get("errors") or []}
                except Exception:
                    d = {"verdict": "parse_error", "errors": [], "raw": raw[:300]}
                d.update(
                    tokens=u.completion_tokens, reasoning_tokens=rt, sec=round(time.time() - t0, 1)
                )
                return d
            except Exception as e:
                s = str(e).lower()
                if a == 5 or not any(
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
                    return {"verdict": "call_error", "errors": [], "raw": str(e)[:200]}
                time.sleep(min(60, 2**a * 2))
