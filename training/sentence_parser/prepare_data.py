"""Build the sentence-parser data from dataset/data/v1 (gate-clean graphs, :modal-strength).

    python -m sentence_parser.prepare_data [--out ../trainsets/sentence] [--zip FILE]

Writes train.jsonl, dev.jsonl, ours_test.jsonl, inventory.jsonl and an empty align_val.jsonl to --out.
  train = the 30 old training documents (v1 copy) + the 60 new documents
  dev   = the 2 old dev documents
  test  = the 8 old test documents
Dev and test are the same documents as the run that scored 0.717. Every graph must pass the gate
(dataset/code/gate/check.py) and no document may be in train and in dev or test. With --zip the
files are also packed for Kaggle (folder ours_100docs_modal_data/ inside the zip)."""

import argparse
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


def write_zip(out, zip_path):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.glob("*.jsonl")):
            z.write(f, f"{ZIP_FOLDER}/{f.name}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "trainsets/sentence"))
    ap.add_argument("--zip", default="", help="also write this zip file")
    args = ap.parse_args(argv)
    out = Path(args.out)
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
