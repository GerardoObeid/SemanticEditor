#!/usr/bin/env python3
import shutil
import subprocess
import json
from pathlib import Path

# Paths matching your layout
UMR_REPO_URL = "https://github.com/umr4nlp/umr-data.git"
TEMP_REPO_DIR = Path(".temp_raw_repo")
DATA_DIR = Path("data")
ENGLISH_DIR = DATA_DIR / "english"
MANIFEST_PATH = Path("dataset_manifest.json")


def run_command(cmd: str, cwd: Path = None) -> str:
    """Executes a shell command and returns output."""
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=cwd)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: '{cmd}'\nError: {res.stderr}")
    return res.stdout.strip()


def download_and_setup_umr():
    # 1. Clean existing temp folder if present
    if TEMP_REPO_DIR.exists():
        shutil.rmtree(TEMP_REPO_DIR)

    print(f"Cloning UMR 3.0 repository from {UMR_REPO_URL}...")
    run_command(f"git clone {UMR_REPO_URL} {TEMP_REPO_DIR}")

    commit_hash = run_command("git rev-parse HEAD", cwd=TEMP_REPO_DIR)
    print(f"\n[Phase 1] Pinned Git Commit Hash: {commit_hash}\n")

    # 2. Prepare data/english directory
    ENGLISH_DIR.mkdir(parents=True, exist_ok=True)
    english_file_count = 0

    # 3. Copy only UMR annotation files from 'english' subdirectories
    for file_path in TEMP_REPO_DIR.rglob("*"):
        if file_path.is_file() and not file_path.name.startswith("."):
            path_parts = [p.lower() for p in file_path.parts]
            # Filter strictly for data files under 'english' folders
            if "english" in path_parts:
                dest_path = ENGLISH_DIR / file_path.name
                shutil.copy2(file_path, dest_path)
                english_file_count += 1

    print(f"Extracted {english_file_count} English UMR data files to '{ENGLISH_DIR}'.")

    # 4. Write dataset_manifest.json at root level
    metadata = {
        "source_repo": UMR_REPO_URL,
        "commit_hash": commit_hash,
        "english_file_count": english_file_count,
        "data_directory": str(ENGLISH_DIR),
        "licence": "CC BY-SA 4.0",
    }

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"Manifest written to '{MANIFEST_PATH}'.")

    # 5. Clean up temporary clone directory
    print("Cleaning up temporary git clone...")
    shutil.rmtree(TEMP_REPO_DIR)
    print("Done! Local scripts and statistics files were preserved.")


if __name__ == "__main__":
    download_and_setup_umr()
