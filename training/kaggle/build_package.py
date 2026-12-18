"""Build the zips to upload as Kaggle datasets, into training/kaggle/dist/ (git-ignored).

    python training/kaggle/build_package.py            build the zips
    python training/kaggle/build_package.py --check    also verify them and the notebooks

Zips: umr_training_code.zip (the three packages), data_sentence_parser.zip, data_doclevel.zip,
adapter_sentence_parser.zip (skipped with a message when the adapter is missing)."""

import argparse
import ast
import json
import re
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRAINING = HERE.parent
ROOT = TRAINING.parent
DIST = HERE / "dist"
NOTEBOOKS = HERE / "notebooks"

PACKAGES = ("umr_training", "sentence_parser", "doclevel")
SENTENCE_FILES = ("train.jsonl", "dev.jsonl", "ours_test.jsonl", "inventory.jsonl")
DOCLEVEL_FILES = ("train.jsonl", "dev.jsonl", "test.jsonl")
ZIPS = {
    "pipeline": "pipeline_code.zip",
    "models": "pipeline_models.zip",
    "code": "umr_training_code.zip",
    "sentence": "data_sentence_parser.zip",
    "doclevel": "data_doclevel.zip",
    "adapter": "adapter_sentence_parser.zip",
}


def package_files(package):
    """The .py files of a package folder (no tests, no caches), sorted."""
    folder = TRAINING / package
    files = [p for p in sorted(folder.rglob("*.py")) if "__pycache__" not in p.parts]
    return [p for p in files if not p.name.startswith("test_")]


