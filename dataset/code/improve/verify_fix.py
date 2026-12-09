"""Verify the audit findings, then fix ONLY the confirmed ones (GPT-5.4 mini via azure_judge).
Nothing is written into the original data: results go to data/v1/fix/.
stage verify: one call per sentence with findings (text + whole-document text + graph + findings). A
finding counts as CONFIRMED only if the model says 'real', quotes a fragment that is really in the
graph, and (for names) the check below agrees. 'unsure' = not confirmed.
stage repair: one call per sentence with confirmed findings (azure_judge.Model.repair: same prompt, frame index and conventions as the old repair loop). Accepted only if: gate passes, no frame lost (unless an R3 finding is confirmed), no :ARGn lost (unless R3/R6 confirmed), no modal value lost, Smatch(old,new) >= --min-smatch.
stage apply: writes versioned copies data/v1/<set>/... with the accepted graphs (originals and
frozen_40_v0 are never opened for writing) and a review TSV with before/after.
  set -a; . ./.env; set +a; UMR_LLM_LIVE=1 HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE venv/bin/python -B dataset/code/improve/verify_fix.py --set old40 --stage verify --docs d0025,d0163 --live --max-eur 0.3
"""

import argparse, collections, csv, json, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DG = HERE.parents[1]
sys.path.insert(0, str(HERE))
ap = argparse.ArgumentParser()
ap.add_argument("--set", required=True, choices=["new20", "new40", "old40"])
ap.add_argument("--stage", required=True, choices=["verify", "gate", "repair", "apply"])
ap.add_argument("--docs", default="")
ap.add_argument("--live", action="store_true")
ap.add_argument("--max-eur", type=float, default=0.5)
ap.add_argument("--workers", type=int, default=4)
ap.add_argument("--effort", default="medium")
ap.add_argument(
    "--base",
    default="orig",
    choices=["orig", "v1"],
    help="v1 = read the versioned copies in data/v1 (apply then rewrites them in place, keeping a .bak_iter backup)",
)
ap.add_argument("--tag", default="", help="suffix of the verify/repair files")
ap.add_argument("--audit-file", default="")
ap.add_argument("--allow-frame-change", action="store_true")
ap.add_argument("--min-smatch", type=float, default=0.80)
A = ap.parse_args()
J = DG / "data/new_docs/judge"
F = DG / "data/frozen_40_v0"
V1 = DG / "data/v1"
FIX = V1 / "fix"
FIX.mkdir(parents=True, exist_ok=True)
SRC = {
    "new20": [J / "final_phase1.jsonl"],
    "new40": [J / "final_phase2.jsonl"],
    "old40": [F / "train.jsonl", F / "dev.jsonl", F / "ours_test.jsonl"],
}
if A.base == "v1":
    SRC = {
        "new20": [V1 / "new20/final_phase1.jsonl"],
        "new40": [V1 / "new40/final_phase2.jsonl"],
        "old40": [V1 / "old40" / n for n in ("train.jsonl", "dev.jsonl", "ours_test.jsonl")],
    }
sid_of = lambda d: d.get("sent_id") or d["uid"]
rows = {}
for f in SRC[A.set]:
    for l in open(f):
        d = json.loads(l)
        rows[sid_of(d)] = d
doc_of = lambda sid: sid.split("-")[0]
by_doc = collections.defaultdict(list)
for s, d in rows.items():
    by_doc[doc_of(s)].append(s)
skey = lambda s: [int(x) for x in re.findall(r"\d+", s)]
for v in by_doc.values():
    v.sort(key=skey)
aud = DG / "data/v1/audit" / (A.audit_file or f"findings_{A.set}_azure.jsonl")
findings = collections.defaultdict(list)
if (
    A.stage == "gate"
):  # certain findings: what the current gate reports (umr_unknown is left for the hand assignment)
    sys.path.insert(0, str(DG / "code/gate"))
    import check as GC

    for s, d in rows.items():
        for i in GC.check(d["graph"]):
            if i != "umr_unknown":
                findings[s].append({"sent_id": s, "rule": "G", "node": i, "problem": "gate: " + i})
else:
    for l in open(aud):
        r = json.loads(l)
        for x in r["findings"] or []:
            if not x.get("sent_id"):
                continue
            x["rule"] = {
                "N": "R4",
                "P": "R2",
                "A": "R6",
                "R": "R6",
                "S": "R3",
                "C": "R5",
                "D": "R7",
            }.get(x.get("rule"), x.get("rule") or "R6")
            x["node"] = x.get("node", "")
            x["problem"] = x.get("problem", "")
            findings[x["sent_id"]].append(x)
