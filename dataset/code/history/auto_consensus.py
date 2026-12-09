"""THE FLOW for the documents of the study (and for new ones): from the graph that comes out of the
rules and the corrector to ONE graph per sentence, with a confidence.

  start     rules (conform.py) + corrector gpt-4.1-mini (Azure); the reviewed documents reuse the
  start graph they already have (out/ours_gold/prepared.jsonl)
  pass 1    K=3 independent runs of the loop judge -> repair -> gate -> judge (repair_loop.polish,
  glm-5.3-flash, repair step at temperature 0.5 so the runs differ), 2 rounds
  agreement the mean pairwise Smatch between the runs' finals = the confidence signal
  pass 2    only where the agreement is below 0.85: 5 NEW runs with up to 4 rounds and patience 2 (a
  run stops after 2 failed rounds in a row); the graph kept is the medoid of those
            (measured on the 38 hardest reviewed sentences: 0.738 against 0.708 for pass 1 alone; 38
            sentences, so differences of 1-2 points are noise)
  select    the MEDOID: the final graph with the highest mean Smatch to the other runs' finals
  (ties: fewer judge errors)
  votes     the judge is asked 3 times about the graph kept (an extra signal, it selects nothing)
  gate      build_ours_gold.gate: nothing is accepted that fails the checker (the report counts the
  failures)
No reviewed graph is used to run or to select. The report ALSO shows Smatch against the reviewed
graph for the sentences that have one (a side check of whether agreement tracks quality).
One folder: out/auto_consensus/ (prepared.jsonl = start graphs made here, consensus.jsonl,
summary.json). Resumable: finished sentences are skipped.

  venv/bin/python dataset/code/history/auto_consensus.py --docs d0400 d0401               # dry run: how many sentences, how many need a start graph
  EURECOM_LLM_KEY=... UMR_LLM_LIVE=1 venv/bin/python dataset/code/history/auto_consensus.py --docs d0400 d0401 --live --cap 1
  venv/bin/python dataset/code/history/auto_consensus.py --report
Models never trusted alone: the judge is not repeatable (7 of 30 verdicts changed on a second pass),
and judge and repairer are the same model; the consensus of runs and the gate are what make it
stable.
"""

import argparse, collections, json, os, shutil, statistics, sys, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "improve"))
import repair_loop as A

B, I = A.B, A.I
OUT = HERE.parents[1] / "data" / "work" / "auto_consensus"
NEW_DOCS = [
    "d0070",
    "d0314",
    "d0051",
    "d0206",
    "d0271",
    "d0036",
    "d0153",
    "d0209",
    "d0251",
    "d0074",
    "d0080",
    "d0057",
    "d0114",
    "d0328",
    "d0218",
]  # the 15 documents with no review


def pair_f1(a, b):
    return 1.0 if A.flat(a) == A.flat(b) else A.f1([(a, b)])[0]


HARD = 0.85  # agreement between the first-pass runs below this -> the sentence gets the deep pass


def medoid(fin, nerr):
    """-> (index of the final graph with the highest mean Smatch to the other runs' finals (ties:
    fewer judge errors), mean pairwise Smatch = the agreement)."""
    k = len(fin)
    M = [[1.0 if i == j else pair_f1(fin[i], fin[j]) for j in range(k)] for i in range(k)]
    mean_to_others = [sum(M[i][j] for j in range(k) if j != i) / max(1, k - 1) for i in range(k)]
    best = max(range(k), key=lambda i: (round(mean_to_others[i], 6), -nerr[i]))
    pairs = [M[i][j] for i in range(k) for j in range(i + 1, k)]
    return best, (round(sum(pairs) / len(pairs), 4) if pairs else 1.0)


def run_sentence(rec, m, a):
    """First pass: a.k independent runs (a.rounds rounds, patience 1). If their agreement is below
    HARD (and the deep pass is on): a.hard_k NEW runs with a.hard_rounds rounds and patience 2, and
    the
    graph kept is the medoid of those. Then a.votes judgements of the graph kept (an extra signal;
    they do not select anything).
    """
    runs = [A.polish(rec, m, a.rounds, 1) for _ in range(a.k)]
    fin = [r["final"] for r in runs]
    nerr = [r["judge_errors"] for r in runs]
    best, agr = medoid(fin, nerr)
    selected = fin[best]
    out = {
        "sent_id": rec["sent_id"],
        "doc_id": rec["doc_id"],
        "text": rec["text"],
        "start": A.normalise(rec["start"], rec["text"], rec["sent_id"]),
        "finals": fin,
        "run_judge_errors": nerr,
        "rounds": [r["rounds"] for r in runs],
        "agreement": agr,
        "all_identical": len(set(A.flat(x) for x in fin)) == 1,
    }
    if a.hard and agr < a.hard_below:
        runs2 = [A.polish(rec, m, a.hard_rounds, a.hard_patience) for _ in range(a.hard_k)]
        fin2 = [r["final"] for r in runs2]
        nerr2 = [r["judge_errors"] for r in runs2]
        b2, agr2 = medoid(fin2, nerr2)
        selected = fin2[b2]
        out["hard"] = {
            "finals": fin2,
            "run_judge_errors": nerr2,
            "rounds": [r["rounds"] for r in runs2],
            "agreement": agr2,
        }
    vs = [m.glm.judge(rec["text"], selected) for _ in range(a.votes)]
    vs = [v for v in vs if v["verdict"] in ("ok", "errors")]
    out.update(
        selected=selected,
        vote_errors=[len(v["errors"]) for v in vs],
        vote_ok=sum(not v["errors"] for v in vs),
        votes=len(vs),
    )
    return out


