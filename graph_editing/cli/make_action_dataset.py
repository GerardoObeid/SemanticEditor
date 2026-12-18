"""Labelled prompts for the action taxonomy (data/actions.json), written by an LLM in bulk.

    venv/bin/python -m graph_editing.cli.make_action_dataset              # dry run: counts and one sample prompt
    EURECOM_LLM_KEY=... venv/bin/python -m graph_editing.cli.make_action_dataset --live [--excerpts 12]

One call = one action x one excerpt of a real document (up to 8 consecutive sentences) -> ~12 prompts.
The model sees the excerpt, so a prompt can point at the text without naming the action. The target
sentence number is part of the answer, so the dataset also trains "which sentence".
Explicitness is mixed on purpose (explicit / implicit / statement / indirect): the hard cases are the
ones where the action is not named. Documents are split by a hash of their id (train / heldout never
share a document). Key: environment variable only (EURECOM_LLM_KEY, optional EURECOM_LLM_URL).
Output: data/action_dataset.jsonl
"""

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import random
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(__file__).resolve().parents[1] / "data"
SENTENCES = ROOT / "dataset" / "data" / "v2" / "sentences.jsonl"
MODEL = "glm-5.3-flash"
EXCERPT = 8
PER_CALL = 20
VERIFY_BATCH = 40

SYSTEM = """You write test prompts for a text editor. A user looks at a short document and asks the editor, in one short message, to change it. You are given the document excerpt (numbered sentences), ONE action, and how people ask for it. Write {n} different user messages that need exactly that action.
Rules:
- Mix the styles: {mix}.
- Most messages must NOT name the action. Describe the problem, the goal or the fact, the way a real person talks. Never use the action's technical name.
- Vary length (3 to 20 words), register (casual, formal, rushed, polite) and what the message points at (a word of the text, an idea, a position like 'the second paragraph', or nothing precise).
- Each message must make sense for the excerpt, and the right sentence must be findable from it. Give that sentence number as "sentence" (null if the action is about the whole document).
- Do not copy sentences from the excerpt unless the style is a bare statement.
Answer ONLY a JSON list: [{{"prompt": "...", "style": "explicit|implicit|statement|indirect", "sentence": <number or null>}}]"""

USER = """Action: {id} - {meaning}
How people ask for it without naming it: {implicit}

Excerpt:
{excerpt}"""


def load_docs():
    docs = {}
    for line in open(SENTENCES):
        r = json.loads(line)
        docs.setdefault(r["doc_id"], []).append(r["text"])
    return {d: s for d, s in docs.items() if len(s) >= 4}


def split_of(doc):
    return "heldout" if int(hashlib.sha1(doc.encode()).hexdigest(), 16) % 5 == 0 else "train"


def excerpt(sents, rng):
    k = min(EXCERPT, len(sents))
    start = rng.randrange(0, len(sents) - k + 1)
    return start, sents[start : start + k]


def jobs(actions, docs, per_action, seed=0):
    rng = random.Random(seed)
    ids = sorted(docs)
    for a in actions:
        for i in range(per_action):
            d = ids[rng.randrange(len(ids))]
            start, ex = excerpt(docs[d], rng)
            yield a, d, start, ex


