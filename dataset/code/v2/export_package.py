"""Package to send: v3 and the expansion in ONE clean layout, guidelines, licence, and the configuration of the models (no weights).

    venv/bin/python dataset/code/v2/export_package.py OUT_FOLDER      # a new folder outside the repository

Excluded sentences are left out, with every document-level link that touches them. Internal fields, local paths and Kaggle
account names are not exported. Read-only for the repository.
"""
import collections
import contextlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

import penman

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import merge_review as M  # noqa: E402

ROOT = HERE.parents[2]
D = ROOT / "dataset/data"
NEW = ROOT / "models/sentence_parser/2026-12-16_our_v3_919_8ep/sentence_run"
MODELS = {
    "sentence_parser_919": (NEW, NEW / "best_adapter"),
    "sentence_parser_v2": (ROOT / "models/sentence_parser/2026-12-11_v2",) * 2,
    "doclevel_v2": (ROOT / "models/doclevel/2026-12-11_v2",) * 2,
    "alignment_head_v2": (ROOT / "models/alignment_head/2026-12-11_v2",) * 2,
}


def read(p):
    return [json.loads(x) for x in open(p)]


def write(p, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def dump(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, indent=1, ensure_ascii=False) + "\n")


def links(a, gone):
    """The document-level links without the sentences left out."""
    ok = lambda v: not re.match(r"s\d", str(v)) or int(re.match(r"s(\d+)", v)[1]) not in gone
    out = {k: [x for x in a[k] if all(ok(x[q]) for q in q_)] for k, q_ in
           (("temporal", ("event", "other")), ("modal", ("source", "event")), ("relations", ("from", "to")))}
    for k in ("coref", "same_event"):
        out[k] = [c for c in ([v for v in c if ok(v)] for c in a[k]) if len(c) > 1]
    return out


