"""Prompt builder for experiment 05: guideline text + retrieved shots + the sentence to parse.
Nothing here calls a model. Shots come only from the train split of the cell's source."""

import hashlib
import os
import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "00_common"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import config  # noqa: E402
import guidelines  # noqa: E402
import sets  # noqa: E402

INSTRUCTION = (
    "You convert one English sentence into its sentence-level UMR graph in PENMAN notation. "
    "Answer with the graph only: no explanation, no code fence. "
    "Variable names are the sentence number plus a letter prefix, as in the examples.")
N_SHOTS = 5
EMBED_MODEL = "BAAI/bge-base-en-v1.5"

# cell -> (guideline file or None, shot pool name, test set name)
CELLS = {
    "ours-5": (guidelines.G_OURS, "ours_train"),
    "official-5": (guidelines.G_OFFICIAL, "release_gold_train"),
    "noguide-5": (None, "ours_train"),
}
TESTS = {"T-ours": sets.t_ours, "T-release": sets.t_release}
POOLS = {"ours_train": sets.ours_train,
         "release_gold_train": lambda: [r for r in sets.release_train() if r.get("tier") == "gold"]}


def template_hash():
    return hashlib.sha256((INSTRUCTION + str(N_SHOTS) + EMBED_MODEL + Path(__file__).read_text()).encode()).hexdigest()


_MODEL = []


def _embed(texts):
    if not _MODEL:
        from sentence_transformers import SentenceTransformer
        _MODEL.append(SentenceTransformer(EMBED_MODEL, device="cpu"))
    return _MODEL[0].encode(texts, normalize_embeddings=True, batch_size=64, show_progress_bar=False)


def shots_for(pool_name, queries, cache_dir):
    """Nearest N_SHOTS train sentences per query (cosine on bge-base), ties by train order. Cached."""
    pool = POOLS[pool_name]()
    path = Path(cache_dir) / f"emb_{pool_name}.pkl"
    if path.exists():
        pool_vec = pickle.loads(path.read_bytes())
    else:
        pool_vec = _embed([r["text"] for r in pool])
        path.write_bytes(pickle.dumps(pool_vec))
    q = _embed([r["text"] for r in queries])
    out = []
    for i, row in enumerate(queries):
        sims = pool_vec @ q[i]
        order = sorted(range(len(pool)), key=lambda j: (-float(sims[j]), j))
        picked = [pool[j] for j in order if pool[j]["text"] != row["text"]][:N_SHOTS]
        out.append(picked[::-1])           # most similar last, closest to the question
    return out


def build(cell, row, shots):
    guide_path, _ = CELLS[cell]
    parts = [INSTRUCTION]
    if guide_path is not None:
        parts.append("=== GUIDELINES ===\n" + guidelines.read(guide_path))
    if shots:
        parts.append("=== EXAMPLES ===\n" + "\n\n".join(f"Sentence: {s['text']}\nGraph:\n{s['graph']}" for s in shots))
    parts.append(f"=== TASK ===\nSentence: {row['text']}\nGraph:")
    return "\n\n".join(parts)


def subset(rows, n=60, seed=config.SEED):
    """n sentences spread over ALL documents: shuffle each document's sentences (seeded), then take one per
    document in turns until n. Keeps document ids for the document bootstrap. n=0 keeps everything."""
    import random
    if not n or n >= len(rows):
        return rows
    rng = random.Random(seed)
    by_doc = {}
    for r in rows:
        by_doc.setdefault(r["doc_id"], []).append(r)
    queues = {d: rng.sample(v, len(v)) for d, v in sorted(by_doc.items())}
    order = sorted(queues)
    rng.shuffle(order)
    picked = []
    while len(picked) < n and any(queues.values()):
        for d in order:
            if queues[d] and len(picked) < n:
                picked.append(queues[d].pop())
    keep = {r["uid"] for r in picked}
    return [r for r in rows if r["uid"] in keep]


# ---- batched prompts (free tier allows ~20 requests a day: 10 sentences per request)
INSTRUCTION_BATCH = (
    "You convert English sentences into their sentence-level UMR graphs in PENMAN notation. "
    "You get several numbered sentences. For each one, write a line '=== k ===' (k is its number) followed by its graph. "
    "Answer with these blocks only: no explanation, no code fence. Variable names are the sentence number plus a letter prefix, as in the examples.")
SHOTS_PER_SENTENCE_IN_BATCH = 2
MAX_SHOTS_BATCH = 20


def batch_shots(per_sentence_shots):
    """Union of the nearest SHOTS_PER_SENTENCE_IN_BATCH train sentences of every sentence of the batch (dedup, capped)."""
    seen, out = set(), []
    for shots in per_sentence_shots:
        for s in shots[-SHOTS_PER_SENTENCE_IN_BATCH:][::-1]:
            if s["uid"] not in seen:
                seen.add(s["uid"])
                out.append(s)
    return out[:MAX_SHOTS_BATCH]


def build_batch(cell, rows, shots):
    guide_path, _ = CELLS[cell]
    parts = [INSTRUCTION_BATCH]
    if guide_path is not None:
        parts.append("=== GUIDELINES ===\n" + guidelines.read(guide_path))
    if shots:
        parts.append("=== EXAMPLES ===\n" + "\n\n".join(f"Sentence: {s['text']}\nGraph:\n{s['graph']}" for s in shots))
    parts.append("=== TASK ===\n" + "\n".join(f"Sentence {k}: {r['text']}" for k, r in enumerate(rows, 1)))
    return "\n\n".join(parts)


def split_batch(output, n):
    """{k: graph} from '=== k ===' blocks; a missing block is simply absent (scored as an empty graph)."""
    import re
    out, cur, buf = {}, None, []
    for line in output.splitlines():
        m = re.match(r"^\s*===\s*(\d+)\s*===\s*$", line)
        if m:
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur, buf = int(m.group(1)), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return {k: v for k, v in out.items() if 1 <= k <= n}