def ask(base, key, system, user, timeout=60):
    body = {
        "model": MODEL,
        "temperature": 0.9,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    text = json.load(urllib.request.urlopen(req, timeout=timeout))["choices"][0]["message"][
        "content"
    ]
    text = text[text.find("[") : text.rfind("]") + 1]
    return json.loads(text)


VERIFY = """You check labelled test prompts for a text editor. For each numbered item you get the document excerpt, the user message and the action it should need. Action: {id} - {meaning}
Answer ONLY a JSON list with the numbers of the items whose message does NOT clearly need that action for that excerpt (it needs another action, it is ambiguous, or it makes no sense). [] if all fit."""


def verify(base, key, path, by_id, workers):
    """Second pass: another call per batch drops the examples that do not clearly fit their action."""
    rows = [json.loads(l) for l in open(path)]
    batches = []
    for aid in by_id:
        mine = [i for i, r in enumerate(rows) if r["action"] == aid]
        for k in range(0, len(mine), VERIFY_BATCH):
            batches.append((aid, mine[k : k + VERIFY_BATCH]))

    def run(b):
        aid, idx = b
        text = "\n\n".join(
            f"{n + 1}. excerpt: {' | '.join(rows[i]['excerpt'])}\n   message: {rows[i]['prompt']}"
            for n, i in enumerate(idx)
        )
        for _ in range(3):
            try:
                return idx, ask(base, key, VERIFY.format(**by_id[aid]), text)
            except Exception:
                continue
        return idx, None  # the server did not answer: these rows stay unchecked, not 'fine'

    bad, unchecked = set(), set()
    with cf.ThreadPoolExecutor(workers) as pool:
        for idx, nums in pool.map(run, batches):
            if nums is None:
                unchecked |= set(idx)
                continue
            bad |= {idx[n - 1] for n in nums if isinstance(n, int) and 1 <= n <= len(idx)}
    with open(path, "w") as f:
        for i, r in enumerate(rows):
            f.write(json.dumps({**r, "verified": None if i in unchecked else i not in bad}) + "\n")
    print(
        f"{len(unchecked)} unchecked (no answer); verified: {len(rows) - len(bad) - len(unchecked)} kept, {len(bad)} flagged (kept in the file with verified=false)"
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--excerpts", type=int, default=12, help="calls per action")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument(
        "--verify-only", action="store_true", help="only the second pass, on the existing file"
    )
    ap.add_argument("--only", default="", help="comma list of action ids")
    A = ap.parse_args()
    spec = json.load(open(DATA / "actions.json"))
    actions = [a for a in spec["actions"] if not A.only or a["id"] in A.only.split(",")]

    def mix_of(a):
        keep = a.get("styles") or list(spec["explicitness"])
        return "; ".join(f"{k} = {spec['explicitness'][k]}" for k in keep)

    if A.verify_only:
        key = os.environ.get("EURECOM_LLM_KEY")
        if not key:
            raise SystemExit("EURECOM_LLM_KEY is not set in this shell")
        base = os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1")
        verify(
            base,
            key,
            DATA / "action_dataset.jsonl",
            {a["id"]: a for a in spec["actions"]},
            A.workers,
        )
        return
    docs = load_docs()
    work = list(jobs(actions, docs, A.excerpts))
    print(
        f"{len(actions)} actions x {A.excerpts} excerpts = {len(work)} calls, ~{len(work) * PER_CALL} prompts"
    )

    def prompts(job):
        a, d, start, ex = job
        text = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(ex))
        return SYSTEM.format(n=PER_CALL, mix=mix_of(a)), USER.format(excerpt=text, **a)

    if not A.live:
        s, u = prompts(work[0])
        print("\n--- sample call ---\n" + s + "\n\n" + u)
        return
    key = os.environ.get("EURECOM_LLM_KEY")
    if not key:
        raise SystemExit(
            "EURECOM_LLM_KEY is not set in this shell (export it; it is never written to disk)"
        )
    base = os.environ.get("EURECOM_LLM_URL", "https://llm.tools.eurecom.fr/v1")
    out = DATA / "action_dataset.jsonl"
    done = fail = 0

    def run(job):
        a, d, start, ex = job
        s, u = prompts(job)
        for _ in range(3):
            try:
                return job, ask(base, key, s, u, timeout=180)
            except Exception:
                continue
        return job, None

    with open(out, "w") as f, cf.ThreadPoolExecutor(A.workers) as pool:
        for job, rows in pool.map(run, work):
            a, d, start, ex = job
            if not rows:
                fail += 1
                continue
            for r in rows:
                if not isinstance(r, dict) or not str(r.get("prompt", "")).strip():
                    continue
                n = r.get("sentence")
                ok = isinstance(n, int) and 1 <= n <= len(ex)
                f.write(
                    json.dumps(
                        {
                            "action": a["id"],
                            "prompt": r["prompt"].strip(),
                            "style": r.get("style"),
                            "doc": d,
                            "sentence_id": f"{d}-s{start + n:03d}" if ok else None,
                            "excerpt_start": start,
                            "excerpt": ex,
                            "split": split_of(d),
                        }
                    )
                    + "\n"
                )
            done += 1
    print(f"{done} calls ok, {fail} failed -> {out}")
    verify(base, key, out, {a["id"]: a for a in spec["actions"]}, A.workers)


if __name__ == "__main__":
    main()
