"""Experiment 05 runner. DRY RUN by default: builds every prompt, estimates tokens, makes NO call.
A real run needs --go, --cap (USD), --model, the two prices per million tokens and --key-env
(the NAME of the environment variable holding the key; its value is never printed or stored).

    venv/bin/python comparison/05_gemini/run.py --test T-ours                     # dry run
    venv/bin/python comparison/05_gemini/run.py --test T-ours --limit 20 --split dev  # pilot size
    venv/bin/python comparison/05_gemini/run.py --test T-ours --go --cap 5 --model <name> \
        --price-in <usd/M> --price-out <usd/M> --key-env <VARNAME>
"""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prompt as P  # noqa: E402  (also puts 00_common on the path)
import config  # noqa: E402
import sets  # noqa: E402

CHARS_PER_TOKEN = 4.0     # rough estimate only; the dry run is an estimate, not a measurement


def est_tokens(text):
    return len(text) / CHARS_PER_TOKEN


def call_gemini(model, key, text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = json.dumps({"contents": [{"parts": [{"text": text}]}],
                       "generationConfig": {"temperature": 0, "maxOutputTokens": 2048}}).encode()
    req = urllib.request.Request(url, body, {"Content-Type": "application/json", "x-goog-api-key": key})
    for wait in (0, 20, 60, 120):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or wait == 120:
                sys.exit(f"HTTP {e.code} from the API: {e.read()[:1500].decode(errors='replace')}")
    else:
        raise RuntimeError("rate limited")
    out = data["candidates"][0]["content"]["parts"][0]["text"]
    use = data.get("usageMetadata", {})
    return out, use.get("promptTokenCount", 0), use.get("candidatesTokenCount", 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", choices=list(P.TESTS), default="T-ours")
    ap.add_argument("--split", choices=["test", "dev"], default="test")
    ap.add_argument("--cells", nargs="*", default=list(P.CELLS))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--n", type=int, default=60, help="test sentences kept, by whole documents (0 = all)")
    ap.add_argument("--batch", type=int, default=1, help="sentences per request (free tier: 10)")
    ap.add_argument("--free", action="store_true", help="free-tier key: no dollars; needs --max-calls instead of --cap")
    ap.add_argument("--max-calls", type=int, default=0)
    ap.add_argument("--pause", type=float, default=6.0, help="seconds between calls")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--cap", type=float, default=0.0)
    ap.add_argument("--model", default="")
    ap.add_argument("--price-in", type=float, default=0.0)
    ap.add_argument("--price-out", type=float, default=0.0)
    ap.add_argument("--key-env", default="")
    a = ap.parse_args()

    out_dir = config.results_dir("05_gemini")
    rows = {"test": P.TESTS[a.test], "dev": sets.ours_dev if a.test == "T-ours" else sets.release_dev}[a.split]()
    rows = P.subset(rows, a.n) if a.split == "test" else rows
    rows = rows[:a.limit] if a.limit else rows
    plan, total_in, total_out = [], 0.0, 0.0
    for cell in a.cells:
        shots = P.shots_for(P.CELLS[cell][1], rows, out_dir)
        for i in range(0, len(rows), a.batch):
            chunk, sh = rows[i:i + a.batch], shots[i:i + a.batch]
            text = P.build(cell, chunk[0], sh[0]) if a.batch == 1 else P.build_batch(cell, chunk, P.batch_shots(sh))
            plan.append((cell, chunk, text))
            total_in += est_tokens(text)
            total_out += sum(est_tokens(r["graph"]) for r in chunk)
    per_cell = {}
    for cell, chunk, text in plan:
        d = per_cell.setdefault(cell, [0, 0.0])
        d[0] += 1
        d[1] += est_tokens(text)
    print(f"prompt template sha256 {P.template_hash()[:16]}  set {a.test}/{a.split}  sentences {len(rows)}")
    for cell, (n, t) in per_cell.items():
        print(f"  {cell:11s} calls {n:4d}  input tokens ~{t/1e6:.2f}M  (~{t/n:,.0f} per call)")
    cost = total_in / 1e6 * a.price_in + total_out / 1e6 * a.price_out
    print(f"  TOTAL input ~{total_in/1e6:.2f}M, output ~{total_out/1e6:.3f}M tokens (estimates); "
          + (f"projected cost ~${cost:.2f} at the prices given" if a.price_in else "no prices given: cost not computed"))
    if not a.go:
        print("DRY RUN: no call made.")
        return
    if a.free:
        if not (a.max_calls > 0 and a.model and a.key_env):
            sys.exit("--go --free needs --max-calls, --model and --key-env")
        a.cap, a.price_in, a.price_out = float("inf"), 0.0, 0.0
    elif not (a.cap > 0 and a.model and a.price_in and a.price_out and a.key_env):
        sys.exit("--go needs --cap, --model, --price-in, --price-out and --key-env (or --free with --max-calls)")
    if cost > a.cap:
        sys.exit(f"projected ~${cost:.2f} is above the cap ${a.cap:.2f}: nothing was called")
    key = os.environ.get(a.key_env)
    if not key:
        sys.exit(f"environment variable {a.key_env} is not set")
    cache_path = out_dir / f"calls_{a.model}.jsonl"
    cache = {}
    if cache_path.exists():
        for line in cache_path.read_text().splitlines():
            r = json.loads(line)
            cache[r["key"]] = r
    spent = sum((r["tin"] / 1e6 * a.price_in + r["tout"] / 1e6 * a.price_out) for r in cache.values())
    made = 0
    with open(cache_path, "a") as f:
        for cell, chunk, text in plan:
            k = hashlib.sha256(f"{a.model}|{text}".encode()).hexdigest()
            if k in cache:
                continue
            if a.free and made >= a.max_calls:
                sys.exit(f"max calls {a.max_calls} reached; rerun resumes from the cache")
            if spent >= a.cap:
                sys.exit(f"cap ${a.cap:.2f} reached (spent ${spent:.2f}); rerun resumes from the cache")
            out, tin, tout = call_gemini(a.model, key, text)
            made += 1
            time.sleep(a.pause)
            spent += tin / 1e6 * a.price_in + tout / 1e6 * a.price_out
            rec = {"key": k, "cell": cell, "uid": chunk[0]["uid"], "uids": [r["uid"] for r in chunk], "batch": a.batch, "set": a.test, "split": a.split, "model": a.model,
                   "date": time.strftime("%Y-%m-%d"), "template": P.template_hash(), "tin": tin, "tout": tout,
                   "output": out}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            cache[k] = rec
    print(f"done; spent ~${spent:.2f} of cap ${a.cap:.2f}")


if __name__ == "__main__":
    main()
