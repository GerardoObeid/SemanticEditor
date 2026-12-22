"""Build the sentence-parser data, from dataset/data/v3 (default), v3 + expansion, v2 or v1.

    python -m sentence_parser.prepare_data [--source v3|v3+expansion|v2|v1] [--out ../trainsets/sentence] [--zip FILE]

Writes train.jsonl, dev.jsonl, ours_test.jsonl, inventory.jsonl and an empty align_val.jsonl to --out.

v3: the reviewed (gold) documents of dataset/data/v3/reviewed by the project split
    (dataset/data/v3/splits.json, made by `python -m umr_training.project_split`: gold train 70%, dev 10%, test 20%,
    stratified by source; the old test_frozen / test_extra / dev documents are inside). Test goes to
    ours_test.jsonl with `subset` = test_frozen | test_extra | test. Gate: dataset/code/v2/check_v2.py on every reviewed graph.
v3+expansion: the same, plus the kept sentences of dataset/data/v3/expansion/model_output (silver, not
    reviewed by a person): its train part joins train; its test (15%) and dev (10%) parts are written
    to silver_test.jsonl and silver_dev.jsonl (score apart; choose checkpoints on the gold dev).
    Rows with `excluded` are skipped. A document in two splits stops the build.
v2: the documents of dataset/data/v2/splits.json (split by document). ours_test.jsonl holds the
    8 documents of the earlier test (`subset` = test_frozen) and the extra test documents
    (`subset` = test_extra). Text is the original spelling (the prompt reads `text_raw`).
    Every graph must pass the v2 gate (dataset/code/v2/check_v2.py).
v1: train = the 30 old training documents + the 60 new documents, dev = the 2 old dev documents,
    test = the 8 old test documents (the run that scored 0.717). Gate: dataset/code/gate/check.py.

In both, no document may be in two splits. With --zip the files are also packed for Kaggle
(folder ours_100docs_modal_data/ inside the zip)."""

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

from umr_training import jsonl

ROOT = Path(__file__).resolve().parents[2]
V1 = ROOT / "dataset/data/v1"
INVENTORY = ROOT / "umr_curated/data/inventory.jsonl"
NEW_FILES = ("new20/final_phase1.jsonl", "new40/final_phase2.jsonl")
ZIP_FOLDER = "ours_100docs_modal_data"  # the folder name the Kaggle notebooks look for


def new_document_row(row):
    """A row of the new documents in the layout of the old splits."""
    return {
        "uid": row["sent_id"],
        "doc_id": row["doc_id"],
        "cluster": row["doc_id"],
        "tier": "ours_new",
        "text": row["text"],
        "text_raw": row["text"],
        "graph": row["graph"],
        "n_copies": 1,
    }


def new_rows():
    """Rows of the 60 new documents, sorted by uid."""
    rows = [new_document_row(r) for name in NEW_FILES for r in jsonl.read(V1 / name)]
    return sorted(rows, key=lambda r: r["uid"])


def v2_row(row, subset=""):
    """A sentence of dataset/data/v2 in the layout the trainer reads."""
    out = {
        "uid": row["sent_id"],
        "doc_id": row["doc_id"],
        "cluster": row["doc_id"],
        "tier": "ours_v2",
        "text": row["text"],
        "text_raw": row["text"],
        "graph": row["graph"],
        "n_copies": 1,
    }
    if subset:
        out["subset"] = subset
    return out


def v2_splits(splits_file=None, sentences_file=None):
    """{"train", "dev", "ours_test"} rows of the v2 sentences, by the documents of a splits file
    (default dataset/data/v2/splits.json; any key but train and dev is a test subset)."""
    v2 = ROOT / "dataset/data/v2"
    plan = json.loads(Path(splits_file or v2 / "splits.json").read_text())
    sentences = jsonl.read(sentences_file or v2 / "sentences.jsonl")
    where = {}
    for name in plan:
        for doc in plan[name]:
            assert doc not in where, f"{doc} is in {where[doc]} and {name}"
            where[doc] = name
    missing = {s["doc_id"] for s in sentences} - set(where)
    assert not missing, f"documents without a split: {sorted(missing)[:5]}"
    splits = {"train": [], "dev": [], "ours_test": []}
    for s in sentences:
        name = where[s["doc_id"]]
        if name in ("train", "dev"):
            splits[name].append(v2_row(s))
        else:
            splits["ours_test"].append(v2_row(s, name))
    return splits


