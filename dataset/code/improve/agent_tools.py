"""Tools for a light agent (Haiku) that repairs sentence graphs. Three commands, no model call, no
key:
tasks  [--n 12]                 write data/v1/fix/agent_tasks.jsonl: sentences of data/v1 whose gate failure is role_not_in_frame (the agent's work list)
frame  <frame-or-lemma> ...     PropBank index: senses, their roles, related frames (local FAISS,
same as frame_hints)
try    <sent_id> <graph-file>   test a candidate graph: gate, no node dropped (an :ARGn may move to a non-core relation), modal not lost, sense kept unless --frame, Smatch to the current graph >= 0.80. ACCEPT appends it to data/v1/fix/agent_accepted.jsonl
apply                           write the accepted graphs into the versioned copies data/v1 (backup
.bak_agent); the originals and frozen_40_v0 are never touched
  venv/bin/python -B dataset/code/improve/agent_tools.py <command> ..."""

import json, re, sys, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(DG / "code/gate"))
FILES = [
    ("data/v1/new20/final_phase1.jsonl", "sent_id"),
    ("data/v1/new40/final_phase2.jsonl", "sent_id"),
] + [(f"data/v1/old40/{s}.jsonl", "uid") for s in ("train", "dev", "ours_test")]
FIX = DG / "data/v1/fix"
TASKS = FIX / "agent_tasks.jsonl"
ACC = FIX / "agent_accepted.jsonl"


def rows():
    for f, k in FILES:
        for l in open(DG / f):
            r = json.loads(l)
            yield f, r[k], r


cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "tasks":
    import check

    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 10**6
    out = []
    hints = {}
    jv = FIX / "judge_verdicts.jsonl"
    if jv.exists():
        for l in open(jv):
            x = json.loads(l)
            hints[x["sent_id"]] = x.get("better") or ""
    for f, sid, r in rows():
        iss = check.check(r["graph"])
        if (
            iss and not any(x == "umr_unknown" for x in iss) and len(out) < n
        ):  # umr-unknown needs a decision (wh-words): not here
            out.append(
                {
                    "sent_id": sid,
                    "text": r["text"],
                    "graph": r["graph"],
                    "problems": iss,
                    "judge_hint": hints.get(sid, ""),
                }
            )
    FIX.mkdir(exist_ok=True)
    open(TASKS, "w").write("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out))
    print(len(out), "tasks ->", TASKS)
elif cmd == "frame":
    import frame_hints

    for a in sys.argv[2:]:
        frame = a if re.search(r"-\d\d$", a) else a + "-01"
        print("\n".join(frame_hints.hints(f"(a / {frame})")) or f"{a}: nothing")
elif cmd == "try":
    import repair_loop as R, build_ours_gold as B

    sid, gf = sys.argv[2], sys.argv[3]
    old = text = None
    for f, s, r in rows():
        if s == sid:
            old, text = r["graph"], r["text"]
    if old is None:
        sys.exit(f"{sid} not found")
    try:
        c = R.normalise(open(gf).read(), text, sid)
    except Exception as e:
        sys.exit(f"REJECT: cannot parse the graph ({str(e)[:100]})")
    p = B.gate(c, text)
    if p:
        sys.exit("REJECT: gate " + str(p))
    frames = lambda g: set(re.findall(r"/ ([a-z0-9_-]+-\d\d)\b", g))
    args = lambda g: len(re.findall(r":ARG\d", g))
    modal = lambda g: g.count(":modal-strength")
    varsof = lambda g: set(re.findall(r"\((\w+) /", g)) | set(
        re.findall(r"\s(s\d+\w*)(?=[\s)])", g)
    )
    nodes = lambda g: len(re.findall(r"\((\w+) /", g))
    if nodes(c) < nodes(old):
        sys.exit(
            f"REJECT: nodes dropped ({nodes(old)} before, {nodes(c)} now): every participant must stay in the graph, under some role"
        )
    changed = frames(old) - frames(c)
    if changed and "--frame" not in sys.argv:
        sys.exit(
            f"REJECT: sense changed {sorted(changed)}. Allowed only if the sentence meaning clearly fits the new sense: rerun with --frame as a last argument (it is flagged for review)"
        )
    if modal(c) < modal(old):
        sys.exit("REJECT: a :modal-strength was lost")
    import collections, penman

    dup = lambda g: {
        k
        for k, v in collections.Counter(
            (a, r) for a, r, t in penman.decode(g).triples if re.fullmatch(r":ARG\d", r)
        ).items()
        if v > 1
    }
    if dup(c) - dup(old):
        sys.exit(
            f"REJECT: the same :ARGn is used twice on one node {sorted(dup(c) - dup(old))} (give each participant its own role or a non-core relation)"
        )
    if R.flat(c) == R.flat(old):
        sys.exit("REJECT: no change")
    try:
        sm = R.f1([(c, old)])[0]
    except Exception:
        # the CURRENT graph is not parsable by smatch (malformed): the gate result is the only check
        sm = None
    if sm is not None and sm < 0.80:
        sys.exit(f"REJECT: too different from the current graph (Smatch {sm}, need 0.80)")
    open(ACC, "a").write(
        json.dumps(
            {
                "sent_id": sid,
                "graph": c,
                "smatch_old_new": sm,
                "frame_changed": sorted(changed) if changed else [],
            },
            ensure_ascii=False,
        )
        + "\n"
    )
    print(
        f"ACCEPT (Smatch {sm}{' not measurable: current graph malformed' if sm is None else ''}); saved"
    )
elif cmd == "apply":
    acc = {}
    held = (
        set(json.load(open(FIX / "agent_held.json")))
        if (FIX / "agent_held.json").exists()
        else set()
    )
    for l in open(ACC):
        x = json.loads(l)
        if x["sent_id"] not in held:
            acc[x["sent_id"]] = x["graph"]
    print(len(acc), "graphs to write;", len(held), "held back for review")
    import build_ours_gold as B

    for f, k in FILES:
        p = DG / f
        recs = [json.loads(l) for l in open(p)]
        n = 0
        for r in recs:
            if r[k] in acc:
                r["graph"] = acc[r[k]]
                r["gate"] = B.gate(r["graph"], r["text"])
                r["agent_v1"] = True
                n += 1
        if n:
            shutil.copy(p, str(p) + ".bak_agent")
            open(p, "w").write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs))
            print(f, n, "graphs written")
else:
    print(__doc__)