def clean(x):
    """No Kaggle or local folders in a configuration."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items() if k not in ("data_dir", "out_dir", "data", "out")}
    if isinstance(x, list):
        return [clean(v) for v in x]
    return Path(x).name if isinstance(x, str) and re.search(r"/kaggle/|/Users/", x) else x


def main(out):
    if out.exists():
        raise SystemExit(f"{out} exists")
    info = {r["doc_id"]: r for r in read(D / "ATTRIBUTION.jsonl")}
    split = {d: k for k, v in json.load(open(D / "v3/reviewed/splits.json")).items() if isinstance(v, list) for d in v}
    seen = {"test": {r["uid"].split("-s")[0] for r in read(NEW / "predictions.jsonl")},
            "dev": {r["uid"].split("-s")[0] for r in read(NEW / "dev_evolution.jsonl")}}
    count, docs_in = collections.Counter(), []
    for name, folder, key, field, _ in M.FILES:
        part = "v3_reviewed" if name == "v3" else "v3_expansion"
        S, rows, gone = read(folder / "sentences.jsonl"), [], collections.defaultdict(set)
        cache = collections.defaultdict(list)
        for s in S:
            n = int(s[key].split("-s")[1])
            if s.get("excluded"):
                gone[s["doc_id"]].add(n)
                continue
            g = penman.format(penman.parse(s["graph"]), indent=4)
            toks = s.get("words") or s["tokens"]
            rows.append({"sent_id": s[key], "doc_id": s["doc_id"], "split": split.get(s["doc_id"], "train"), "text": s["text"],
                         "tokens": toks, "graph": g, "alignment": s["alignment"]})
            cache[s["doc_id"]].append((n, s["text"], g, toks, s["alignment"]))
        write(out / f"data/{part}/sentences.jsonl", rows)
        docs = []
        (out / f"data/{part}/umr").mkdir(parents=True)
        M.F.V._V2_CACHE.clear()
        for d in read(folder / "documents.jsonl"):
            i, a = d["doc_id"], links(d[field], gone[d["doc_id"]])
            docs.append({"doc_id": i, "split": split.get(i, "train"), "domain": info[i]["domain"], "source": info[i]["source"],
                         "licence": info[i]["release_licence"], "n_sentences": len(cache[i]), **a})
            M.F.V._V2_CACHE[i] = [(n, t, g) for n, t, g, _, _ in cache[i]]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                M.X.render(i, {**d[field], **a}, aligned={n: (w, {v: tuple(x) for v, x in al.items()}) for n, _, _, w, al in cache[i]})
            (out / f"data/{part}/umr/{i}.umr").write_text(re.sub(r"^# (d\d+): .*", rf"# \1: {part}, sentence graphs, alignments and document-level links", buf.getvalue(), count=1))
            count.update({f"{part} {k}": len(v) for k, v in a.items()})
            docs_in.append(i)
        write(out / f"data/{part}/documents.jsonl", docs)
        count[f"{part} sentences"], count[f"{part} documents"] = len(rows), len(docs)
    write(out / "data/ATTRIBUTION.jsonl", [info[i] for i in docs_in])
    dump(out / "data/splits.json", {"v3": {k: sorted(d for d in split if split[d] == k) for k in ("train", "dev", "test_frozen", "test_extra")},
                                    "sentence_parser_919": {"dev": sorted(seen["dev"]), "test": sorted(seen["test"]), "train": "every other document"}})
    for f in ("OUR_GUIDELINES.md", "ALIGNMENT_GUIDELINES.md"):
        (out / "guidelines").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "dataset/guidelines" / f, out / "guidelines" / f)
    for m, (run, ad) in MODELS.items():
        t = out / "models" / m
        met = clean(json.load(open(run / "metrics.json")))
        if "config" in met:
            dump(t / "train_config.json", met.pop("config"))
        dump(t / "metrics.json", met)
        if m == "alignment_head_v2":
            dump(t / "config.json", clean(json.load(open(run / "config.json"))))
            continue
        a = ad if (ad / "adapter_config.json").exists() else ad / "adapter"
        dump(t / "adapter_config.json", clean(json.load(open(a / "adapter_config.json"))))
        shutil.copy2(run / "keep_tokens.json", t / "keep_tokens.json")
    sv = json.load(open(ROOT / "serving/models.json"))
    inf = {k: {q: v for q, v in sv[k].items() if q in ("base", "device", "max_new_tokens", "retry_beams", "retry_max_new_tokens", "window", "entity_window", "max_len", "format")}
           for k in ("parser", "doclevel")}
    dump(out / "models/inference_config.json", inf)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "runs", "*.log")
    for f in ("sentence_parser", "doclevel", "umr_training", "configs"):
        shutil.copytree(ROOT / "training" / f, out / "code/training" / f, ignore=skip)
    shutil.copy2(ROOT / "requirements.txt", out / "code/requirements.txt")
    shutil.copy2(ROOT / "LICENSE", out / "code/LICENSE")
    shutil.copy2(ROOT / "dataset/LICENSE.md", out / "data/LICENSE.md")
    # what the sentence trainer reads
    inv = ROOT / "umr_curated/data/inventory.jsonl"
    for name, which in (("sentence_v3", lambda r, p: r["split"] if p == "v3_reviewed" else None), ("sentence_v3_plus_expansion", lambda r, p: r["split"])):
        F = collections.defaultdict(list)
        for p in ("v3_reviewed", "v3_expansion"):
            for r in read(out / f"data/{p}/sentences.jsonl"):
                w = which(r, p)
                if w:
                    row = {"uid": r["sent_id"], "doc_id": r["doc_id"], "cluster": r["doc_id"], "tier": p, "text": r["text"], "text_raw": r["text"], "graph": r["graph"], "n_copies": 1}
                    F["ours_test" if w.startswith("test") else w].append({**row, "subset": w} if w.startswith("test") else row)
        for k, v in F.items():
            write(out / f"trainsets/{name}/{k}.jsonl", v)
        (out / f"trainsets/{name}/align_val.jsonl").write_text("")
        shutil.copy2(inv, out / f"trainsets/{name}/inventory.jsonl")
        print(name, {k: len(v) for k, v in F.items()})
    shutil.copy2(HERE / "PACKAGE_README.md", out / "README.md")
    print(json.dumps(count, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
