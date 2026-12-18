"""Fix v2-gate issues in model output with the school-server GLM, the way the v2 agents worked:
frame lookup given up front, small edits only, the gate run after every try, up to 3 tries.

    set -a; . ./.env; set +a
    venv/bin/python dataset/code/v2/glm_fix.py ITEMS.jsonl OUT.jsonl [--max-tokens 500000] [--workers 4]

ITEMS: one sentence per line {uid, text, graph, issues}. OUT: one line per sentence with the
accepted graph (or none), every try, the edits and GLM's reasons, and the tokens used. Resumable.

Edits GLM may return (JSON): change a concept; rename the relation of one existing edge; set or
delete an attribute (:aspect, :refer-number, :mode ...). It can not add or remove nodes or edges.
A result is ACCEPTED only if: the gate issues after are a strict subset of the issues before (fewer,
none new), every node and every edge between nodes is still there (only labels change), no
:modal-strength value changes, and only nodes named in an issue or their direct neighbours change.
"""

import argparse
import json
import logging
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import penman
from penman.models.noop import model as NOOP

logging.disable(logging.CRITICAL)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "dataset/code/improve"))
import check_v2 as G  # noqa: E402

V1 = G.V1
FR = {}
for line in open(ROOT / "propbank/data/frames.jsonl"):
    r = json.loads(line)
    FR.setdefault(r["lemma"], []).append(r)

RULES = """You fix ONE sentence graph of Uniform Meaning Representation (UMR, PENMAN notation) so that it passes a checker.
You get the sentence, the graph, the checker's issues and the PropBank rolesets of the words involved.
Fix only the reported issues, with the smallest change; keep everything else exactly as it is.

Rules of our standard:
- An event concept is lemma-NN with a roleset id that exists in the list given. Choose the sense whose meaning fits THE SENTENCE (not just the roles). If no roleset of the lemma fits, or the lemma has none, write lemma-00.
- Numbered roles (:ARG0..:ARG5) must be roles of that roleset. If the argument is in the sentence but the role is not in the roleset, either choose the sense where that role fits the meaning, or relabel the edge with the right role of the sense, or with a non-core relation that says what it is: :temporal :duration :frequency :place :direction :path :goal :source :extent :manner :instrument :companion :purpose :cause :condition :concession :mod :possessor :part :topic :medium :example (there is no :beneficiary: use the frame's role).
- Allowed non-core relations are ONLY those listed above plus :age :group :ord :unit :scale :range :value :li :polite :other-role :name :opN and the date roles inside date-entity.
- Every event node (any lemma-NN, lemma-00, abstract predicate like have-role-91) has exactly one :aspect: state (states, abstract predicates, stative verbs), habitual (repeated/generic: every, usually, simple present of a dynamic verb), activity (ongoing, no end: progressive), endeavor (ended without completion, explicit: 'for an hour', stop + -ing), performance (completed or bounded event, default for past/future single events), process (a noun that names an event).
- No :aspect on non-events (and, or, but-91, contrast-91, person, thing, nouns). :modal-strength only beside :aspect.
- :refer-number singular is not written on nouns (only plural is written), except on person/thing from pronouns.
- Abstract predicates allowed: have-91 belong-91 exist-91 have-place-91 have-mod-91 have-role-91 have-org-role-92 have-rel-role-92 identity-91 have-degree-91 have-quant-91 include-91 rate-entity-91 but-91 contrast-91 unexpected-co-occurrence-91.

Answer with JSON only:
{"edits": [
  {"op": "concept", "var": "<variable>", "to": "<new concept>", "why": "<short reason>"},
  {"op": "relabel", "source": "<var>", "role": ":ARGn", "target": "<var or value>", "to": ":newrole", "why": "..."},
  {"op": "set_attr", "var": "<var>", "role": ":aspect", "value": "<value>", "why": "..."},
  {"op": "del_attr", "var": "<var>", "role": ":refer-number", "why": "..."}
]}
Edges are given as source -> target in meaning direction (the checker's view): an edge written in the graph as (t / ... :ARG1-of (s / ...)) is source s, role :ARG1, target t.
If an issue should not be fixed (the checker is wrong), leave it out and say why in an edit-free answer: {"edits": [], "note": "..."}."""


def lemma_of(c):
    return c.rsplit("-", 1)[0] if re.search(r"-\d\d$", c) else c


