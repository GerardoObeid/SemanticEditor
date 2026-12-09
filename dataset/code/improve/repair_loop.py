"""The REPAIRER and the loop of the flow (glm-5.3-flash, the same model as the judge, repair step at
temperature > 0 so independent runs differ).

repair_msg builds the prompt: the sentence, the current graph, the judge's errors as feedback, the
checker issues, the PropBank candidates of every event (frame_hints), on top of the rules and
few-shot examples of the corrector (standardize.SYSTEM) and an addendum of the conventions of our
standard. polish() is one run of the loop. f1() is the Smatch helper: it clears smatch's global
cache before every pair (without it the scores are inflated) and is thread-locked.
"""

import re, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import frame_hints as FH  # first: faiss before torch
import build_ours_gold as B
import judge as I

S = B.S
K = B.K

ADDENDUM = """
REPAIR MODE. You also receive errors reported by a reviewer (a model: it can be wrong). For each reported error, check it against the sentence; fix it if it is real, ignore it if it is not.
Change NOTHING that was not reported or required by a rule. Keep every name string and every content word that is correct.
Conventions of THIS standard that the reviewer may not know (never 'fix' them away): phasal verbs (begin, stop, continue) may be event nodes; do not add a say-01 wrapper unless the sentence has an overt speech verb;
a title (Dr., President) is not part of :name; :refer-number singular only on pronoun-derived nodes, :refer-number plural on plural common nouns; a noun that names an event has :aspect process (state if it names a state);
abstract predicates (-91/-92, have-org-role-92, include-91...) have :aspect state; no :aspect on and/or/contrast-91 or on non-events; a sense id must exist in the index (use lemma-00 if none fits); a degree word is never a node.
A possessive (its, his, their, our, my, your, X's) is :poss from the possessed node to the possessor; when the possessor is already a node of the graph its VARIABLE is re-used (re-entrancy), never a copy and never a role frame like have-org-role-92 for a plain possessive. Exceptions that are already correct: the possessor is an argument of an event noun (fear-01 :ARG0 Sam for 'his fears'), a body part or part (:part-of), or a role noun with its organisation ('the clinic's owner' = have-org-role-92).\nAlso apply the standard rules of guidelines/REVIEW_RUBRICS.md: a sentence-initial But/However/Yet is omitted (no one-argument contrast-91), but = but-91, no node for modals/hedges (possible-01, just) or headings, lemma-00 only when PropBank has no sense, :mode imperative only on the main imperative event, one role per node and one node per entity, a couple = 2, years inside date-entity.\nCandidate senses from the PropBank index are listed for each event node. FRAME LOCK: keep every sense the graph already has (never switch to another sense, never replace a sense with lemma-00, never delete an event or its :ARGn arguments); change a sense only when a reported error says it is wrong AND the sense or a role of it is not in the index.
:modal-strength (full-/partial-/neutral-affirmative, full-/partial-/neutral-negative) sits on event nodes beside :aspect: keep every value that is there, never delete or move it, change it only when a reported error says it contradicts the sentence, and give every event node you ADD a value (full-affirmative for a plain assertion, a negative value for a negated event).
Never write umr-unknown or amr-unknown: if one is in the graph, replace it with a concrete concept the sentence supports or drop that argument/attribute (a yes/no question keeps :mode interrogative and has no :polarity).
Answer JSON only: {"graph": "<penman>", "changes": "<one short line>"}"""
SYSTEM = S.SYSTEM + "\n" + ADDENDUM


def sent_no(sid):
    return S.C.sent_no(sid)


def normalise(g, text, sid):
    g = S.C.canonicalise(g, sent_no(sid))[0]
    g = K.add_abstract_aspect(g, sent_no(sid))[0]
    return K.consistency(g, text, sent_no(sid))[0]


def repair_msg(text, graph, errors, issues):
    L = [f"Sentence: {text}", "Current graph:", graph, "", "Reviewer errors:"]
    L += [
        f"- {e.get('type')}: {e.get('where')}: {e.get('detail')} -> suggested fix: {e.get('fix')}"
        for e in errors
    ] or ["- (none)"]
    if issues:
        L += ["", "Checker issues to fix as well: " + ", ".join(issues)]
    L += ["", "Frame index (candidate senses per event node):"] + FH.hints(graph)
    return "\n".join(L)


