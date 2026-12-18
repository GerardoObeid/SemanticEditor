"""The quality sample of the v2 sentence level: a random, reproducible sample for a person.

    venv/bin/python dataset/code/v2/quality_sample.py [N_AUTO] [N_JUDGED]   (default 20 20, seed 0)

Part A: sentences whose change went in on its own (wave1, wave2: gate + verifier + sure + close).
Part B: sentences decided by the judge (accept, fix or reject), from monitor.jsonl.
Both show the text, the graph before the revision and the FINAL graph from v2/sentences.jsonl
(after every later step), so the person judges what the dataset now contains. Sampled half from
the old documents (wave1) and half from the new ones (wave2). Writes
dataset/data/v2/review/quality_sample.md and quality_sample.ids.json (to count the verdicts).
"""

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "dataset/data/v2"


def main(n_auto=20, n_judged=20):
    final = {}
    for line in open(V2 / "sentences.jsonl"):
        r = json.loads(line)
        final[(r["doc_id"], r["source_id"])] = r
    random.seed(0)
    auto, judged = [], []
    for wave, src in (("wave1", "old98/phase0.jsonl"), ("wave2", "new102/phase0.jsonl")):
        before = {json.loads(l)["sent_id"]: json.loads(l) for l in open(V2 / src)}
        mon = [json.loads(l) for l in open(V2 / "work" / wave / "monitor.jsonl")]
        judged_ids = {m.get("sent_id") for m in mon}
        applied = [json.loads(l) for l in open(V2 / "work" / wave / "applied.jsonl")]
        cands = [r for r in applied if "auto" in r.get("v2_changes", []) and r["sent_id"] not in judged_ids]
        for r in random.sample(cands, n_auto // 2):
            f = final.get((r["doc_id"], r["sent_id"]))
            if f:
                auto.append((wave, r["sent_id"], f, before[r["sent_id"]]["graph"], None))
        mon = [m for m in mon if m["kind"] == "repair"]
        for m in random.sample(mon, n_judged // 2):
            f = final.get((m["doc_id"], m["sent_id"]))
            if f:
                judged.append((wave, m["sent_id"], f, m["old"], m))
    out = ["# Quality sample of the v2 sentence graphs (40)\n",
           "For each sentence: is the FINAL graph right (it says what the sentence says, under the rules)? "
           "Tick one box. The old graph is there to see what changed. Part A went in on its own; part B was "
           "decided by the judge. Half of each part is from the old documents, half from the new.\n"]
    ids = []
    for part, items in (("A", auto), ("B", judged)):
        out.append(f"## {part}. " + ("Changes that went in on their own\n" if part == "A" else "Judge decisions\n"))
        for i, (wave, sid, f, old, m) in enumerate(items, 1):
            ids.append({"item": f"{part}-{i}", "sent_id": f["sent_id"], "source_id": sid, "wave": wave})
            head = f"### {part}-{i}: {f['sent_id']} ({'old' if wave == 'wave1' else 'new'} document)"
            if m:
                head += f" - judge: {m['decision'].replace('judge ', '')}"
            out.append(head + f"\n> {f['text']}\n")
            if m:
                out.append(f"**Held because:** {', '.join(m.get('held', []))}. **Judge:** {m.get('judge_reason', '')}\n")
            out.append(f"<details><summary>graph before the revision</summary>\n\n```\n{old}\n```\n</details>\n")
            out.append(f"**Final graph:**\n```\n{f['graph']}\n```\n")
            out.append("[ ] right  [ ] wrong  [ ] note: \n")
    (V2 / "review" / "quality_sample.md").write_text("\n".join(out))
    (V2 / "review" / "quality_sample.ids.json").write_text(json.dumps(ids, indent=1))
    print(f"{len(auto)} + {len(judged)} items -> {V2 / 'review' / 'quality_sample.md'}")


if __name__ == "__main__":
    main(*(int(x) for x in sys.argv[1:3]))