def v3_splits(expansion=False, splits_file=None, sentences_file=None):
    """Rows of dataset v3 by the project split (dataset/data/v3/splits.json, made by
    umr_training.project_split): {"train", "dev", "ours_test"} from the reviewed (gold) documents, and with
    expansion=True also the kept expansion rows: its train part joins "train", and "silver_dev" and
    "silver_test" are separate lists (score them apart from the gold ones)."""
    v3 = ROOT / "dataset/data/v3"
    plan = json.loads(Path(splits_file or v3 / "splits.json").read_text())
    where = {d: ("gold", name) for name, docs in plan["gold"].items() for d in docs}
    where |= {d: ("silver", name) for name, docs in plan["silver"].items() for d in docs}
    splits = {"train": [], "dev": [], "ours_test": []}
    for s in jsonl.read(sentences_file or v3 / "reviewed/sentences.jsonl"):
        part, name = where[s["doc_id"]]
        assert part == "gold", f"{s['doc_id']} is reviewed but listed as silver"
        row = v2_row(s, name if name.startswith("test") else "")
        row["tier"] = "v3_reviewed"
        splits["train" if name == "train" else "dev" if name == "dev" else "ours_test"].append(row)
    if expansion:
        splits |= {"silver_dev": [], "silver_test": []}
        for s in jsonl.read(v3 / "expansion/model_output/sentences.jsonl"):
            if s.get("excluded"):
                continue
            part, name = where[s["doc_id"]]
            assert part == "silver", f"{s['doc_id']} is in the expansion but listed as gold"
            row = v2_row({**s, "sent_id": s["uid"]})
            row["tier"] = "v3_expansion"
            splits["train" if name == "train" else "silver_" + name].append(row)
    return splits


def check_v2(splits):
    """Stop when a graph fails the v2 gate or lacks modal values."""
    sys.path.insert(0, str(ROOT / "dataset/code/v2"))
    import check_v2 as gate

    for name, rows in splits.items():
        bad = [r["uid"] for r in rows if gate.check(r["graph"])]
        assert not bad, f"{name}: gate failures {bad[:5]}"


def check_splits(splits):
    """Stop when a graph fails the gate, lacks modal values, or a document is in two splits."""
    sys.path.insert(0, str(ROOT / "dataset/code/gate"))
    import check

    for name, rows in splits.items():
        bad = [r["uid"] for r in rows if check.check(r["graph"])]
        assert not bad, f"{name}: gate failures {bad[:5]}"
        assert all(":modal-strength" in r["graph"] for r in rows[:50]), "modal values missing"
    docs = {name: {r["doc_id"] for r in rows} for name, rows in splits.items()}
    assert not docs["train"] & (docs["dev"] | docs["ours_test"]), "a document is in two splits"


def check_no_leak(splits):
    """Stop when a document of any dev or test list (gold or silver) is also in train."""
    train = {r["doc_id"] for r in splits["train"]}
    for name in (k for k in splits if k != "train"):
        both = train & {r["doc_id"] for r in splits[name]}
        assert not both, f"{name} documents are in train: {sorted(both)[:5]}"


def write_zip(out, zip_path):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.glob("*.jsonl")):
            z.write(f, f"{ZIP_FOLDER}/{f.name}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", choices=("v3", "v3+expansion", "v2", "v1"), default="v3")
    ap.add_argument("--out", default=str(ROOT / "trainsets/sentence"))
    ap.add_argument("--zip", default="", help="also write this zip file")
    ap.add_argument("--skip-gate", action="store_true", help="do not run the structure gate (your own data)")
    ap.add_argument("--splits", default="", help="v2/v3: splits file of umr_training.splits (default: the project's)")
    ap.add_argument("--sentences", default="", help="v2/v3: sentences.jsonl (default: the source's own)")
    args = ap.parse_args(argv)
    out = Path(args.out)
    if args.source in ("v3", "v3+expansion"):
        splits = v3_splits(args.source == "v3+expansion", args.splits or None, args.sentences or None)
        if not args.skip_gate:  # the expansion is silver and is not gated
            check_v2({k: [r for r in v if r["tier"] == "v3_reviewed"] for k, v in splits.items()})
        check_no_leak(splits)
        old_train, new = [], splits["train"]
    elif args.source == "v2":
        splits = v2_splits(args.splits or None, args.sentences or None)
        if not args.skip_gate:
            check_v2(splits)
        old_train, new = [], splits["train"]
    else:
        old_train = jsonl.read(V1 / "old40/train.jsonl")
        new = new_rows()
        splits = {
            "train": old_train + new,
            "dev": jsonl.read(V1 / "old40/dev.jsonl"),
            "ours_test": jsonl.read(V1 / "old40/ours_test.jsonl"),
        }
        check_splits(splits)
    for name, rows in splits.items():
        jsonl.write(out / f"{name}.jsonl", rows)
    shutil.copy(INVENTORY, out / "inventory.jsonl")
    (out / "align_val.jsonl").write_text("")
    count = {name: len({r["doc_id"] for r in rows}) for name, rows in splits.items()}
    print(
        f"train {len(splits['train'])} sentences / {count['train']} docs (old {len(old_train)} + "
        f"new {len(new)}), dev {len(splits['dev'])} / {count['dev']}, "
        f"test {len(splits['ours_test'])} / {count['ours_test']}"
    )
    if args.zip:
        write_zip(out, args.zip)
        print("wrote", args.zip)


if __name__ == "__main__":
    main()
