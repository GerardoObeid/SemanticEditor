"""Start graphs for NEW documents (growth batches): the v1 LoRA model's graph
(results/<run>/<split>_live.jsonl) -> rules (conform.py) -> corrector gpt-4.1-mini with the amended
rules.
Falls back to the A8 graph (+rules) when the model gave no valid graph. Writes
out/growth/prepared_<batch>.jsonl (resumable). Measured on the 105 held-out sentences with gold:
A8+rules 0.633, A8+rules+corrector 0.656, v1+rules 0.695, v1+rules+corrector 0.697 (Smatch micro
F1).
  UMR_LLM_LIVE=1 venv/bin/python dataset/code/history/growth_start.py --run results/v1_growth --split g_batch1 --live --cap 3
"""

import argparse, json, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2].parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "improve"))
import conform as K

S = K.S
ap = argparse.ArgumentParser()
ap.add_argument("--run", required=True)
ap.add_argument("--split", required=True)
ap.add_argument("--live", action="store_true")
ap.add_argument("--cap", type=float, default=3.0)
ap.add_argument("--workers", type=int, default=8)
a = ap.parse_args()
last = {}
for l in open(HERE.parents[1] / "data/parse_v2/ledger.jsonl"):
    r = json.loads(l)
    last[r["sent_id"]] = r
pred = (
    {json.loads(l)["uid"]: json.loads(l) for l in open(ROOT / a.run / f"{a.split}_live.jsonl")}
    if (ROOT / a.run / f"{a.split}_live.jsonl").exists()
    else {json.loads(l)["uid"]: json.loads(l) for l in open(Path(a.run) / f"{a.split}_live.jsonl")}
)
out = HERE.parents[1] / "data/work/growth" / f"prepared_{a.split}.jsonl"
out.parent.mkdir(parents=True, exist_ok=True)
done = {json.loads(l)["sent_id"] for l in open(out)} if out.exists() else set()
todo = [u for u in sorted(pred) if u not in done]
print(f"{len(pred)} sentences, {len(done)} done, {len(todo)} to do, cap ${a.cap}")
if not a.live:
    print("dry run")
    sys.exit()
client = S.Client()
lock = threading.Lock()
tot = [0.0, 0]


def work(u):
    if tot[0] >= a.cap:
        return
    t = last[u]["text"]
    n = S.C.sent_no(u)
    src = "v1" if pred[u]["constrained"] else "a8"
    g0 = K.conform(pred[u]["constrained"] or last[u]["graph"], t, n)[0]
    try:
        c = S.process({"sent_id": u, "doc_id": last[u]["doc_id"], "text": t, "graph": g0}, client)
        g = K.conform(c["graph"], t, n)[0] if c.get("graph") else g0
        usd = c.get("usd", 0)
        st = c.get("status")
    except Exception as e:
        g, usd, st = g0, 0, "error"
    with lock:
        tot[0] += usd
        tot[1] += 1
        with open(out, "a") as f:
            f.write(
                json.dumps(
                    {
                        "sent_id": u,
                        "doc_id": last[u]["doc_id"],
                        "text": t,
                        "graph": g,
                        "start_graph": g0,
                        "source": src,
                        "corrector": st,
                        "usd": usd,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
        if tot[1] % 50 == 0:
            print(f"  {tot[1]}/{len(todo)} ${tot[0]:.3f}", flush=True)


with ThreadPoolExecutor(a.workers) as ex:
    list(ex.map(work, todo))
print(f"done {tot[1]}, spent ${tot[0]:.3f}")
