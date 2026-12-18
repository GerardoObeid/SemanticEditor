"""Prompts that ask for SEVERAL edits at once, with the ordered list of steps (truth for the splitter).

    venv/bin/python -m graph_editing.cli.make_multistep_dataset              # dry run
    EURECOM_LLM_KEY=... venv/bin/python -m graph_editing.cli.make_multistep_dataset --live [--calls 40]

One call = one excerpt + a random choice of 2 or 3 different actions (data/actions.json) -> ~10 prompts, each
combining them. Connectors vary on purpose (and, then, also, no connector, a new sentence, 'it' pointing at
the previous step). Output: data/multistep_dataset.jsonl, each row
  {prompt, steps: [{action, label, text, sentence_id}], doc, split, excerpt, ...}
`text` is the part of the prompt that carries that step, so a splitter can be scored on boundaries too.
"""

import argparse
import concurrent.futures as cf
import json
import os
import random

from graph_editing.cli import make_action_dataset as M

OUT = M.DATA / "multistep_dataset.jsonl"
SKIP = {"ask_clarify"}

SYSTEM = """You write test prompts for a text editor. A user looks at a short document and asks the editor, in ONE message, for {k} different changes at once. You are given the numbered excerpt and the {k} actions, in this order:
{actions}
Write {n} different messages. Each message must ask for all {k} changes, in that order of meaning (the order of the words may follow it).
Rules:
- Vary how the changes are joined: 'and', 'then', 'also', a semicolon, two short sentences, no connector at all, or the second one pointing at the first ('...and make it shorter').
- Most changes must NOT name the action: describe the problem or the fact, as a real person talks. Vary register and length (6 to 40 words in total).
- Each change must make sense for the excerpt. Give for every change the exact words of the message that carry it ("text", copied from the message, in order, not overlapping) and the sentence number it targets ("sentence", null if none).
Answer ONLY a JSON list: [{{"prompt": "...", "steps": [{{"text": "...", "sentence": <number or null>}}, ...]}}]  (steps in the same order as the actions)"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--calls", type=int, default=40)
    ap.add_argument("--per-call", type=int, default=10)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--append", action="store_true")
    A = ap.parse_args()
    spec = json.load(open(M.DATA / "actions.json"))
    acts = [a for a in spec["actions"] if a["id"] not in SKIP]
    docs = M.load_docs()
    ids = sorted(docs)
    rng = random.Random(A.seed)
    jobs = []
    for _ in range(A.calls):
        d = ids[rng.randrange(len(ids))]
        start, ex = M.excerpt(docs[d], rng)
        jobs.append((d, start, ex, rng.sample(acts, 2 if rng.random() < 0.6 else 3)))

    def build(job):
        d, start, ex, chosen = job
        lines = "\n".join(
            f"{i + 1}. {a['id']} - {a['meaning']} (people say: {a['implicit']})"
            for i, a in enumerate(chosen)
        )
        text = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(ex))
        return SYSTEM.format(k=len(chosen), actions=lines, n=A.per_call), "Excerpt:\n" + text

    print(f"{len(jobs)} calls, ~{len(jobs) * A.per_call} prompts")
    if not A.live:
        s, u = build(jobs[0])
        print(s + "\n\n" + u)
        return
    key = os.environ.get("EURECOM_LLM_KEY")
    if not key:
        raise SystemExit("EURECOM_LLM_KEY is not set in this shell")
    base = os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1")

    def run(job):
        s, u = build(job)
        for _ in range(3):
            try:
                return job, M.ask(base, key, s, u, timeout=300)
            except Exception:
                continue
        return job, None

    kept = dropped = 0
    with open(OUT, "a" if A.append else "w") as f, cf.ThreadPoolExecutor(A.workers) as pool:
        for job, rows in pool.map(run, jobs):
            d, start, ex, chosen = job
            for r in rows or []:
                try:
                    p, st = r["prompt"].strip(), r["steps"]
                    ok = len(st) == len(chosen) and all(s["text"] in p for s in st)
                    pos = [p.find(s["text"]) for s in st]
                    ok = ok and pos == sorted(pos)  # the parts appear in the order of the steps
                except Exception:
                    ok = False
                if not ok:
                    dropped += 1
                    continue
                steps = []
                for a, s in zip(chosen, st):
                    n = s.get("sentence")
                    good = isinstance(n, int) and 1 <= n <= len(ex)
                    steps.append(
                        {
                            "action": a["id"],
                            "label": a["label"],
                            "text": s["text"],
                            "sentence_id": f"{d}-s{start + n:03d}" if good else None,
                        }
                    )
                f.write(
                    json.dumps(
                        {
                            "prompt": p,
                            "steps": steps,
                            "doc": d,
                            "split": M.split_of(d),
                            "excerpt_start": start,
                            "excerpt": ex,
                        }
                    )
                    + "\n"
                )
                kept += 1
    print(
        f"{kept} kept, {dropped} dropped (wrong number of steps, text not in the prompt, or out of order) -> {OUT}"
    )


if __name__ == "__main__":
    main()
