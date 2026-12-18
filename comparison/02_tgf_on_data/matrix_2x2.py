"""Experiment 03b: both models (Model_Our_UMR = 2,712 sentences of our v2 data (the 3,876-sentence v2 adapter is also scored, outside the comparison); Model_UMR, trained on the UMR release data, 2026-12-14) on BOTH test sets
(T-ours, 311 sentences; T-release = umr_curated/data/test.jsonl, 61 sentences, 30 documents). Smatch two ways: with
release=True on both sides (drops :wiki, :poss -> :possessor: the release convention) and with everything mapped to ours.
TGF-C rules 1.1 and NUM rules 3.0, document bootstrap with the seed of config. T-release is tiny: read it as a direction.

    venv/bin/python comparison/02_tgf_on_data/matrix_2x2.py
"""
import json, os, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in ("comparison/00_common", "comparison/01_perturbation", "."):
    sys.path.insert(0, str(ROOT / p))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
import config, mapping, scorer, stats  # noqa: E402
from evaluation.tgf import metric as T  # noqa: E402
from evaluation.tgf import numbers as N  # noqa: E402

CORE = {"NAME": 0.25, "NUM": 0.25, "NEG": 0.25, "EVT": 0.25, "SAY": 0.0}
M = "models/sentence_parser/"
RUNS = {"v2_adapter_3876_not_in_comparison": "2026-12-11_v2", "Model_UMR": "2026-12-14_release_clean", "Model_Our_UMR": "2026-12-14_our_v2_2712"}
TESTS = {"T-ours": "predictions_on_T-ours.jsonl", "T-release": "predictions_on_T-release.jsonl"}
V2_OURS = M + "2026-12-11_v2/predictions.jsonl"  # the v2 file for T-ours is predictions.jsonl


def load(path):
    return {r["uid"]: r for r in map(json.loads, open(ROOT / path))}


def main():
    T.set_rules("1.1")
    ts, cache, out = T.TextSide(), {}, {}
    for tname, fn in TESTS.items():
        sysd = {}
        for sname, run in RUNS.items():
            path = V2_OURS if (tname == "T-ours" and run == "2026-12-11_v2") else M + run + "/" + fn
            sysd[sname] = load(path)
        first = next(iter(sysd.values()))
        uids = sorted(first)
        docs = [u.split(":")[0] if tname == "T-release" else u.split("-")[0] for u in uids]
        texts = [first[u]["text"] for u in uids]
        golds = [first[u]["gold"] for u in uids]
        for sname, d in sysd.items():
            assert [d[u]["text"] for u in uids] == texts, "texts differ"
            graphs = [(d[u].get("constrained") or "") for u in uids]
            p = []
            cnt, val = T.collect(list(zip(texts, graphs)), ts, cache, p)
            res = T.scores(cnt, val, CORE)
            D = stats.by_document(p, docs)
            rng = np.random.default_rng(config.SEED)
            b = [stats._tgf(D[rng.integers(0, len(D), len(D))].sum(axis=0), CORE) for _ in range(config.BOOTSTRAP_DRAWS)]
            row = {"n_sentences": len(uids), "n_docs": len(set(docs)),
                   "TGF_C": round(res["TGF"], 3), "TGF_C_95": [round(float(np.percentile(b, 2.5)), 3), round(float(np.percentile(b, 97.5)), 3)],
                   "F": {c: round(res[c]["F"], 3) for c in ("NAME", "NUM", "NEG", "EVT")},
                   "unreadable_graphs": sum(1 for g in graphs if T.graph_anchors(g) is None)}
            # Smatch: release convention (both sides) and ours (both sides mapped)
            sr = scorer.smatch_views(graphs, golds, release=True)
            mg = [mapping.to_ours(g) if g else g for g in graphs]
            mgold = [mapping.to_ours(g) for g in golds]
            so = scorer.smatch_views(mg, mgold)
            row["Smatch_release_conv"] = round(sr["plain"], 4)
            row["Smatch_ours_conv"] = round(so["plain"], 4)
            row["Smatch_role_agnostic_release_conv"] = round(sr["role_agnostic"], 4)
            row["Smatch_unscored"] = sr["unscored"]
            # per-document bootstrap of Smatch (mean of per-sentence F, pooled by document)
            per = np.array([scorer.smatch_views([g], [gd], release=True)["plain"] for g, gd in zip(graphs, golds)])
            ud = sorted(set(docs)); ix = [[i for i, x in enumerate(docs) if x == u] for u in ud]
            rng = np.random.default_rng(config.SEED)
            bs = []
            for _ in range(config.BOOTSTRAP_DRAWS):
                pick = rng.integers(0, len(ud), len(ud))
                bs.append(float(np.mean(np.concatenate([per[ix[k]] for k in pick]))))
            row["Smatch_sentence_mean_release_conv"] = round(float(per.mean()), 4)
            row["Smatch_sentence_mean_95"] = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
            nm = [N.anchors_text(t) for t in texts]
            ng = [N.anchors_graph(g) or N.NumList([]) for g in graphs]
            tt = sum(len(x) for x in nm); rr = sum(min(N.match(x, y)[0], len(x)) for x, y in zip(nm, ng))
            gg = sum(len(y) for y in ng); ss = sum(min(N.match(x, y)[1], len(y)) for x, y in zip(nm, ng))
            R_, S_ = rr / max(tt, 1), ss / max(gg, 1)
            row["NUM_F_rules_3.0"] = round(2 * R_ * S_ / (R_ + S_ + 1e-9), 3)
            out[f"{sname} on {tname}"] = row
            out.setdefault("_per", {})[f"{sname} on {tname}"] = D
            print(sname, "on", tname, {k: v for k, v in row.items()}, flush=True)
        names = list(sysd)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a, b_ = names[i], names[j]
                rng = np.random.default_rng(config.SEED)
                n = len(out["_per"][f"{a} on {tname}"])
                idx = [rng.integers(0, n, n) for _ in range(config.BOOTSTRAP_DRAWS)]
                d = [stats._tgf(out["_per"][f"{a} on {tname}"][k].sum(axis=0), CORE) - stats._tgf(out["_per"][f"{b_} on {tname}"][k].sum(axis=0), CORE) for k in idx]
                key = f"TGF-C difference on {tname}: {a} minus {b_}"
                out[key] = [round(float(np.percentile(d, 2.5)), 3), round(float(np.percentile(d, 97.5)), 3)]
                print("diff", tname, a, "-", b_, out[key], flush=True)
    out.pop("_per")
    (config.results_dir("02_tgf_on_data") / "matrix_2x2.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