def write_zip(path, entries):
    """entries = [(file on disk, name inside the zip)]"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for source, name in entries:
            archive.write(source, name)
    print(
        f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 2**20:.1f} MB, {len(entries)} files)"
    )


def build_code():
    entries = []
    for package in PACKAGES:
        files = package_files(package)
        if not files:
            print(f"warning: package {package}/ has no .py files (not written yet?)")
        entries += [(f, str(f.relative_to(TRAINING))) for f in files]
    write_zip(DIST / ZIPS["code"], entries)


def build_data(key, folder_name, source_dir, files):
    missing = [f for f in files if not (source_dir / f).exists()]
    if missing:
        sys.exit(f"missing data files in {source_dir}: {missing}")
    entries = [(source_dir / f, f"{folder_name}/{f}") for f in files]
    write_zip(DIST / ZIPS[key], entries)


def build_adapter():
    folder = ROOT / "models" / "sentence_parser" / "adapter"
    files = [p for p in sorted(folder.glob("*")) if p.is_file()] if folder.is_dir() else []
    if not files:
        print(f"adapter not found in {folder}: {ZIPS['adapter']} skipped")
        return
    write_zip(DIST / ZIPS["adapter"], [(f, f"adapter_sentence_parser/{f.name}") for f in files])


PIPELINE_PACKAGES = ("umr_training", "sentence_parser", "doclevel", "alignment_probe")
PIPELINE_FOLDERS = ("pipeline", "dataset/code/gate", "dataset/code/doclevel")
PIPELINE_FILES = (
    "dataset/code/v2/check_v2.py",
    "dataset/code/v2/export_doc_umr.py",
    "dataset/code/v2/validate_doc_v2.py",
    "dataset/code/v2/doc_skeleton.py",
    "dataset/code/v2/doc_audit.py",
    "dataset/guidelines/examples.jsonl",
    "propbank/data/frames.jsonl",
    "umr_curated/data/inventory.jsonl",
)
# the three models of serving/models.json; the config inside the zip points to the same paths
PIPELINE_MODELS = (
    "models/sentence_parser/2026-12-11_v2/adapter",
    "models/doclevel/2026-12-11_v2/adapter",
    "models/doclevel/2026-12-11_v2/keep_tokens.json",
    "models/alignment_head/2026-12-11_v2",
)


def pipeline_entries():
    """(file on disk, name in the zip) for the code of the whole pipeline, laid out as in the project
    (pipeline/_paths.py finds the folders from its own place)."""
    entries = []
    for package in PIPELINE_PACKAGES:
        entries += [(f, str(f.relative_to(ROOT))) for f in package_files(package)]
    for folder in PIPELINE_FOLDERS:
        for f in sorted((ROOT / folder).glob("*.py")):
            entries.append((f, str(f.relative_to(ROOT))))
    for name in PIPELINE_FILES:
        entries.append((ROOT / name, name))
    entries.append((ROOT / "serving/models.json", "serving/models.json"))
    return entries


def build_pipeline():
    entries = pipeline_entries()
    missing = [str(s) for s, _ in entries if not s.exists()]
    if missing:
        sys.exit(f"missing files for the pipeline zip: {missing}")
    write_zip(DIST / ZIPS["pipeline"], entries)
    models = []
    for name in PIPELINE_MODELS:
        path = ROOT / name
        files = [p for p in sorted(path.rglob("*")) if p.is_file()] if path.is_dir() else [path]
        models += [(f, str(f.relative_to(ROOT))) for f in files if f.exists()]
    if len(models) < 8:
        sys.exit(f"models missing for the pipeline zip (found {len(models)} files)")
    write_zip(DIST / ZIPS["models"], models)


def build_all():
    build_code()
    build_pipeline()
    build_data("sentence", "data_sentence_parser", ROOT / "trainsets" / "sentence", SENTENCE_FILES)
    build_data("doclevel", "data_doclevel", ROOT / "trainsets" / "doclevel", DOCLEVEL_FILES)
    build_adapter()


def code_cells(notebook_path):
    """The source of every code cell, without the lines that start with ! or % (shell, magics)."""
    cells = json.loads(notebook_path.read_text())["cells"]
    sources = ["".join(c["source"]) for c in cells if c["cell_type"] == "code"]
    return [
        "\n".join(l for l in s.splitlines() if not l.lstrip().startswith(("!", "%")))
        for s in sources
    ]


def needed_modules(source):
    """The project modules a cell imports or runs with -m, as 'package/module.py' names."""
    names = set()
    for package, module in re.findall(r"from (\w+)(?:\.(\w+))? import", source):
        if package in PACKAGES:
            names.add(f"{package}/{module}.py" if module else f"{package}/__init__.py")
    for package, module in re.findall(r"\b(sentence_parser|doclevel)\.(\w+)", source):
        names.add(f"{package}/{module}.py")
    for package, imported in re.findall(r"from (umr_training) import ([\w, ]+)", source):
        names |= {f"{package}/{n.strip()}.py" for n in imported.split(",")}
    return names


def check_notebooks(code_names):
    problems = []
    notebooks = sorted(NOTEBOOKS.glob("*.ipynb"))
    if not notebooks:
        problems.append("no notebooks found: run build_notebooks.py")
    for path in notebooks:
        for number, source in enumerate(code_cells(path), 1):
            try:
                ast.parse(source)
            except SyntaxError as error:
                problems.append(f"{path.name} cell {number}: {error}")
            for name in sorted(needed_modules(source) - code_names):
                problems.append(f"{path.name} cell {number} needs {name}, not in the code zip")
        print(f"{path.name}: {len(code_cells(path))} code cells compile")
    return problems


def check_zip(key, expected):
    path = DIST / ZIPS[key]
    if not path.exists():
        return [f"{path.name} missing"]
    names = set(zipfile.ZipFile(path).namelist())
    return [f"{path.name} lacks {n}" for n in sorted(set(expected) - names)]


def check():
    """Verify the zips hold what the notebooks import and run, and that every cell compiles."""
    problems = []
    entries = {f"{p}/{f.name}" for p in PACKAGES for f in package_files(p)}
    required = {"umr_training/notebook.py", "doclevel/train.py", "doclevel/__init__.py"}
    required |= {"sentence_parser/train.py", "sentence_parser/predict.py"}
    problems += check_zip("code", required)
    problems += check_zip("sentence", [f"data_sentence_parser/{f}" for f in SENTENCE_FILES])
    problems += check_zip("doclevel", [f"data_doclevel/{f}" for f in DOCLEVEL_FILES])
    code_zip = DIST / ZIPS["code"]
    names = set(zipfile.ZipFile(code_zip).namelist()) if code_zip.exists() else entries
    problems += check_notebooks(names)
    for problem in problems:
        print("PROBLEM:", problem)
    print("check:", "FAILED" if problems else "ok")
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="verify the zips and the notebooks")
    args = ap.parse_args()
    build_all()
    if args.check:
        sys.exit(check())


if __name__ == "__main__":
    main()