sids = sorted(
    (s for s in findings if s in rows and (not A.docs or doc_of(s) in A.docs.split(","))), key=skey
)
vfile = FIX / f"verify_{A.set}{A.tag}.jsonl"
rfile = FIX / f"repair_{A.set}{A.tag}.jsonl"
flat = lambda g: re.sub(r"\s+", " ", g or "").strip()
lock = threading.Lock()

VSYS = """You are a strict second reviewer of one sentence-level UMR graph. Another reviewer reported possible errors; it can be wrong. Decide for EACH reported finding whether it is a TRUE error.
Answer "real" only if the sentence text (and the document text) plus the graph make the error unambiguous under these conventions; otherwise "not_real" (the graph is acceptable or it is a matter of taste) or "unsure".
Conventions of this standard (never count them as errors): phasal verbs (begin, stop, continue) may be event nodes; no say-01 wrapper unless the sentence has an overt speech verb; a title is not part of :name; :refer-number singular only on pronoun-derived nodes, plural on plural common nouns;
a noun naming an event has :aspect process (state if a state); ANY -91/-92 concept is a valid abstract predicate (event, :aspect state); unknown sense = lemma-00; :modal-strength sits on events beside :aspect; a possessive is :poss from the possessed node to the possessor;
approximate wording ('over 2000 m', 'about 3') may be more-than/approximately only if the text says so; do NOT ask for words that are semantically empty (articles, 'also', 'only', hedges that have no node in this standard).
For each finding give: "i" (its index), "verdict" (real|not_real|unsure), "evidence_graph" (an EXACT fragment copied from the graph that shows the error; empty only for missing content), "evidence_text" (exact words from the sentence), "type" (error kind), "where" (variable), "detail" (one line), "fix" (the minimal fix, one line).
Answer JSON only: {"verdicts":[...]}"""


def vmsg(sid):
    d = rows[sid]
    doc = "\n".join(f"{s}: {rows[s]['text']}" for s in by_doc[doc_of(sid)])
    fs = "\n".join(
        f"{i}. [{x['rule']}] {x['node']}: {x['problem']}" for i, x in enumerate(findings[sid])
    )
    return f"DOCUMENT TEXT:\n{doc}\n\nSENTENCE {sid}: {d['text']}\nGRAPH:\n{d['graph']}\n\nFINDINGS:\n{fs}"


names_ok = lambda g, text: all(
    re.sub(r"\W", "", o).lower() in re.sub(r"\W", "", text).lower()
    for o in re.findall(r':op\d+ "([^"]*)"', g)
)

import azure_judge as AZ

chat = AZ.Chat("GPT-5.4-mini", A.effort, 9000) if A.stage in ("verify", "repair") else None
over = lambda: chat is not None and chat.usd >= A.max_eur
print(
    f"{A.set} {A.stage}: {len(sids)} sentences with findings ({sum(len(findings[s]) for s in sids)} findings), cap EUR {A.max_eur}"
)
if not A.live and A.stage not in ("apply", "gate"):
    print("dry run (add --live)")
    sys.exit()

if A.stage == "gate":
    with open(vfile, "w") as fh:
        for s in sids:
            fh.write(
                json.dumps(
                    {
                        "sent_id": s,
                        "verdicts": [
                            {
                                "i": i,
                                "verdict": "real",
                                "rule": "G",
                                "confirmed": True,
                                "type": "gate",
                                "where": x["node"],
                                "detail": x["problem"],
                                "fix": "make the graph pass this gate check with the smallest change",
                            }
                            for i, x in enumerate(findings[s])
                        ],
                        "error": False,
                    }
                )
                + "\n"
            )
    print("gate findings written:", len(sids), "sentences")
    sys.exit()

if A.stage == "verify":
    done = {json.loads(l)["sent_id"] for l in open(vfile)} if vfile.exists() else set()

    def work(sid):
        if sid in done or over():
            return
        try:
            res = (
                json.loads(
                    chat(
                        [
                            {"role": "system", "content": VSYS},
                            {"role": "user", "content": vmsg(sid)},
                        ]
                    )
                ).get("verdicts")
                or []
            )
        except Exception as e:
            res = None
        out = []
        for x in res or []:
            try:
                f = findings[sid][int(x["i"])]
            except Exception:
                continue
            g = flat(rows[sid]["graph"])
            conf = x.get("verdict") == "real"
            if conf and x.get("evidence_graph") and flat(x["evidence_graph"]) not in g:
                conf = False
                x["downgraded"] = "evidence not in graph"
            if conf and f["rule"] == "R4" and names_ok(rows[sid]["graph"], rows[sid]["text"]):
                conf = False
                x["downgraded"] = "names are in the text"
            out.append({**x, "rule": f["rule"], "confirmed": conf})
        with lock:
            with open(vfile, "a") as fh:
                fh.write(
                    json.dumps(
                        {"sent_id": sid, "verdicts": out, "error": res is None}, ensure_ascii=False
                    )
                    + "\n"
                )

    with ThreadPoolExecutor(A.workers) as ex:
        list(ex.map(work, sids))
    V = [json.loads(l) for l in open(vfile)]
    allv = [x for r in V for x in r["verdicts"]]
    print(
        "verified sentences",
        len(V),
        "errors",
        sum(r["error"] for r in V),
        "| findings",
        len(allv),
        "confirmed",
        sum(x["confirmed"] for x in allv),
        dict(collections.Counter(x["verdict"] for x in allv)),
        f"EUR {chat.usd:.3f}",
    )

