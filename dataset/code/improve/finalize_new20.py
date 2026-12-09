"""Free clean-up of the judged Phase 1 graphs (no model). Input: out/growth/merged3_new20.json (+
prepared_new20.jsonl = start graphs, start_phase1.jsonl = all 524 sentences).
  1 nonevent aspect: :aspect/:modal-strength on a node that is not an event (no sense id) is dropped
  (the gate's aspect_on_non_event)
  2 modal restore: an event with no :modal-strength gets the value it had in the start graph (same
  variable, else same concept when unique); events with no earlier value stay without (rule/GLM
  later)
  3 runaway: duplicate :polarity/:modal-strength edges on one node are collapsed
Writes data/new_docs/judge/final_<phase1|phase2>.jsonl (--phase 2 for the 40 documents) (all 524: graph, tier, status) and frame_changes_phase1.tsv (every sense change/removal/addition vs the parser start graph, for review).
"""

import collections, json, re, sys
from pathlib import Path
import penman

HERE = Path(__file__).resolve().parent
G = HERE.parents[1] / "data/work/growth"
OUT = HERE.parents[1] / "data/new_docs/judge"
sys.path.insert(0, str(HERE))
import frame_hints
import build_ours_gold as B, conform as K, judge as J
from check import is_event

S = K.S
inst = lambda g: {s: t for s, r, t in g.triples if r == ":instance"}


def fix(final, start, sid):
    g = penman.decode(final)
    i = inst(g)
    ch = collections.Counter()
    sg = penman.decode(start)
    si = inst(sg)
    smod = {s: t for s, r, t in sg.triples if r == ":modal-strength"}
    tr = []
    seen = set()
    for s, r, t in g.triples:
        if r in (":aspect", ":modal-strength") and not is_event(i.get(s)):
            ch["nonevent_attr"] += 1
            continue
        if r in (":modal-strength", ":polarity") and (s, r) in seen and r == ":modal-strength":
            ch["dup_modal"] += 1
            continue
        if r == ":polarity" and isinstance(t, str) and t.startswith(("s", "u")) is False and False:
            pass
        if r in (":modal-strength",):
            seen.add((s, r))
        tr.append((s, r, t))
    pol = collections.defaultdict(list)
    for x in tr:
        if x[1] == ":polarity":
            pol[x[0]].append(x)
    for v, xs in pol.items():
        if len(xs) > 1:
            keep = xs[0]
            tr = [x for x in tr if x[1] != ":polarity" or x[0] != v or x is keep]
            ch["dup_polarity"] += len(xs) - 1
    has = {s for s, r, t in tr if r == ":modal-strength"}
    byc = collections.defaultdict(list)
    for v, c in si.items():
        if v in smod:
            byc[c].append(smod[v])
    out = []
    for s, r, t in tr:
        out.append((s, r, t))
        if r == ":aspect" and s not in has and is_event(i.get(s)):
            val = (
                smod.get(s)
                if si.get(s) == i.get(s)
                else (byc[i[s]][0] if len(byc.get(i[s], [])) == 1 else None)
            )
            if val:
                out.append((s, ":modal-strength", val))
                ch["modal_restored"] += 1
    ng = penman.Graph(out, top=g.top)
    return S.C.canonicalise(penman.encode(ng), S.C.sent_no(sid))[0], ch


import argparse

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", type=int, default=1)
    ap.add_argument(
        "--merged",
        default=None,
        help="merged json in out/growth (default merged3_new20 / merged_new40)",
    )
    A = ap.parse_args()
    SPLIT, TAG = ("new20", "phase1") if A.phase == 1 else ("new40", "phase2")
    MERGED = A.merged or ("merged3_new20.json" if A.phase == 1 else "merged_new40.json")
    prep = {json.loads(l)["sent_id"]: json.loads(l) for l in open(G / f"prepared_{SPLIT}.jsonl")}
    m = json.load(open(G / MERGED))
    allr = [json.loads(l) for l in open(OUT / f"start_{TAG}.jsonl")]
    tot = collections.Counter()
    st = collections.Counter()
    rows = []
    fr = []
    for r in allr:
        k = r["sent_id"]
        g = r["graph"]
        src = "parser+rules"
        if k in m:
            g, ch = fix(m[k]["final"], prep[k]["graph"], k)
            tot.update(ch)
            src = "judged"
        gate = B.gate(g, r["text"])
        hint = J.possessive_hints(r["text"], g)
        stt = (
            "gate_fail"
            if gate
            else ("hint" if hint else ("judge_errors" if k in m and m[k]["judge_errors"] else "ok"))
        )
        st[(src, stt)] += 1
        rows.append(
            {
                "sent_id": k,
                "doc_id": r["doc_id"],
                "text": r["text"],
                "graph": g,
                "source": src,
                "status": stt,
                "gate": gate,
                "judge_errors": m[k]["judge_errors"] if k in m else None,
            }
        )
        if k in m:
            c = lambda x: collections.Counter(re.findall(r"/ ([a-z0-9_-]+-\d\d)\b", x))
            a, b = c(r["graph"]), c(g)
            for x in a - b:
                fr.append((k, "gone", x, ",".join(sorted((b - a)))))
            for x in b - a:
                fr.append((k, "new", x, ""))
    with open(OUT / f"final_{TAG}.jsonl", "w") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    with open(OUT / f"frame_changes_{TAG}.tsv", "w") as f:
        f.write("sent_id\tchange\tframe\tnew_in_sentence\n")
        [f.write("\t".join(x) + "\n") for x in fr]
    print("fixes:", dict(tot))
    print("status by source:", {f"{a}/{b}": n for (a, b), n in sorted(st.items())})
    ev = sum(x["graph"].count(":aspect") for x in rows)
    mo = sum(x["graph"].count(":modal-strength") for x in rows)
    print("events", ev, "with modal", mo)
    print(
        "remaining gate kinds:",
        collections.Counter(p.split(":")[0] for x in rows for p in x["gate"]).most_common(6),
    )
