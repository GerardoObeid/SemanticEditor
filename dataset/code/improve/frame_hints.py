"""Frame hints for the review files: for every event node of a graph, what the PropBank index offers
(no model call, local FAISS + lemma map).

  hints(graph) -> list of text lines:
    - the current sense with the meaning of its roles, or "not in the index";
    - the other senses of the same lemma (lemma_map.jsonl), each with its name and role list;
    - related frames by meaning (FAISS neighbours of the lemma alone: telephone-01 for call,
      fascinate-01 for fascinated).
A test showed that ranking the senses by similarity to the whole sentence is not reliable (right for
'play the piano' and 'received a call',
wrong for 'play outside'), so the senses are listed in index order and NOT ranked: the reviewer
decides.
macOS: faiss must be imported BEFORE torch (segfault otherwise); this module does it first and the
model is loaded on the first call only.
"""

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import faiss  # noqa: F401  (must come before torch)
import re, sys
from pathlib import Path
import penman

ROOT = Path(__file__).resolve().parents[3]
_R = [None]


def retriever():
    if _R[0] is None:
        sys.path.insert(0, str(ROOT / "propbank"))
        import io, contextlib
        import retriever as T

        with contextlib.redirect_stdout(io.StringIO()):  # the class prints loading messages
            _R[0] = T.PropBankRetriever(
                jsonl_path=ROOT / "propbank/data/frames.jsonl",
                faiss_path=ROOT / "propbank/data/frames.faiss",
                lemma_map_path=ROOT / "propbank/data/lemma_map.jsonl",
                device="cpu",
            )
    return _R[0]


def short(s, n=46):
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def event_nodes(graph):
    """-> [(variable, concept)] of the nodes that carry a PropBank-style sense (not -91/-92 abstract
    predicates)."""
    try:
        g = penman.decode(graph)
    except Exception:
        return []
    seen, out = set(), []
    for s, r, c in g.triples:
        if (
            r == ":instance"
            and isinstance(c, str)
            and re.search(r"-\d\d$", c)
            and not c.endswith(("-91", "-92"))
            and c not in seen
        ):
            seen.add(c)
            out.append((s, c))
    return out


def hints(graph):
    R = retriever()
    lines = []
    for var, c in event_nodes(graph):
        lemma = c[:-3]
        cur = R.frames_by_id.get(c)
        senses = []
        stems = (
            [lemma[:-2], lemma[:-1]]
            if lemma.endswith("ed")
            else (
                [lemma[:-3], lemma[:-3] + "e"]
                if lemma.endswith("ing")
                else [lemma[:-1]] if lemma.endswith("s") else []
            )
        )
        for key in dict.fromkeys([lemma, lemma.replace("-", "_"), lemma.replace("-", " ")] + stems):
            for f in R.get_candidate_frames_for_word(key):
                if f["frame_id"] not in [x["frame_id"] for x in senses]:
                    senses.append(f)
        if cur:
            roles = "; ".join(
                f"{k} {short(v, 32)}" for k, v in (cur.get("roles_detail") or {}).items()
            )
            lines.append(f"  {var} {c}: {short(cur['name'], 60)} | {roles}")
        else:
            lines.append(
                f"  {var} {c}: "
                + ("lemma-00, no sense chosen" if c.endswith("-00") else "NOT in the index")
            )
        others = [f for f in senses if f["frame_id"] != c][:8]
        if others:
            lines.append(
                "      other senses: "
                + "; ".join(
                    f"{f['frame_id']} {short(f['name'])} [{','.join(f['roles_list'])}]"
                    for f in others
                )
            )
        elif not cur:
            lines.append("      no frame of this lemma in the lemma map")
        ids = {f["frame_id"] for f in senses} | {c}
        rel = [
            f
            for _, f in R.query(lemma.replace("-", " "), top_k=8)
            if f["frame_id"] not in ids and f["lemma"] != lemma
        ][:3]
        if rel:
            lines.append(
                "      related: "
                + "; ".join(f"{f['frame_id']} {short(f['name'], 36)}" for f in rel)
            )
    return lines or ["  (no event frames in this graph)"]


if __name__ == "__main__":
    g = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "(s1f / fascinated-00 :ARG0 (p / person) :ARG1 (c / call-01 :ARG1 p) :aspect state)"
    )
    print("\n".join(hints(g)))