def recompute(rec):
    """Agreement and the graph kept from the stored finals, single thread (values stored by a
    threaded run are not trusted). `agreement` is always the FIRST-pass one: it is the
    confidence."""
    best, agr = medoid(rec["finals"], rec["run_judge_errors"])
    rec.update(selected=rec["finals"][best], selected_run=best, agreement=agr)
    h = rec.get("hard")
    if h:
        b2, h["agreement"] = medoid(h["finals"], h["run_judge_errors"])
        rec["selected"] = h["finals"][b2]
    return rec


def report():
    import random

    random.seed(0)
    cons = {r["sent_id"]: recompute(r) for r in I.read_jsonl(OUT / "consensus.jsonl")}
    human = {r["uid"]: r for r in I.read_jsonl(B.OUT / "ours_gold.jsonl")}
    ids = sorted(cons)
    N = len(ids)
    ag = [cons[i]["agreement"] for i in ids]
    band = lambda x: "agree>=0.95" if x >= 0.95 else "0.85-0.95" if x >= 0.85 else "<0.85"
    S = {
        "sentences": N,
        "runs_per_sentence": len(cons[ids[0]]["finals"]) if ids else 0,
        "agreement_mean": round(statistics.mean(ag), 4),
        "agreement_median": round(statistics.median(ag), 4),
        "all_runs_identical": sum(cons[i]["all_identical"] for i in ids),
        "agreement_bands": dict(collections.Counter(band(x) for x in ag)),
        "selected_vs_start_smatch_micro": A.f1(
            [(cons[i]["selected"], cons[i]["start"]) for i in ids]
        )[0],
        "selected_gate_failures": sum(
            bool(B.gate(cons[i]["selected"], cons[i]["text"])) for i in ids
        ),
        "vote_ok_majority": sum(
            cons[i]["vote_ok"] * 2 > cons[i]["votes"] for i in ids if cons[i]["votes"]
        ),
        "vote_error_median_mean": round(
            statistics.mean(
                statistics.median(cons[i]["vote_errors"]) for i in ids if cons[i]["vote_errors"]
            ),
            2,
        ),
    }
    ref = {}
    hid = [i for i in ids if i in human]
    if not hid:
        S["side_check_vs_human_NOT_USED_FOR_SELECTION"] = "no reviewed graphs for these sentences"
    if hid:
        ref["selected_vs_human_micro_f1"] = A.f1(
            [(cons[i]["selected"], human[i]["graph"]) for i in hid]
        )[:3]
        ref["single_run0_vs_human_micro_f1"] = A.f1(
            [(cons[i]["finals"][0], human[i]["graph"]) for i in hid]
        )[:3]
        ref["start_vs_human_micro_f1"] = A.f1([(cons[i]["start"], human[i]["graph"]) for i in hid])[
            :3
        ]
        bands = collections.defaultdict(list)
        for i in hid:
            bands[band(cons[i]["agreement"])].append(i)
        ref["by_agreement_band__n_and_selected_vs_human_micro_f1"] = {
            b: [len(v), A.f1([(cons[i]["selected"], human[i]["graph"]) for i in v])[0]]
            for b, v in bands.items()
        }
        S["side_check_vs_human_NOT_USED_FOR_SELECTION"] = ref
    stats = lambda g: {
        "sentences": len(g),
        "agreement_mean": round(statistics.mean(cons[i]["agreement"] for i in g), 4) if g else None,
        "all_runs_identical": sum(cons[i]["all_identical"] for i in g),
        "agreement_bands": dict(collections.Counter(band(cons[i]["agreement"]) for i in g)),
    }
    S["subsets"] = {
        "reviewed": stats([i for i in ids if i in human]),
        "not_reviewed": stats([i for i in ids if i not in human]),
    }
    hard = [i for i in ids if cons[i].get("hard")]
    S["deep_pass"] = {
        "sentences": len(hard),
        "agreement_of_the_deep_runs_mean": (
            round(statistics.mean(cons[i]["hard"]["agreement"] for i in hard), 4) if hard else None
        ),
    }
    S["by_doc_mean_agreement"] = {
        d: round(statistics.mean(cons[i]["agreement"] for i in ids if cons[i]["doc_id"] == d), 3)
        for d in sorted({cons[i]["doc_id"] for i in ids})
    }
    json.dump(S, open(OUT / "summary.json", "w"), indent=1)
    print(json.dumps(S, indent=1))


