"""Stage A of the v2 workflow: one review packet per document.

    venv/bin/python dataset/code/v2/make_packets.py SENTENCES.jsonl OUTDIR d0011 d0017 ...

A packet holds what a reviewer needs for one document: every sentence with its text, graph,
v1.1 gate issues, flags and the cues found by rules (hedges, habitual words, copulas, speech),
plus the raw passages missing from the document (restore candidates) and the sentences that look
like source holes. Reviewers read OUR_GUIDELINES.md (v1.1) beside it.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from check_v2 import check, flags  # noqa: E402

HEDGE = re.compile(r"\b(may|might|could|can|should|must|would|probably|possibly|perhaps|maybe|likely|unlikely|seem\w*|appear\w*|suggest\w*|reportedly|allegedly|believe\w*|think\w*|expect\w*|hope\w*|plan\w*|want\w*|if|unless|whether)\b", re.I)
HABIT = re.compile(r"\b(always|usually|often|sometimes|never|every|each|daily|weekly|generally|typically|regularly|tend\w*|used to|whenever)\b", re.I)
SPEECH = re.compile(r"\b(said|says|told|tells|asked|added|replied|explained|stated|announced|claimed|according to)\b", re.I)
HOLE = re.compile(r"\s,|,\s*,|\(\s*\)|\"\s*\"|\b(the|a|an|of|and|called|poet|than|as|from|of up to)\s*[,.;)]|\band and\b|\b(of|to|from) (and|or|with)\b")
REVIEWED_SETS = {"new20"}


def cues(text, graph):
    out = {}
    for name, rx in (("hedge", HEDGE), ("habitual", HABIT), ("speech", SPEECH)):
        found = sorted({m.group(0).lower() for m in rx.finditer(text)})
        if found:
            out[name] = found
    cop = re.findall(r"/ (identity-91|have-mod-91|have-role-91|have-org-role-92|have-rel-role-92)\b", graph)
    if cop:
        out["copula"] = sorted(set(cop))
    return out


FRAMES = {}


def frames_for(graphs):
    """Rolesets of every lemma that appears as a sense id (or -00) in the graphs."""
    if not FRAMES:
        for line in open(ROOT / "propbank/data/frames.jsonl"):
            r = json.loads(line)
            FRAMES.setdefault(r["lemma"], []).append(
                f"{r['frame_id']} ({r['name']}): " + "; ".join(f"{k} {v}" for k, v in r["roles_detail"].items()))
    lemmas = set()
    for g in graphs:
        for c in re.findall(r"/ ([a-z][a-z_\-]*?)-\d\d\b", g):
            if not re.search(r"-9[12]$", c + "-00"):
                lemmas.add(c)
    return {lem: FRAMES[lem] for lem in sorted(lemmas) if lem in FRAMES}


def main(src, outdir, docs):
    rows = [json.loads(line) for line in open(src)]
    missing = [json.loads(line) for line in open(Path(src).parent / "missing_pieces.jsonl")] \
        if (Path(src).parent / "missing_pieces.jsonl").exists() else []
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for d in docs:
        sents = [r for r in rows if r["doc_id"] == d]
        packet = {
            "doc_id": d,
            "sentences": [
                {
                    "sent_id": r["sent_id"],
                    "text": r["text"],
                    "graph": r["graph"],
                    "gate_v11": check(r["graph"]),
                    "flags": flags(r["graph"], r["text"]),
                    "cues": cues(r["text"], r["graph"]),
                    "text_changes": r.get("text_changes", []),
                    "possible_source_hole": bool(HOLE.search(r["text"])),
                }
                for r in sents
            ],
            "restore_candidates": [m for m in missing if m["doc_id"] == d],
            "frames": frames_for([r["graph"] for r in sents]),
        }
        (out / f"{d}.json").write_text(json.dumps(packet, ensure_ascii=False, indent=1))
        n_gate = sum(bool(s["gate_v11"]) for s in packet["sentences"])
        print(f"{d}: {len(sents)} sentences, {n_gate} failing the gate, "
              f"{len(packet['restore_candidates'])} restore candidates")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