if A.stage == "repair":
    import build_ours_gold as B, repair_loop as R, frame_hints

    frame_hints.hints("(a / run-02 :ARG0 (b / person))")
    V = {json.loads(l)["sent_id"]: json.loads(l) for l in open(vfile)}
    done = {json.loads(l)["sent_id"] for l in open(rfile)} if rfile.exists() else set()
    frames = lambda g: set(re.findall(r"/ ([a-z0-9_-]+-\d\d)\b", g))
    n_args = lambda g: len(re.findall(r":ARG\d", g))
    n_modal = lambda g: g.count(":modal-strength")
    M = AZ.Model.__new__(AZ.Model)
    M.chat = chat
    M.glm = None
    todo = [
        s
        for s in sids
        if s in V and any(x["confirmed"] for x in V[s]["verdicts"]) and s not in done
    ]
    print(len(todo), "sentences with a confirmed finding to repair")

    def work(sid):
        if over():
            return
        d = rows[sid]
        old, text = d["graph"], d["text"]
        conf = [x for x in V[sid]["verdicts"] if x["confirmed"]]
        rules = {x["rule"] for x in conf}
        errs = [
            {
                "type": x.get("type"),
                "where": x.get("where"),
                "detail": x.get("detail"),
                "fix": x.get("fix"),
            }
            for x in conf
        ]
        res, new, sm = "no_valid_repair", None, None
        issues = B.gate(old, text)
        for _ in range(2):
            raw = M.repair(text, old, errs, issues)
            if not raw:
                break
            try:
                c = R.normalise(raw, text, sid)
            except Exception:
                continue
            p = B.gate(c, text)
            if p:
                issues = p
                continue
            if (
                frames(old) - frames(c)
                and "R3" not in rules
                and not (A.allow_frame_change and "G" in rules)
            ):
                res = "rejected_frame_lost"
            elif n_args(c) < n_args(old) and not rules & {"R3", "R6", "G"}:
                res = "rejected_arg_lost"
            elif n_modal(c) < n_modal(old):
                res = "rejected_modal_lost"
            elif flat(c) == flat(old):
                res = "no_change"
                break
            else:
                sm = R.f1([(c, old)])[0]
                if sm < A.min_smatch:
                    res = "rejected_big_change"
                else:
                    new, res = c, "accepted"
                    break
        with lock:
            with open(rfile, "a") as fh:
                fh.write(
                    json.dumps(
                        {
                            "sent_id": sid,
                            "result": res,
                            "smatch_old_new": sm,
                            "graph": new,
                            "confirmed": [
                                {k: x.get(k) for k in ("rule", "type", "where", "detail", "fix")}
                                for x in conf
                            ],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )

    with ThreadPoolExecutor(A.workers) as ex:
        list(ex.map(work, todo))
    Rr = [json.loads(l) for l in open(rfile)]
    print(dict(collections.Counter(r["result"] for r in Rr)), f"EUR {chat.usd:.3f}")

if A.stage == "apply":
    acc = {r["sent_id"]: r for r in map(json.loads, open(rfile)) if r["result"] == "accepted"}
    outdir = V1 / A.set
    outdir.mkdir(parents=True, exist_ok=True)
    tsv = []
    import shutil

    for f in SRC[A.set]:
        if A.base == "v1":
            shutil.copy(f, str(f) + ".bak_iter2")
        lines = (
            open(f).read().splitlines(keepends=True)
        )  # read everything BEFORE opening the output (with --base v1 it is the same file)
        with open(outdir / f.name, "w") as fh:
            for l in lines:
                d = json.loads(l)
                s = sid_of(d)
                if s in acc:
                    tsv.append(
                        [
                            s,
                            d["text"],
                            flat(d["graph"]),
                            flat(acc[s]["graph"]),
                            "; ".join(f"{x['rule']}:{x['detail']}" for x in acc[s]["confirmed"]),
                        ]
                    )
                    d["graph"] = acc[s]["graph"]
                    d["fix_v1"] = "audit_verified"
                fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    with open(outdir / f"review_changes{A.tag}.tsv", "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["sent_id", "text", "before", "after", "confirmed_findings"])
        w.writerows(tsv)
    print(len(acc), "accepted repairs written to", outdir)