def plan(docs):
    """-> (rows of the documents, start graphs already available, sentences that still need one).
    The reviewed documents already have their start graph (out/ours_gold/prepared.jsonl: rules +
    the gpt-4.1-mini corrector, made for the review); the others get it from the same two steps here
    (about $0.0008 per sentence), kept in out/auto_consensus/prepared.jsonl.
    """
    have = {d["sent_id"]: d for d in I.read_jsonl(B.OUT / "prepared.jsonl")}
    have.update({d["sent_id"]: d for d in I.read_jsonl(OUT / "prepared.jsonl")})
    rows = [r for d in docs for r in B.load(d)]
    return rows, have, [r for r in rows if r["sent_id"] not in have]


def start_graphs(rows, have, todo, cap, workers):
    if todo:
        client = B.S.Client()
        lock = threading.Lock()
        tot = [0.0]

        def work(r):
            if tot[0] >= cap:
                return
            try:
                c = B.S.process(r, client)
                g = (
                    B.K.conform(c["graph"], r["text"], B.S.C.sent_no(r["sent_id"]))[0]
                    if c.get("graph")
                    else r["graph"]
                )
                rec = {
                    "sent_id": r["sent_id"],
                    "doc_id": r["doc_id"],
                    "text": r["text"],
                    "graph": g,
                    "usd": c.get("usd", 0),
                    "corrector": c.get("status"),
                }
            except Exception as e:
                print("  corrector ERROR", r["sent_id"], type(e).__name__, str(e)[:80], flush=True)
                return
            with lock:
                tot[0] += rec["usd"]
                have[rec["sent_id"]] = rec
                with open(OUT / "prepared.jsonl", "a") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")

        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(work, todo))
        print(f"corrector done: ${tot[0]:.3f}")
    return [
        {
            "sent_id": r["sent_id"],
            "doc_id": r["doc_id"],
            "text": r["text"],
            "start": have[r["sent_id"]]["graph"],
        }
        for r in sorted(rows, key=lambda r: r["sent_id"])
        if r["sent_id"] in have
    ]


def deepen(a):
    """Add the deep pass to sentences that ALREADY have a first pass (older records, or a run with --no-hard): for every record whose first-pass agreement is below --hard-below and that has no
    deep pass yet, run --hard-k new runs of --hard-rounds rounds (patience --hard-patience) and keep the medoid of those. The agreement is recomputed single-threaded first (older stored values are not
    trusted). --only picks reviewed / unreviewed / all sentences; --source reads the records from another folder (a scratch trial writes only to --out). Resumable: the file is rewritten after every sentence.
    """
    src = Path(a.source) if a.source else OUT
    f = OUT / "consensus.jsonl"
    if not f.exists():
        shutil.copy(src / "consensus.jsonl", f)
    recs = {r["sent_id"]: recompute(r) for r in I.read_jsonl(f)}
    order = list(recs)
    reviewed = {r["uid"] for r in I.read_jsonl(B.OUT / "ours_gold.jsonl")}
    todo = [
        r
        for r in recs.values()
        if r["agreement"] < a.hard_below
        and "hard" not in r
        and (a.only == "all" or (a.only == "reviewed") == (r["sent_id"] in reviewed))
    ]
    if a.limit:
        todo = todo[: a.limit]
    print(
        f"deepen: {len(recs)} records in {f}; {len(todo)} with first-pass agreement < {a.hard_below} and no deep pass ({a.only}) | {a.hard_k} runs x {a.hard_rounds} rounds, patience {a.hard_patience}, repair temperature {a.repair_temperature}"
    )
    if not a.live:
        print("dry run: add --live (UMR_LLM_LIVE=1, EURECOM_LLM_KEY)")
        return
    m = A.Model("low", "low", a.repair_temperature)
    lock = threading.Lock()
    n = [0]

    def work(r):
        try:
            runs = [A.polish(r, m, a.hard_rounds, a.hard_patience) for _ in range(a.hard_k)]
            fin = [x["final"] for x in runs]
            nerr = [x["judge_errors"] for x in runs]
            new = dict(r)
            new["hard"] = {
                "finals": fin,
                "run_judge_errors": nerr,
                "rounds": [x["rounds"] for x in runs],
                "temperature": a.repair_temperature,
            }
            recompute(new)
            vs = [m.glm.judge(r["text"], new["selected"]) for _ in range(a.votes)]
            vs = [v for v in vs if v["verdict"] in ("ok", "errors")]
            new.update(
                vote_errors=[len(v["errors"]) for v in vs],
                vote_ok=sum(not v["errors"] for v in vs),
                votes=len(vs),
            )
        except Exception as e:
            print("  ERROR", r["sent_id"], type(e).__name__, str(e)[:100], flush=True)
            return
        with lock:
            recs[r["sent_id"]] = new
            n[0] += 1
            with open(f.with_suffix(".tmp"), "w") as w:
                for k in order:
                    w.write(json.dumps(recs[k], ensure_ascii=False) + "\n")
            os.replace(f.with_suffix(".tmp"), f)
            print(
                f"  {n[0]}/{len(todo)} {r['sent_id']} first pass {r['agreement']} -> deep runs agree {new['hard']['agreement']} | votes ok {new['vote_ok']}/{new['votes']}",
                flush=True,
            )

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, todo))
    report()


