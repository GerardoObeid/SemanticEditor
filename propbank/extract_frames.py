"""
Phase 1: PropBank Frames Extractor for BiLAD.
Downloads PropBank XML frames, parses predicate rolesets, normalizes IDs to UMR syntax,
and outputs clean, raw frame records and lemma map to JSONL (NO formatting of embedding_text).
"""

import argparse
import io
import json
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Any, Set

DEFAULT_PROPBANK_URL = "https://github.com/propbank/propbank-frames/archive/refs/heads/main.zip"
DATA = Path(__file__).resolve().parent / "data"  # defaults do not depend on the working directory
DEFAULT_JSONL_PATH = DATA / "frames.jsonl"
DEFAULT_LEMMA_MAP_PATH = DATA / "lemma_map.jsonl"


def extract_propbank_frames(
    source_url: str = DEFAULT_PROPBANK_URL,
    output_jsonl: Path = DEFAULT_JSONL_PATH,
    output_lemma_map: Path = DEFAULT_LEMMA_MAP_PATH,
) -> List[Dict[str, Any]]:
    """Download PropBank XML files and extract pure raw frame structures."""
    print(f"[Extract] Downloading PropBank frames from {source_url}...")
    response = urllib.request.urlopen(source_url, timeout=120)
    data = response.read()

    extracted_frames: List[Dict[str, Any]] = []
    lemma_to_frames: Dict[str, Set[str]] = defaultdict(set)

    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        xml_files = [n for n in zf.namelist() if "/frames/" in n and n.endswith(".xml")]
        print(f"[Extract] Processing {len(xml_files)} XML frame files...")

        for name in xml_files:
            xml_bytes = zf.read(name)
            try:
                root = ET.fromstring(xml_bytes)
            except ET.ParseError:
                continue

            for predicate in root.iter("predicate"):
                lemma = predicate.get("lemma", "").strip().lower()
                for roleset in predicate.iter("roleset"):
                    raw_id = roleset.get("id", "").strip()
                    if not raw_id:
                        continue

                    # Normalize PropBank ID (e.g., 'approve.01' -> 'approve-01')
                    frame_id = raw_id.replace(".", "-")
                    roleset_name = (roleset.get("name") or "").strip()

                    # Extract numbered roles (ARG0 to ARG9)
                    roles_detail: Dict[str, str] = {}
                    roles_list: List[str] = []

                    for role in roleset.iter("role"):
                        n = (role.get("n") or "").strip()
                        descr = (role.get("descr") or "").strip()
                        if n.isdigit():
                            arg_key = f"ARG{n}"
                            roles_detail[arg_key] = descr
                            if arg_key not in roles_list:
                                roles_list.append(arg_key)

                    roles_list.sort()

                    # Extract aliases & populate lemma map
                    aliases = set()
                    if lemma:
                        lemma_to_frames[lemma].add(frame_id)

                    for alias in roleset.iter("alias"):
                        pos = (alias.get("pos") or "").strip()
                        text = (alias.text or "").strip().lower()
                        if text:
                            aliases.add((pos, text))
                            lemma_to_frames[text].add(frame_id)

                    # Pure raw record without embedding text pre-formatting
                    record = {
                        "frame_id": frame_id,
                        "lemma": lemma,
                        "name": roleset_name,
                        "roles_list": roles_list,
                        "roles_detail": roles_detail,
                        "aliases": [list(a) for a in sorted(aliases)],
                    }
                    extracted_frames.append(record)

    # Sort deterministically
    extracted_frames.sort(key=lambda x: str(x["frame_id"]))

    # Write frames JSONL
    output_path = Path(output_jsonl)
    print(f"[Extract] Writing {len(extracted_frames)} raw frame records to {output_path}...")
    with output_path.open("w", encoding="utf-8") as f:
        for frame in extracted_frames:
            f.write(json.dumps(frame, ensure_ascii=False) + "\n")

    # Write lemma map JSONL
    lemma_map_path = Path(output_lemma_map)
    print(
        f"[Extract] Writing lemma/alias index ({len(lemma_to_frames)} words) to {lemma_map_path}..."
    )
    with lemma_map_path.open("w", encoding="utf-8") as f:
        for word, frame_set in sorted(lemma_to_frames.items()):
            f.write(json.dumps({"lemma": word, "frames": sorted(list(frame_set))}) + "\n")

    print(f"[Extract] Done! Pure raw metadata exported to {output_path} and {lemma_map_path}.")
    return extracted_frames


def main():
    parser = argparse.ArgumentParser(
        description="Extract pure raw PropBank frame records to JSONL."
    )
    parser.add_argument(
        "--source-url", type=str, default=DEFAULT_PROPBANK_URL, help="URL to PropBank zip"
    )
    parser.add_argument(
        "--output-jsonl", type=Path, default=DEFAULT_JSONL_PATH, help="Path for frames JSONL"
    )
    parser.add_argument(
        "--output-lemma-map",
        type=Path,
        default=DEFAULT_LEMMA_MAP_PATH,
        help="Path for lemma map JSONL",
    )
    args = parser.parse_args()

    extract_propbank_frames(
        source_url=args.source_url,
        output_jsonl=args.output_jsonl,
        output_lemma_map=args.output_lemma_map,
    )


if __name__ == "__main__":
    main()
