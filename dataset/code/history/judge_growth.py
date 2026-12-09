"""Judge + repair (azure_judge, GPT-5.4 mini) over the start graphs of a growth batch. Input
out/growth/prepared_<split>.jsonl (growth_start.py); output out/growth/judged_<split>.jsonl
(one record per sentence: start, final, rounds, judge_errors, gate problems left), resumable; tokens
and EUR logged in out/growth/judged_<split>.cost.json.
Measured on the 105 held-out sentences with gold: start 0.696 -> 0.737 (48 better, 12 worse), EUR
0.96.
  UMR_LLM_LIVE=1 venv/bin/python dataset/code/history/judge_growth.py --split g_batch1 --live --cap 6
"""

import argparse, json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "improve"))
import frame_hints as FH  # first: faiss before torch
import repair_loop as A, azure_judge as AJ

B = A.B
ap = argparse.ArgumentParser()
ap.add_argument("--split", required=True)
ap.add_argument("--live", action="store_true")
ap.add_argument("--cap", type=float, default=6.0)
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--model", default="GPT-5.4-mini")
ap.add_argument("--effort", default="low")
ap.add_argument("--docs", nargs="*")
ap.add_argument(
    "--second",
    action="store_true",
    help="second pass: start from judged_<split>.jsonl (the final graphs) and only where it is needed (gate failure, judge errors left, possessive hint); writes judged2_<split>.jsonl",
)
ap.add_argument(
    "--merged",
    default=None,
    help="a later pass: start from this merged json in out/growth (results of the earlier passes) and write judged<tag>_<split>.jsonl",
)
ap.add_argument("--tag", default="4")
ap.add_argument(
    "--third",
    action="store_true",
    help="third pass: start from merged_<split>.json (first + second pass results) and only where it is still needed; writes judged3_<split>.jsonl",
)
ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--patience", type=int, default=1)
a = ap.parse_args()
src = (
    HERE.parents[1]
    / "data/work/growth"
    / (f"judged_{a.split}.jsonl" if a.second else f"prepared_{a.split}.jsonl")
)
out = (
    HERE.parents[1]
    / "data/work/growth"
    / (f"judged2_{a.split}.jsonl" if a.second else f"judged_{a.split}.jsonl")
)
if a.third:
    out = HERE.parents[1] / "data/work/growth" / f"judged3_{a.split}.jsonl"
if a.merged:
    out = HERE.parents[1] / "data/work/growth" / f"judged{a.tag}_{a.split}.jsonl"
rows = (
    list(
        json.load(
            open(HERE.parents[1] / "data/work/growth" / (a.merged or f"merged_{a.split}.json"))
        ).values()
    )
    if (a.third or a.merged)
    else [json.loads(l) for l in open(src)]
)
if a.second or a.third or a.merged:
    import judge as _J

    rows = [{**r, "graph": r["final"]} for r in rows]
    rows = [
        r
        for r in rows
        if B.gate(r["graph"], r["text"])
        or r["judge_errors"] != 0
        or _J.possessive_hints(r["text"], r["graph"])
    ]
if a.docs:
    rows = [r for r in rows if r["doc_id"] in set(a.docs)]
done = {json.loads(l)["sent_id"] for l in open(out)} if out.exists() else set()
todo = [r for r in sorted(rows, key=lambda r: r["sent_id"]) if r["sent_id"] not in done]
print(f"{len(rows)} sentences, {len(done)} done, {len(todo)} to do, cap EUR {a.cap}")
if not a.live:
    print("dry run")
    sys.exit()
FH.hints(
    "(a / run-02 :ARG0 (b / person))"
)  # warm the frame index in the main thread (parallel first loads deadlock)
m = AJ.Model(a.model, a.effort)
lock = threading.Lock()
n = [0]
t0 = time.time()


def work(r):
    if m.usd >= a.cap:
        return
    try:
        res = A.polish(
            {
                "sent_id": r["sent_id"],
                "doc_id": r["doc_id"],
                "text": r["text"],
                "start": r["graph"],
            },
            m,
            a.rounds,
            a.patience,
        )
    except Exception as e:
        res = {
            "final": r["graph"],
            "rounds": [{"result": "error " + type(e).__name__}],
            "judge_errors": -1,
        }
    rec = {
        "sent_id": r["sent_id"],
        "doc_id": r["doc_id"],
        "text": r["text"],
        "start": r["graph"],
        "final": res["final"],
        "rounds": [x["result"] for x in res["rounds"]],
        "judge_errors": res["judge_errors"],
        "gate": B.gate(res["final"], r["text"]),
    }
    with lock:
        with open(out, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        n[0] += 1
        if n[0] % 20 == 0:
            print(
                f"  {n[0]}/{len(todo)} EUR {m.usd:.2f} | {(time.time() - t0) / 60:.1f} min",
                flush=True,
            )
            json.dump(
                {"tokens": m.tok, "eur": round(m.usd, 3), "model": a.model, "effort": a.effort},
                open(out.with_suffix(".cost.json"), "w"),
            )


with ThreadPoolExecutor(a.workers) as ex:
    list(ex.map(work, todo))
json.dump(
    {"tokens": m.tok, "eur": round(m.usd, 3), "model": a.model, "effort": a.effort},
    open(out.with_suffix(".cost.json"), "w"),
)
print(f"done {n[0]} | tokens {m.tok} | EUR {m.usd:.2f}")