def frames_text(graph, issues):
    g = penman.decode(graph)
    inst = {v: c for v, _, c in g.instances()}
    want = set()
    for i in issues:
        for c in re.findall(r"[a-z][\w-]*-\d\d", i):
            want.add(lemma_of(c))
    if any(i.startswith(("aspect_", "role_not_allowed")) for i in issues):
        want |= {lemma_of(c) for c in inst.values() if isinstance(c, str) and re.search(r"-\d\d$", c) and not c.endswith(("-91", "-92"))}
    out = []
    for lem in sorted(want):
        found = False
        for v in dict.fromkeys([lem, lem.replace("-", "_"), lem.replace("_", "-")]):
            for r in FR.get(v, [])[:10]:
                roles = "; ".join(f"{k}: {d}" for k, d in r["roles_detail"].items())
                out.append(f"{r['frame_id']} ({r['name']}): {roles}")
                found = True
        if not found:
            out.append(f"{lem}: NO roleset in the inventory (use {lem}-00 for an event)")
    return "\n".join(out) or "(none needed)"


def edges_text(graph):
    g = penman.decode(graph)
    inst = {v: c for v, _, c in g.instances()}
    lines = []
    for s, r, t in g.edges():
        lines.append(f"{s} ({inst.get(s)}) {r} {t} ({inst.get(t)})")
    return "\n".join(lines)


def implicated(graph, issues):
    g = penman.decode(graph)
    inst = {v: c for v, _, c in g.instances()}
    names = {x for i in issues for x in i.split(":")[1:]}
    core = {v for v, c in inst.items() if c in names}
    core |= {v for v, _, x in g.attributes() if str(x) in names}  # aspect_value:polite -> the node with :aspect polite
    asp = {v for v, r, _ in g.attributes() if r == ":aspect"}
    if any(i.startswith("aspect_") for i in issues):
        core |= {v for v, c in inst.items() if V1.is_event(c) and v not in asp}
        core |= {v for v, c in inst.items() if v in asp and not V1.is_event(c)}
    if any(i.startswith(("role_not_allowed", "v11_", "duplicate", "mode_", "quant_", "value_", "name_", "date_", "degree_", "person_", "number_", "polarity_")) for i in issues):
        core |= set(inst)  # issue names a role or value, not a node: any node may be the one
    near = set(core)
    for s, _, t in g.edges():
        if s in core or t in core:
            near |= {s, t}
    return near


def _nodes(n):
    yield n
    for _, t in n[1]:
        if isinstance(t, tuple):
            yield from _nodes(t)


def apply(graph, edits):
    tree = penman.parse(graph)
    nodes = {n[0]: n for n in _nodes(tree.node)}
    touched = set()
    for e in edits:
        op = e.get("op")
        if op == "concept":
            v = e["var"]
            n = nodes[v]
            n[1][:] = [("/", e["to"]) if r == "/" else (r, t) for r, t in n[1]]
            touched.add(v)
        elif op == "relabel":
            s, role, t, to = e["source"], e["role"], str(e["target"]), e["to"]
            done = False
            if s in nodes:
                br = nodes[s][1]
                for i, (r, x) in enumerate(br):
                    tx = x[0] if isinstance(x, tuple) else x
                    if r == role and str(tx) == t:
                        br[i] = (to, x)
                        done = True
                        break
            if not done and t in nodes:
                br = nodes[t][1]
                for i, (r, x) in enumerate(br):
                    tx = x[0] if isinstance(x, tuple) else x
                    if r == role + "-of" and tx == s:
                        br[i] = (to + "-of", x)
                        done = True
                        break
            if not done:
                raise ValueError(f"edge not found: {s} {role} {t}")
            touched |= {s, t}
        elif op == "set_attr":
            v, role, val = e["var"], e["role"], str(e["value"])
            br = nodes[v][1]
            idx = [i for i, (r, _) in enumerate(br) if r == role]
            if idx:
                br[idx[0]] = (role, val)
            else:
                at = next((i for i, (r, _) in enumerate(br) if role == ":aspect" and r in (":modal-strength", ":mode")), len(br))
                br.insert(at, (role, val))
            touched.add(v)
        elif op == "del_attr":
            v, role = e["var"], e["role"]
            br = nodes[v][1]
            br[:] = [(r, t) for r, t in br if r != role]
            touched.add(v)
        else:
            raise ValueError(f"unknown op {op}")
    return penman.format(tree, indent=-1), touched


