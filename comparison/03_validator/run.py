"""Experiment 03: the official UFAL validator (evaluation/shared_task/umrtools/validate.py) on our v2 documents and on the UMR release.

Our side: each v2 document written sentence by sentence in the public layout (words = the dataset's own tokens, alignments = the dataset's own),
:poss written :possessor, an EMPTY document-level block. Release side: ONLY the gold sentences that umr_curated/data/documents_gold.jsonl keeps, taken from the files of umr_data/data/english, with the same layout-only normalisation (blank lines; the content is untouched).
Messages are grouped by the validator's own tags; the fair comparison is the SENTENCE-LEVEL group (Sentence, Alignment, Warning),
because Format (whitespace in the raw release files) and Document (the release annotates document level, our export leaves it empty) are not comparable.

    venv/bin/python comparison/03_validator/run.py [--n 30] [--seed 0]     # n documents per side, 0 = all
"""

import argparse
import collections
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import penman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "comparison/00_common"))
import config  # noqa: E402
sys.path.insert(0, str(ROOT))
from evaluation.shared_task.to_public_layout import convert  # noqa: E402

VALIDATOR = ROOT / "evaluation/shared_task/umrtools/validate.py"
TAG = re.compile(r"\[L\d+ (\w+) ([\w-]+)\]")


def export_doc(doc_id, rows):
    out = []
    for n, r in enumerate(sorted(rows, key=lambda r: r["sent_id"]), 1):
        g = penman.decode(r["graph"])
        graph = re.sub(r"(?<=\s):poss(?=\s)", ":possessor", penman.encode(g, indent=4))
        words = r["tokens"]
        out.append("#" * 80)
        out.append(f"# meta-info :: sent_id = {r['sent_id']} :: doc_id = {doc_id}\n# :: snt{n}")
        out.append("Index: " + " ".join(str(i) for i in range(1, len(words) + 1)) + "\nWords: " + " ".join(words) + "\n")
        out.append("# sentence level graph:\n" + graph + "\n")
        al = r["alignment"]
        out.append("# alignment:\n" + "\n".join(f"{v}: {al.get(v, [0, 0])[0]}-{al.get(v, [0, 0])[1]}" for v in g.variables()) + "\n")
        out.append(f"# document level annotation:\n(s{n}s0 / sentence)\n\n")
    return "\n".join(out)


LAST_MESSAGES = {}


def validate(path):
    p = subprocess.run([sys.executable, str(VALIDATOR), "--lang", "en", "--max-err", "0", str(path)], capture_output=True, text=True, cwd=VALIDATOR.parent)
    text = p.stdout + p.stderr
    tags = collections.Counter(f"{a} {b}" for a, b in TAG.findall(text))
    sents = len(re.findall(r"(?m)^# sentence level graph", Path(path).read_text()))
    LAST_MESSAGES[Path(path).stem] = [ln for ln in text.splitlines() if re.search(r"\[L\d+ (Sentence|Alignment) ", ln)]
    return sents, tags


def group(tag):
    kind = tag.split()[0]
    return "Warning" if kind == "Warning" else kind


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--seed", type=int, default=config.SEED)
    ap.add_argument("--ours", default="dataset/data/v2/sentences.jsonl", help="our sentences file (default v2)")
    ap.add_argument("--suffix", default="", help="added to the output file names so earlier results are kept")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    by_doc = collections.defaultdict(list)
    for line in open(ROOT / a.ours):
        r = json.loads(line)
        by_doc[r["doc_id"]].append(r)
    ours = sorted(by_doc)
    gold = {}
    for l in open(ROOT / "umr_curated/data/documents_gold.jsonl"):
        d = json.loads(l)
        gold[d["doc_id"]] = {x["snt_id"] for x in d["sentences"]}          # the sentences the curated gold set KEEPS
    rel = sorted(f for f in (ROOT / "umr_data/data/english").glob("*.umr") if f.stem in gold)
    if a.n:
        ours, rel = rng.sample(ours, min(a.n, len(ours))), rng.sample(rel, min(a.n, len(rel)))
    res = {"ours (v2)": {}, "UMR release (layout-normalised)": {}}
    with tempfile.TemporaryDirectory() as tmp:
        for d in ours:
            f = Path(tmp) / f"{d}.umr"
            f.write_text(export_doc(d, by_doc[d]))
            res["ours (v2)"][d] = validate(f)
        for f in rel:
            g = Path(tmp) / f"rel_{f.name}"
            blocks = re.split(r"(?m)^#{80}\n", f.read_text())[1:]
            keep = [b for b in blocks if (re.search(r"sent_id = (\S+)", b) or [None, None])[1] in gold[f.stem]]
            g.write_text(convert("".join("#" * 80 + "\n" + b for b in keep)))   # gold sentences only; same layout normalisation as ours
            res["UMR release (layout-normalised)"][f.stem] = validate(g)
    (config.results_dir("03_validator") / f"ours_sentence_level_messages{a.suffix}.txt").write_text(
        "\n".join(f"{d}\t{m}" for d in sorted(res["ours (v2)"]) for m in LAST_MESSAGES.get(d, [])) + "\n")
    summary = {}
    for side, docs in res.items():
        sents = sum(s for s, _ in docs.values())
        tot = collections.Counter()
        for _, tags in docs.values():
            tot.update(tags)
        groups = collections.Counter()
        for t, c in tot.items():
            groups[group(t)] += c
        summary[side] = {"documents": len(docs), "sentences": sents, "by_group": dict(groups),
                         "by_tag": dict(tot.most_common()), "per_sentence": {g: round(c / sents, 3) for g, c in groups.items()},
                         "docs_with_no_sentence_level_error": sum(1 for _, tags in docs.values() if not any(group(t) in ("Sentence", "Alignment") for t in tags))}
    out = config.results_dir("03_validator")
    (out / f"validator_n{a.n}{a.suffix}.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({s: {k: v for k, v in x.items() if k != "by_tag"} for s, x in summary.items()}, indent=1))
    for s, x in summary.items():
        print("\n", s, "top tags:", dict(list(x["by_tag"].items())[:8]))


if __name__ == "__main__":
    main()