def main():
    global OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument(
        "--docs",
        nargs="*",
        default=B.DOCS + NEW_DOCS,
        help="documents to process (default: the 20 of the study: 5 reviewed + 15 not reviewed)",
    )
    ap.add_argument(
        "--cap",
        type=float,
        default=2.0,
        help="dollar cap of the corrector, only for sentences that have no start graph yet",
    )
    ap.add_argument("--out", help="another output folder (a scratch trial)")
    ap.add_argument("--k", type=int, default=3, help="first pass: independent runs")
    ap.add_argument("--rounds", type=int, default=2, help="first pass: rounds per run")
    ap.add_argument("--votes", type=int, default=3)
    ap.add_argument("--no-hard", dest="hard", action="store_false", help="skip the deep pass")
    ap.add_argument(
        "--deepen",
        action="store_true",
        help="add the deep pass to records that already have a first pass",
    )
    ap.add_argument("--only", choices=["all", "reviewed", "unreviewed"], default="all")
    ap.add_argument("--source", help="deepen: read the records from this folder")
    ap.add_argument(
        "--hard-below",
        type=float,
        default=HARD,
        help="agreement under which a sentence gets the deep pass",
    )
    ap.add_argument("--hard-k", type=int, default=5)
    ap.add_argument("--hard-rounds", type=int, default=4)
    ap.add_argument("--hard-patience", type=int, default=2)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--repair-temperature", type=float, default=0.5)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    if a.out:
        OUT = Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)
    if a.report:
        return report()
    if a.deepen:
        return deepen(a)
    rows, have, todo_start = plan(a.docs)
    done = {d["sent_id"] for d in I.read_jsonl(OUT / "consensus.jsonl")}
    print(
        f"{len(a.docs)} documents, {len(rows)} sentences, {len(done)} already done | {len(todo_start)} still need a start graph (corrector gpt-4.1-mini, Azure, cap ${a.cap}) | first pass: {a.k} runs x {a.rounds} rounds"
        + (
            f"; deep pass for agreement < {a.hard_below}: {a.hard_k} runs x {a.hard_rounds} rounds, patience {a.hard_patience}"
            if a.hard
            else "; no deep pass"
        )
        + f" | {a.votes} votes | glm-5.3-flash (no dollar cost), the reviewed graphs are not read"
    )
    if not a.live:
        print(
            "dry run: add --live (UMR_LLM_LIVE=1, EURECOM_LLM_KEY"
            + (", Azure env" if todo_start else "")
            + ")"
        )
        return
    recs = start_graphs(rows, have, todo_start, a.cap, 4)
    if a.limit:
        recs = recs[: a.limit]
    todo = [r for r in recs if r["sent_id"] not in done]
    m = A.Model("low", "low", a.repair_temperature)
    lock = threading.Lock()
    n = [0]

    def work(r):
        try:
            rec = run_sentence(r, m, a)
        except Exception as e:
            print("  ERROR", r["sent_id"], type(e).__name__, str(e)[:100], flush=True)
            return
        with lock:
            n[0] += 1
            with open(OUT / "consensus.jsonl", "a") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            print(
                f"  {n[0]}/{len(todo)} {r['sent_id']} agreement {rec['agreement']}"
                + (f" -> deep pass {rec['hard']['agreement']}" if rec.get("hard") else "")
                + f" | votes ok {rec['vote_ok']}/{rec['votes']}",
                flush=True,
            )

    with ThreadPoolExecutor(a.workers) as ex:
        list(ex.map(work, todo))
    report()


if __name__ == "__main__":
    main()