def safe(old, new, touched, allowed):
    a, b = penman.decode(old), penman.decode(new)
    if {v for v, _, _ in a.instances()} != {v for v, _, _ in b.instances()}:
        return "a node was added or removed"
    ea = sorted((s, t) for s, _, t in a.edges())
    eb = sorted((s, t) for s, _, t in b.edges())
    if ea != eb:
        return "an edge between nodes was added or removed"
    ma = {(v, x) for v, r, x in a.attributes() if r == ":modal-strength"}
    mb = {(v, x) for v, r, x in b.attributes() if r == ":modal-strength"}
    if ma != mb:
        return "a :modal-strength value changed"
    if touched - allowed:
        return f"changed nodes not named in an issue: {sorted(touched - allowed)}"
    return None


def parse_json(raw):
    m = re.search(r"\{.*\}", raw, re.S)
    return json.loads(m.group(0)) if m else {"edits": []}


def run_one(chat, it):
    graph0, issues0 = it["graph"], sorted(it["issues"])
    allowed = implicated(graph0, issues0)
    base = (f"Sentence: {it['text']}\n\nGraph:\n{graph0}\n\nEdges (source role target, meaning direction):\n"
            f"{edges_text(graph0)}\n\nRolesets:\n{frames_text(graph0, issues0)}\n\nChecker issues: {', '.join(issues0)}")
    msgs = [{"role": "system", "content": RULES}, {"role": "user", "content": base}]
    tries, best = [], None
    for k in range(3):
        try:
            raw = chat(msgs)
        except Exception as e:  # server failure: stop this item
            tries.append({"error": str(e)[:200]})
            break
        try:
            ans = parse_json(raw)
            edits = ans.get("edits", [])
            if not edits:
                tries.append({"edits": [], "note": ans.get("note", "")})
                break
            new, touched = apply(graph0, edits)
            issues1 = sorted(G.check(new))
            why = safe(graph0, new, touched, allowed)
            if not why and not set(issues1) < set(issues0):
                why = f"issues not reduced or new ones: {issues1}"
        except Exception as e:
            edits, new, issues1, why = locals().get("edits", []), None, None, f"edits could not be applied: {str(e)[:150]}"
        tries.append({"edits": edits, "issues_after": issues1, "rejected": why})
        if not why:
            best = {"graph": new, "issues_after": issues1, "edits": edits}
            if not issues1:
                break
            graph_note = f"Accepted so far. Remaining issues: {', '.join(issues1)}. Give the COMPLETE list of edits again (all of them, applied to the ORIGINAL graph)."
        else:
            graph_note = f"Your edits were rejected: {why}. Give a corrected COMPLETE list of edits for the ORIGINAL graph."
        msgs += [{"role": "assistant", "content": raw}, {"role": "user", "content": graph_note}]
    return {"uid": it["uid"], "doc_id": it["doc_id"], "issues_before": issues0,
            "accepted": best is not None, **({"graph": best["graph"], "issues_after": best["issues_after"],
                                              "edits": best["edits"]} if best else {}), "tries": tries}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items")
    ap.add_argument("out")
    ap.add_argument("--max-tokens", type=int, default=500_000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--effort", default="low")
    a = ap.parse_args()
    import llm_providers as LP

    chat = LP.Glm(effort=a.effort, max_out=6000)
    items = [json.loads(line) for line in open(a.items)]
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(line)["uid"] for line in open(a.out)}
    todo = [it for it in items if it["uid"] not in done]
    lock = threading.Lock()
    stop = [False]

    def work(it):
        if stop[0]:
            return
        before = dict(chat.tok)
        res = run_one(chat, it)
        res["tokens_approx"] = (chat.tok["in"] - before["in"]) + (chat.tok["out"] - before["out"])
        with lock:
            with open(a.out, "a") as f:
                f.write(json.dumps(res, ensure_ascii=False) + "\n")
            used = chat.tok["in"] + chat.tok["out"]
            print(f"{res['uid']} accepted={res['accepted']} tokens so far {used}", flush=True)
            if used >= a.max_tokens:
                stop[0] = True

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, todo))
    print(json.dumps(chat.tok))


if __name__ == "__main__":
    main()
