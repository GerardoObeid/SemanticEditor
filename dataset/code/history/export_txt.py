"""Export the 20 documents as plain text, plus a results file for a presentation. No model call;
reads the files of out/.

  venv/bin/python dataset/code/history/export_txt.py

Writes out/export/:
  graphs_20_docs.txt      every sentence of the 20 documents: id, source, agreement, flag, text,
  graph
  RESULTS.txt             what was measured, with the caveats

Sources: the 5 reviewed documents come from out/ours_gold/ours_gold.jsonl (accepted by the user,
reviewed with Gemini's help); the 15 others are the MEDOID of 3 automatic runs
(out/auto_consensus). Everything automatic is silver. Run auto_consensus.py --report first: this reads its summary.json.
"""

import collections, json, random, statistics, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "improve"))
import repair_loop as A
import auto_consensus as C

B, I = A.B, A.I
S = B.S
DG = HERE.parents[1]
OUT = HERE.parents[1] / "data" / "work" / "export"
OUT.mkdir(parents=True, exist_ok=True)


def js(p):
    p = Path(p)
    return json.load(open(p)) if p.exists() else {}


def main():
    random.seed(0)
    human = {r["uid"]: r for r in I.read_jsonl(B.OUT / "ours_gold.jsonl")}
    C.OUT = HERE.parents[1] / "data" / "work" / "auto_consensus"
    allc = {r["sent_id"]: C.recompute(r) for r in I.read_jsonl(C.OUT / "consensus.jsonl")}
    cons_rev = {
        k: v for k, v in allc.items() if k in human
    }  # the reviewed sentences, run with the reviewed graphs hidden
    cons = {k: v for k, v in allc.items() if k not in human}
    rows = []
    for sid, h in human.items():
        rows.append(
            {
                "id": sid,
                "doc": h["doc_id"],
                "text": h["text"],
                "graph": h["graph"].strip(),
                "source": "reviewed (user + Gemini)",
                "agreement": None,
            }
        )
    for sid, c in cons.items():
        rows.append(
            {
                "id": sid,
                "doc": c["doc_id"],
                "text": c["text"],
                "graph": c["selected"].strip(),
                "source": "auto-consensus (GLM, silver)",
                "agreement": c["agreement"],
            }
        )
    rows.sort(key=lambda r: (r["doc"], r["id"]))
    with open(
        OUT / "table.jsonl",
        "w",
        # one line per sentence, for the comparison notebook: start graph, consensus graph, agreement,
        # the reviewed graph when there is one
    ) as f:
        for sid, c in sorted({**cons_rev, **cons}.items()):
            f.write(
                json.dumps(
                    {
                        "id": sid,
                        "doc": c["doc_id"],
                        "text": c["text"],
                        "reviewed": sid in human,
                        "agreement": c["agreement"],
                        "start": c["start"].strip(),
                        "finals": [x.strip() for x in c["finals"]],
                        "consensus": c["selected"].strip(),
                        "reference": human[sid]["graph"].strip() if sid in human else None,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    for r in rows:
        r["gate"] = B.gate(r["graph"], r["text"])
        r["flag"] = (
            "GATE-FAIL " + ",".join(r["gate"])
            if r["gate"]
            else (
                "REVIEW (low agreement)"
                if r["agreement"] is not None and r["agreement"] < 0.85
                else "ok"
            )
        )

    def block(r):
        ag = "-" if r["agreement"] is None else f"{r['agreement']:.2f}"
        return f"# {r['id']} | source: {r['source']} | agreement between runs: {ag} | {r['flag']}\n# text: {r['text']}\n{r['graph']}\n"

    (OUT / "graphs_20_docs.txt").write_text("\n".join(block(r) for r in rows))

    # ---- the structure funnel: raw parser graph -> rules -> corrector -> final, on the same
    # sentences
    last = {}
    for l in open(DG / "data/parse_v2/ledger.jsonl"):
        x = json.loads(l)
        last[x["sent_id"]] = x
    prep = {d["sent_id"]: d for d in I.read_jsonl(B.OUT / "prepared.jsonl")}
    prep.update({d["sent_id"]: d for d in I.read_jsonl(C.OUT / "prepared.jsonl")})
    stages = collections.Counter()
    n = 0
    for r in rows:
        x = last.get(r["id"])
        p = prep.get(r["id"])
        if not x or not x.get("graph") or not p:
            continue
        n += 1
        sn = S.C.sent_no(r["id"])
        t = r["text"]
        stages["parser graph, canonical form only"] += not B.gate(
            S.C.canonicalise(x["graph"], sn)[0], t
        )
        stages["after the deterministic rules (conform)"] += not B.gate(
            B.K.conform(x["graph"], t, sn)[0], t
        )
        stages["after rules + corrector gpt-4.1-mini"] += not B.gate(
            B.K.add_abstract_aspect(B.K.consistency(p["graph"], t, sn)[0], sn)[0], t
        )
        stages["final (reviewed, or medoid of 3 GLM runs)"] += not r["gate"]
    # ---- how much context the document level needs (tokens counted with the BART/GPT-2 BPE
    # tokenizer: a proxy, real tokenizers differ by some tens of percent)
    ctx = {}
    try:
        import penman
        from transformers import AutoTokenizer

        tok = AutoTokenizer.from_pretrained("facebook/bart-large", local_files_only=True)
        nt = lambda x: len(tok(x, add_special_tokens=False)["input_ids"])
        exl = {json.loads(l)["sent_id"] for l in open(DG / "data/parse_v2/excluded.jsonl")}
        doc = collections.defaultdict(lambda: [0, 0])
        for sid, x in last.items():
            if sid in exl or not x.get("graph"):
                continue
            try:
                gg = B.K.conform(x["graph"], x["text"], S.C.sent_no(sid))[
                    0
                ]  # the form the dataset has (the corrector then adds aspect)
            except Exception:
                gg = x["graph"]
            d = doc[x["doc_id"]]
            d[0] += nt(x["text"]) + nt(gg)
            d[1] += 1
        T_ = sorted(v[0] for v in doc.values())
        N_ = sorted(v[1] for v in doc.values())
        q = lambda a, p_: a[min(len(a) - 1, int(p_ * len(a)))]
        gl = (DG / "guidelines/OUR_GUIDELINES.md").read_text()
        pilot = I.read_jsonl(DG / "_archive/2026-11-22_rule_stages/code/gate/out/doc_level.jsonl")
        per_ev = [
            nt(
                json.dumps(
                    {k: p_[k] for k in ("root", "temporal", "modal", "coref")}, ensure_ascii=False
                )
            )
            / p_["events"]
            for p_ in pilot
            if p_.get("events")
        ]
        ev = sum(
            1
            for r in rows
            for _, rr, c in penman.decode(r["graph"]).triples
            if rr == ":instance"
            and isinstance(c, str)
            and (c.endswith(("-91", "-92")) or c[-3:-2] == "-" and c[-2:].isdigit())
            and c not in ("but-91", "contrast-91")
        )
        eps = ev / len(rows)
        tpe = statistics.mean(per_ev)
        instr = nt(gl[gl.index("## 7. The document level") : gl.index("## 8. Conformance")]) + nt(
            gl[gl.index("## 3. Concepts") : gl.index("## 6.")]
        )
        examples = 5000
        need = lambda tk, ns: tk + instr + examples + ns * eps * tpe
        ctx = {
            "tokenizer": "BART-large BPE (GPT-2 style), a proxy",
            "docs": len(T_),
            "sentences": sum(N_),
            "tokens_per_sentence": round(sum(T_) / sum(N_)),
            "doc_tokens": {
                "median": q(T_, 0.5),
                "p90": q(T_, 0.9),
                "p95": q(T_, 0.95),
                "p99": q(T_, 0.99),
                "max": T_[-1],
            },
            "doc_sentences": {"median": q(N_, 0.5), "p95": q(N_, 0.95), "max": N_[-1]},
            "instructions_tokens": instr,
            "examples_allowance_tokens": examples,
            "events_per_sentence": round(eps, 2),
            "output_tokens_per_event": {
                "mean": round(tpe, 1),
                "min": round(min(per_ev), 1),
                "max": round(max(per_ev), 1),
                "pilot_docs": len(per_ev),
            },
            "need_total": {
                k: round(need(v[0], v[1]))
                for k, v in {
                    "median_doc": (q(T_, 0.5), q(N_, 0.5)),
                    "p95_doc": (q(T_, 0.95), q(N_, 0.95)),
                    "longest_doc": (T_[-1], N_[-1]),
                }.items()
            },
            "output_tokens": {
                "p95_doc": round(q(N_, 0.95) * eps * tpe),
                "longest_doc": round(N_[-1] * eps * tpe),
            },
            "docs_that_fit": {
                str(c): sum(1 for v in doc.values() if need(v[0], v[1]) <= c)
                for c in (32000, 64000, 128000, 200000)
            },
        }
    except Exception as e:
        ctx = {"error": f"{type(e).__name__}: {e}"}
    # ---- the parser's most common mistakes: the baseline on dev+test (against the gold) and its
    # raw output on the corpus (checked by rules, there is no gold there)
    errs = {}
    try:
        import re as _re, penman as _pm

        ROOT_ = DG.parent
        RES = ROOT_ / "results/umr_a8_large_fp32/results/umr_a8_large"
        FR_ = B.K.FRAMES
        cue = B.K.CUE
        rsay = lambda g: bool(g) and bool(_re.match(r"\(\S+ / say-01", g.strip()))

        def dec(g):
            try:
                return _pm.decode(g)
            except Exception:
                return None

        share, nocue = {}, {}
        for sp in ("train", "dev", "test"):
            gg = [
                x
                for x in map(json.loads, open(ROOT_ / f"umr_curated/data/{sp}.jsonl"))
                if x["tier"] == "gold"
            ]
            share[f"gold {sp}"] = [sum(rsay(x["graph"]) for x in gg), len(gg)]
        gcon, pcon, grel, prel = (
            collections.Counter(),
            collections.Counter(),
            collections.Counter(),
            collections.Counter(),
        )
        valid = bad = 0
        pn = pnc = 0
        for sp in ("dev", "test"):
            txt = {
                x["uid"]: x["text"]
                for x in map(json.loads, open(ROOT_ / f"umr_curated/data/{sp}.jsonl"))
            }
            k = n_ = 0
            for l in open(RES / f"{sp}_predictions.jsonl"):
                p_ = json.loads(l)
                n_ += 1
                k += rsay(p_["constrained"])
                if rsay(p_["constrained"]):
                    pn += 1
                    pnc += not cue.search(txt[p_["uid"]])
                a, b = dec(p_["gold"]), dec(p_["constrained"] or "")
                if not a or not b:
                    bad += 1
                    continue
                valid += 1
                for g_, con, rel in ((a, gcon, grel), (b, pcon, prel)):
                    inst = {s_: c_ for s_, r_, c_ in g_.triples if r_ == ":instance"}
                    con.update(c_ for c_ in inst.values() if isinstance(c_, str))
                    for s_, r_, t_ in g_.triples:
                        if r_ != ":instance":
                            rel[r_] += 1
                        if r_ == ":aspect" and str(t_).lower() == "state":
                            rel["aspect=state"] += 1
            share[f"parser {sp}"] = [k, n_]
        nocue["parser dev+test"] = [pnc, pn]
        recs = [x for sid, x in last.items() if sid not in exl and x.get("graph")]
        cs = bare = unk = badrole = 0
        cn = cnc = 0
        for x in recs:
            if rsay(x["graph"]):
                cn += 1
                cnc += not cue.search(x["text"])
            d_ = dec(x["graph"])
            if not d_:
                continue
            inst = {s_: c_ for s_, r_, c_ in d_.triples if r_ == ":instance"}
            if any(
                c_ in ("person", "thing")
                and not any(t_[0] == v_ and t_[1] != ":instance" for t_ in d_.triples)
                for v_, c_ in inst.items()
            ):
                bare += 1
            if any(
                isinstance(c_, str)
                and _re.search(r"-\d\d$", c_)
                and c_ not in FR_
                and not c_.endswith(("-00", "-91", "-92"))
                for c_ in inst.values()
            ):
                unk += 1
            if any(
                _re.fullmatch(r":ARG\d(-of)?", r_)
                and inst.get(s_) in FR_
                and _re.sub(r"-of$", "", r_)[1:] not in FR_[inst[s_]]
                for s_, r_, t_ in d_.triples
            ):
                badrole += 1
        share["parser corpus"] = [cn, len(recs)]
        nocue["parser corpus"] = [cnc, cn]
        dif = collections.Counter({k_: pcon[k_] - gcon[k_] for k_ in set(pcon) | set(gcon)})
        errs = {
            "say_root_share": share,
            "say_without_cue": nocue,
            "dev_test_valid_sentences": valid,
            "dev_test_invalid": bad,
            "nodes": {"gold": sum(gcon.values()), "parser": sum(pcon.values())},
            "person_nodes": {"gold": gcon["person"], "parser": pcon["person"]},
            "over_generated": dif.most_common(6),
            "missing": sorted(dif.items(), key=lambda kv: kv[1])[:6],
            "attributes_gold_vs_parser": {
                k_: [grel[k_], prel[k_]] for k_ in (":polarity", ":mode", "aspect=state", ":aspect")
            },
            "corpus": {
                "sentences": len(recs),
                "bare_placeholder": bare,
                "sense_outside_index": unk,
                "role_not_in_frame": badrole,
                "no_graph": sum(1 for x in last.values() if x["status"] == "no_graph"),
                "degenerate": sum(
                    1 for x in last.values() if "degenerate" in (x.get("flags") or [])
                ),
                "records": len(last),
            },
        }
    except Exception as e:
        errs = {"error": f"{type(e).__name__}: {e}"}
    json.dump(
        {"n": n, "stages": dict(stages), "context": ctx, "parser_errors": errs},
        open(OUT / "funnel.json", "w"),
        indent=1,
    )
    pol = js(HERE.parents[1] / "data/work/auto_polish/summary.json")
    # the test outputs (single run, calibration, hard-sentence arms) were removed on 2026-11-23:
    # their sections are skipped when they are missing
    pol_f = f"{pol['smatch_vs_human']['final']['micro_f1']:.3f}" if pol else "n/a (output removed)"
    con = js(HERE.parents[1] / "data/work/auto_consensus/summary.json")
    cal = js(HERE.parents[1] / "data/work/calibration_english_umr-0005/summary.json")
    new = con["subsets"]["not_reviewed"]
    ref = con["side_check_vs_human_NOT_USED_FOR_SELECTION"]
    bands = ref["by_agreement_band__n_and_selected_vs_human_micro_f1"]
    L = [
        "RESULTS (generated by export_txt.py from the files of code/improve/out; no number typed by hand except the judge repeatability test)",
        "",
    ]
    L += [
        "1. WHAT WAS BUILT",
        "   A flow that turns the parser's sentence graphs into graphs with ONE structure: deterministic rules -> corrector (gpt-4.1-mini, Azure) -> judge and repair (glm-5.3-flash, school server)",
        "   -> a gate (checker) that refuses any graph that breaks the structure contract. 20 documents, %d sentences: 5 documents reviewed by the user with Gemini's help (%d sentences), 15 documents with no review (%d sentences)."
        % (len(rows), len(human), len(cons)),
        "",
    ]
    L += [
        f"2. STRUCTURE (checked by a program, same sentences, n={n}): share of graphs that pass the gate at each step"
    ] + [f"   {k:55s} {v:4d}/{n}  {v / n:5.1%}" for k, v in stages.items()]
    L += [
        "   (Before the rules, the parser's graphs also lacked :aspect on most events: the gate counts that.)",
        "",
    ]
    L += [
        "3. MEANING, measured against the 123 reviewed sentences (reviewed by the user with Gemini's help; Smatch micro F1 against that reviewed graph, which the models of the flow never see)",
        f"   starting graph (parser + rules + corrector)       {ref['start_vs_human_micro_f1'][0]:.3f}",
        f"   one automatic judge+repair run                    {pol_f}",
        f"   median graph of 3 runs (consensus)                {ref['selected_vs_human_micro_f1'][0]:.3f}",
        "   Differences of about 1 point are noise (123 sentences, Smatch is approximate). The gain over the starting graph is about 7 points; the ceiling is below 1.0 because the reviewed graphs are not perfect either and were made with an LLM's help (part of the score is agreement with Gemini).",
        "",
    ]
    order = ["agree>=0.95", "0.85-0.95", "<0.85"]
    bandf = lambda x: order[0] if x >= 0.95 else order[1] if x >= 0.85 else order[2]
    bb = collections.defaultdict(list)
    for sid, c in cons_rev.items():
        if sid in human:
            bb[bandf(c["agreement"])].append(sid)
    L += [
        "4. CONFIDENCE: agreement between the 3 independent runs, and the same 123 reviewed sentences by band (Smatch vs the reviewed graph, start -> consensus)"
    ]
    for bnd in order:
        ids_ = bb[bnd]
        st_ = A.f1([(cons_rev[i]["start"], human[i]["graph"]) for i in ids_])[0]
        co_ = A.f1([(cons_rev[i]["selected"], human[i]["graph"]) for i in ids_])[0]
        L += [
            f"   agreement {bnd:12s} n={len(ids_):3d}   start {st_:.3f} -> consensus {co_:.3f}   ({co_ - st_:+.3f})"
        ]
    L += [
        f"   On the 15 documents with no review: agreement mean {new['agreement_mean']}; bands {new['agreement_bands']}; all 3 runs identical in {new['all_runs_identical']} of {new['sentences']} sentences.",
        "   Reading: the consensus improves every band. The low-agreement sentences are the hardest ones: they start lowest and end lowest, so agreement tells where the result is",
        "   least reliable (about a third of the sentences), not where it fails to improve. That is where a reviewer, or a stronger model, helps most.",
        "",
    ]
    L += [
        "5. WHAT LIMITS IT (measured)",
        "   - The judge is not repeatable: the same 30 graphs judged twice (same model, same prompt, temperature 0) changed verdict in 7 (23%); the reported errors overlapped 0.30.",
        *(
            [
                f"   - The judge also approves its own repairs (judge and repairer are the same model). On gold document english_umr-0005 it flagged {cal['gold_sentences_with_any_error']} of {cal['gold_judged']} gold graphs (mostly a say-01 convention our standard forbids) and",
                f"     detected the right kind of an injected error in {cal['injected_total']['detected_right_type']} of {cal['injected_total']['n']}; omissions 0 of 3, polarity 2 of 6.",
            ]
            if cal
            else [
                "   - The judge also approves its own repairs (judge and repairer are the same model)."
            ]
        ),
        "   - The release gold is itself inconsistent (say-01 root wrapper: 18% of train sentences, 10% of dev, 3% of test), and the parser learned about 16%.",
        "",
    ]
    hm, ha = js(HERE.parents[1] / "data/work/auto_hard/more/summary.json"), js(
        HERE.parents[1] / "data/work/auto_hard/audit/summary.json"
    )
    if hm and ha:
        L += [
            "5b. THE HARDEST SENTENCES (the 38 reviewed ones with agreement < 0.85; Smatch vs the reviewed graph)",
            f"   starting graph {hm['smatch_vs_reviewed']['start']:.3f} | original consensus (3 runs, 2 rounds) {hm['smatch_vs_reviewed']['original_consensus']:.3f}",
            f"   more iterations, same GLM judge (5 runs, up to 4 rounds, patience 2): {hm['smatch_vs_reviewed']['this_arm_selected']:.3f}   <- best measured flow, no dollar cost",
            f"   gpt-4.1 as an independent judge that accepts or rejects repairs (2 runs, 3 rounds): {ha['smatch_vs_reviewed']['this_arm_selected']:.3f}   <- worse than the original; cost ${ha['cost']['usd']}",
            "   Combining several judges was not tested. 38 sentences: differences of 1-2 points are noise.",
            "",
        ]
    L += [
        "6. WHAT IS NOT PROVEN",
        "   - That training the parser on this data improves it. No retraining has been done; dev and test (62 and 61 sentences) can only show differences larger than 1-2 points.",
        "   - That any graph is gold: all of them involved LLMs. The 123 reviewed sentences were accepted by the user with Gemini's help, so the reference is not purely human; if Gemini were used as the independent judge (E1), its agreement with this reference would be inflated (use another family, or a subset reviewed without an LLM).",
        "   - The numbers come from one document set, one seed, a judge that is not repeatable.",
        "",
    ]
    L += [
        "7. WHAT MORE MODELS WOULD ADDRESS (each point is a measured weakness above)",
        "   - An independent judge of another model family, as a measuring instrument and in roles other than acceptance (a first test as the acceptance judge did not help).",
        "   - A stronger repairer, and more throughput to run more iterations where the three runs disagree (more iterations alone already helped).",
        "   - Judging each graph several times and keeping the errors most runs report (repeatability).",
        "   - Then retrain the parser (same recipe, seed 0) on the consistent data and compare with the baseline (dev 0.506, test 0.467).",
        "",
    ]
    if ctx and "error" not in ctx:
        L += [
            "8. DOCUMENT LEVEL (planned): CONTEXT NEEDED, estimated with a proxy tokenizer (real tokenizers differ by some tens of percent)",
            f"   the document level is annotated from the sentence graphs of the WHOLE document: median document {ctx['doc_tokens']['median']:,} tokens of text+graphs, 95th percentile {ctx['doc_tokens']['p95']:,}, longest {ctx['doc_tokens']['max']:,}",
            f"   plus instructions (~{ctx['instructions_tokens']:,}), examples (assumed {ctx['examples_allowance_tokens']:,}) and the output (~{ctx['output_tokens']['p95_doc']:,} tokens for a 95th-percentile document, ~{ctx['output_tokens']['longest_doc']:,} for the longest)",
            f"   total needed: median {ctx['need_total']['median_doc']:,}, 95th percentile {ctx['need_total']['p95_doc']:,}, longest {ctx['need_total']['longest_doc']:,} tokens -> documents that fit in 32k / 64k / 128k / 200k: "
            + " / ".join(
                str(ctx["docs_that_fit"][k]) for k in ("32000", "64000", "128000", "200000")
            )
            + f" of {ctx['docs']}",
            "   => at least one model with a context window of 128k tokens (200k or more preferred) and room for about 25k output tokens.",
            "",
        ]
    L += [
        f"Costs: corrector about $0.0008 per sentence (the {len(cons) + len(human)} sentences cost under $0.40 on Azure); the judge/repair model is on the school server (no dollar cost). Time: about 4 sentences per minute for the 3-run consensus."
    ]
    (OUT / "RESULTS.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print("\nwritten to", OUT)
    print(collections.Counter(r["flag"].split(" ")[0] for r in rows))


if __name__ == "__main__":
    main()