class Model:
    def __init__(self, reasoning, repair_reasoning, temperature=0.0):
        self.glm = I.Glm(reasoning)
        self.rr = repair_reasoning
        self.temp = temperature

    def repair(self, text, graph, errors, issues):
        msgs = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": repair_msg(text, graph, errors, issues)},
        ]
        for a in range(5):
            try:
                r = self.glm.c.chat.completions.create(
                    model=I.GLM_MODEL,
                    messages=msgs,
                    temperature=self.temp,
                    max_tokens=8000,
                    extra_body={"reasoning_effort": self.rr},
                )
                return I.parse_json(r.choices[0].message.content or "")["graph"]
            except Exception as e:
                s = str(e).lower()
                if a == 4 or not any(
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
                        "json",
                        "no json",
                    )
                ):
                    return None
                time.sleep(min(30, 2**a * 2))


valid = lambda j: j["verdict"] in ("ok", "errors")


def polish(rec, m, rounds=2, patience=1, judge=None):
    """One run of the loop: judge -> repair -> gate -> judge. A repair is KEPT only if it passes the
    gate and the judge then reports FEWER errors. The run stops when the judge finds no error,
    when the rounds are used, or after `patience` failed rounds in a row (no valid repair,
    unchanged, or rejected). patience=1 is the cheap first pass; the sentences the runs disagree on
    get more rounds and patience 2. -> {"final", "rounds" (the log), "judge_errors" (at the end)}"""
    judge = judge or m.glm.judge
    sid, text = rec["sent_id"], rec["text"]
    cur = normalise(rec["start"], text, sid)
    j = judge(text, cur)
    log = []
    fails = 0
    for rd in range(rounds):
        if not valid(j) or not j["errors"]:
            break
        issues = B.gate(cur, text)
        cand = None
        for _ in range(3):
            raw = m.repair(text, cur, j["errors"], issues)  # the judge's errors are the feedback
            if not raw:
                break
            try:
                c = normalise(raw, text, sid)
            except Exception:
                issues = ["decode_error"]
                continue
            p = B.gate(c, text)
            if not p:
                cand = c
                break
            issues = p
        if cand is None or cand == cur:
            log.append(
                {"round": rd + 1, "result": "no_valid_repair" if cand is None else "unchanged"}
            )
            fails += 1
            if fails >= patience:
                break
            continue
        jc = judge(text, cand)
        if valid(jc) and len(jc["errors"]) < len(j["errors"]):
            log.append(
                {
                    "round": rd + 1,
                    "result": "accepted",
                    "before": len(j["errors"]),
                    "after": len(jc["errors"]),
                }
            )
            cur, j = cand, jc
            fails = 0
        else:
            log.append(
                {
                    "round": rd + 1,
                    "result": "rejected",
                    "before": len(j["errors"]),
                    "after": len(jc["errors"]) if valid(jc) else None,
                }
            )
            fails += 1
            if fails >= patience:
                break
    return {"final": cur, "rounds": log, "judge_errors": len(j["errors"]) if valid(j) else 99}


def flat(g):
    return re.sub(r"\s+", " ", g).strip()


_SM_LOCK = (
    threading.Lock()
)  # the smatch module keeps global state and is NOT thread safe (a threaded run gave wrong numbers)


def f1(pairs):
    import smatch

    tm = tt = tg = 0
    per = []
    for a, b in pairs:
        with _SM_LOCK:
            # smatch caches by node mapping only, not by graph pair, and clears it only in
            # score_amr_pairs: without this every pair inherits matches from the previous ones
            # (inflated scores)
            smatch.match_triple_dict.clear()
            m, t, g = smatch.get_amr_match(flat(a), flat(b), sent_num=1)
        tm += m
        tt += t
        tg += g
        per.append(smatch.compute_f(m, t, g)[2] if t and g else 0.0)
    return (
        round(smatch.compute_f(tm, tt, tg)[2], 4),
        round(sum(per) / len(per), 4),
        sum(1 for (a, b) in pairs if flat(a) == flat(b)),
    )
