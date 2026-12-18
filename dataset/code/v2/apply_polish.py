"""Apply the v3 polish (2026-12-13) to dataset/data/v3/reviewed/sentences.jsonl. Backup: sentences.before_polish.jsonl.

    venv/bin/python dataset/code/v2/apply_polish.py

Sources (dataset/data/v3/reviewed/polish/):
- out_a.jsonl, out_b.jsonl: Sonnet fixes of the validator findings that needed a decision (missing
  :aspect, repeated relations, numbered roles with a bare number, missing dates), each checked by
  hand in this session; only graphs that differ from v3 are applied.
- loops.jsonl (fix_loops.py, rule N1a) and loops_manual_out.jsonl (Sonnet, loops through three or
  more nodes): every loop broken.
- :li fix (N8 clarified): "Repeat steps 6 & 7 / 9 & 10" are step numbers, not list markers:
  `:li 6` -> `:ord (ordinal-entity :value 6)`, aligned to the number.
Every applied graph must pass the v2 gate and have no loop; each sentence records `v3_changes`.
"""

import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import check_v2 as G  # noqa: E402
import fix_loops as L  # noqa: E402

V3 = ROOT / "dataset/data/v3/reviewed"
P = V3 / "polish"
LI = {"d0294-s025": [("6", 4), ("7", 6)], "d0294-s033": [("9", 4), ("10", 6)]}


def read(p):
    return [json.loads(line) for line in open(p)] if p.exists() else []


def main():
    rows = read(V3 / "sentences.jsonl")
    by = {r["sent_id"]: r for r in rows}
    new = {}
    for p in ("out_a.jsonl", "out_b.jsonl"):
        for r in read(P / p):
            if r["graph"] != by[r["sent_id"]]["graph"]:
                new[r["sent_id"]] = (r["graph"], {"fix": "validator_finding", "detail": "; ".join(r.get("changes", []))})
    for r in read(P / "loops.jsonl"):
        if not r["manual"]:
            new[r["sent_id"]] = (r["graph"], {"fix": "loop_N1a", "detail": "dropped " + ", ".join(r["dropped"])})
    for r in read(P / "loops_manual_out.jsonl"):
        if r["graph"] != by[r["sent_id"]]["graph"] and not L.has_loop(r["graph"]):
            new[r["sent_id"]] = (r["graph"], {"fix": "loop_N1a", "detail": "dropped " + ", ".join(r.get("dropped", [])) + " | " + r.get("why", "")})
    for sid, items in LI.items():
        s = by[sid]
        g = s["graph"]
        n = int(sid.split("-s")[1])
        for k, (num, tok) in enumerate(items):
            var = f"s{n}o" if k == 0 else f"s{n}o{k + 1}"
            assert f"({var} " not in g
            g, c = re.subn(rf":li {num}(?=\))", f":ord ({var} / ordinal-entity\n                :value {num})", g, count=1)
            assert c == 1, (sid, num)
            s["alignment"][var] = [tok, tok]
        new[sid] = (g, {"fix": "li_to_ord", "detail": "step numbers are :ord ordinal-entity, not list markers (N8 clarified)"})
    bad = {sid: G.check(g) for sid, (g, _) in new.items() if G.check(g) or L.has_loop(g)}
    assert not bad, bad
    Path(V3 / "history" / "sentences.before_polish.jsonl").parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(V3 / "sentences.jsonl", V3 / "history" / "sentences.before_polish.jsonl")
    for sid, (g, ch) in new.items():
        by[sid]["graph"] = g
        by[sid].setdefault("v3_changes", []).append(ch)
    with open(V3 / "sentences.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"applied {len(new)} sentences; loops left in v3: {sum(L.has_loop(r['graph']) for r in rows)}")


if __name__ == "__main__":
    main()
