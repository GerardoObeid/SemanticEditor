"""Gate-only repair with the school-server GLM (free budget, counted in tokens). For the sentences
of final_<phase>.jsonl that still fail the gate: ONE repair call at a time with the gate problems as
feedback (no judge).
A repair is accepted ONLY if (1) it passes the gate, (2) every frame concept of the old graph is
still there, (3) no :ARGn edge and no :modal-strength value is lost. Otherwise the sentence stays as
it is (review list).
Tokens (prompt+completion as reported by the server) are counted and the run stops at --max-tokens. Resumable. Writes data/new_docs/judge/glm_repair_<phase>.jsonl; apply_glm() merges it into final_<phase>.jsonl.
    set -a; . ./.env; set +a; UMR_LLM_LIVE=1 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE venv/bin/python dataset/code/improve/gate_repair_glm.py --phase 2 --live --max-tokens 600000 [--limit 10]
"""

import argparse, json, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "data/new_docs/judge"
sys.path.insert(0, str(HERE))
import frame_hints
import build_ours_gold as B, repair_loop as R, judge as I

ap = argparse.ArgumentParser()
ap.add_argument("--phase", type=int, default=2)
ap.add_argument("--live", action="store_true")
ap.add_argument("--max-tokens", type=int, default=600000)
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--workers", type=int, default=3)
ap.add_argument("--reasoning", default="low")
A = ap.parse_args()
TAG = f"phase{A.phase}"
fin = OUT / f"final_{TAG}.jsonl"
out = OUT / f"glm_repair_{TAG}.jsonl"
frames = lambda g: sorted(re.findall(r"/ ([a-z0-9_-]+-\d\d)\b", g))
n_args = lambda g: len(re.findall(r":ARG\d", g))
n_modal = lambda g: g.count(":modal-strength")
rows = [json.loads(l) for l in open(fin)]
done = {json.loads(l)["sent_id"] for l in open(out)} if out.exists() else set()
todo = sorted(
    [r for r in rows if r["status"] == "gate_fail" and r["sent_id"] not in done],
    key=lambda r: len(r["graph"]),
)
if A.limit:
    todo = todo[: A.limit]
print(f"{len(todo)} to do, {len(done)} done, token cap {A.max_tokens}")
if not A.live:
    print("dry run")
    sys.exit()
frame_hints.hints("(a / run-02 :ARG0 (b / person))")
m = R.Model(A.reasoning, A.reasoning)
lock = threading.Lock()
tok = [0, 0, 0]  # prompt, completion, calls


def call(msgs):
    for a in range(5):
        try:
            r = m.glm.c.chat.completions.create(
                model=I.GLM_MODEL,
                messages=msgs,
                temperature=0,
                max_tokens=8000,
                extra_body={"reasoning_effort": A.reasoning},
            )
            with lock:
                tok[0] += r.usage.prompt_tokens
                tok[1] += r.usage.completion_tokens
                tok[2] += 1
            return I.parse_json(r.choices[0].message.content or "")["graph"]
        except Exception as e:
            if a == 4:
                return None
            time.sleep(min(30, 2**a * 2))


def work(r):
    if tok[0] + tok[1] >= A.max_tokens:
        return
    old, text, sid = r["graph"], r["text"], r["sent_id"]
    issues = B.gate(old, text)
    res = "no_valid_repair"
    new = None
    for _ in range(2):
        raw = call(
            [
                {"role": "system", "content": R.SYSTEM},
                {"role": "user", "content": R.repair_msg(text, old, [], issues)},
            ]
        )
        if not raw:
            break
        try:
            c = R.normalise(raw, text, sid)
        except Exception:
            continue
        p = B.gate(c, text)
        if p:
            issues = p
            continue
        if frames(old) != frames(c) and set(frames(old)) - set(frames(c)):
            res = "rejected_frame_lost"
        elif n_args(c) < n_args(old):
            res = "rejected_arg_lost"
        elif n_modal(c) < n_modal(old):
            res = "rejected_modal_lost"
        else:
            new, res = c, "accepted"
            break
    with lock:
        with open(out, "a") as f:
            f.write(
                json.dumps(
                    {"sent_id": sid, "result": res, "graph": new, "gate_before": B.gate(old, text)},
                    ensure_ascii=False,
                )
                + "\n"
            )


with ThreadPoolExecutor(A.workers) as ex:
    list(ex.map(work, todo))
print(f"tokens prompt {tok[0]} completion {tok[1]} total {tok[0] + tok[1]} calls {tok[2]}")
