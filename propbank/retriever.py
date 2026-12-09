"""
PropBank retriever: lemma lookup + FAISS similarity search over the frame inventory.

Also a small CLI to try it: vector search, lemma lookup and argument schema inspection.
The device is chosen automatically (CUDA GPU -> Apple Silicon MPS -> CPU fallback).
"""

import argparse
import json
import os
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any

import faiss
import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer
import time

DATA = Path(__file__).resolve().parent / "data"  # defaults do not depend on the working directory
DEFAULT_JSONL_PATH = DATA / "frames.jsonl"
DEFAULT_FAISS_PATH = DATA / "frames.faiss"
DEFAULT_LEMMA_MAP_PATH = DATA / "lemma_map.jsonl"
DEFAULT_MODEL_NAME = "BAAI/bge-base-en-v1.5"  # Match the model used during index building

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"  # Limit OpenMP threads to avoid


def get_optimal_device(device_override: Optional[str] = None) -> Tuple[torch.device, str]:
    """Conditionally select the best available compute device (CUDA -> MPS -> CPU)."""
    if device_override:
        return torch.device(device_override), f"User-specified device: {device_override}"

    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        return torch.device("cuda"), f"NVIDIA CUDA GPU ({gpu_name})"
    elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
        return torch.device("mps"), "Apple Silicon MPS (Metal Performance Shaders)"
    else:
        return torch.device("cpu"), f"CPU ({os.cpu_count() or 1} cores)"


class PropBankRetriever:
    """Retriever class to query FAISS vectors and inspect raw frame argument schemas."""

    def __init__(
        self,
        jsonl_path: Path = DEFAULT_JSONL_PATH,
        faiss_path: Path = DEFAULT_FAISS_PATH,
        lemma_map_path: Path = DEFAULT_LEMMA_MAP_PATH,
        model_name: str = DEFAULT_MODEL_NAME,
        device: Optional[str] = None,
    ):
        self.jsonl_path = Path(jsonl_path)
        self.faiss_path = Path(faiss_path)
        self.lemma_map_path = Path(lemma_map_path)
        self.model_name = model_name

        if not self.jsonl_path.exists():
            raise FileNotFoundError(f"Missing metadata file {self.jsonl_path}")
        if not self.faiss_path.exists():
            raise FileNotFoundError(f"Missing FAISS index file {self.faiss_path}")

        # Load raw metadata
        self.frames_by_id: Dict[str, Dict[str, Any]] = {}
        self.frames_list: List[Dict[str, Any]] = []

        with self.jsonl_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    self.frames_list.append(rec)
                    self.frames_by_id[rec["frame_id"]] = rec

        # Load Lemma Map
        self.lemma_map: Dict[str, List[str]] = {}
        if self.lemma_map_path.exists():
            with self.lemma_map_path.open("r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        item = json.loads(line)
                        self.lemma_map[item["lemma"]] = item["frames"]

        # Load FAISS index
        print(f"[Test] Loading FAISS index from {self.faiss_path}...")
        self.index = faiss.read_index(str(self.faiss_path))

        # Conditional device setup
        self.device, device_desc = get_optimal_device(device)
        print(f"[Test] Compute Accelerator: {device_desc}")

        print(f"[Test] Loading model: {model_name}...")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModel.from_pretrained(model_name, trust_remote_code=True).to(self.device)
        self.model.eval()

    def get_frame_schema(self, frame_id: str) -> Optional[Dict[str, Any]]:
        """Return raw frame record including valid argument list and descriptions."""
        return self.frames_by_id.get(frame_id)

    def get_candidate_frames_for_word(self, word: str) -> List[Dict[str, Any]]:
        """Get all candidate PropBank frames and raw argument schemas for a given word/lemma."""
        frame_ids = self.lemma_map.get(word.lower().strip(), [])
        return [self.frames_by_id[fid] for fid in frame_ids if fid in self.frames_by_id]

    def encode_text(self, text: str) -> np.ndarray:
        """Encode single text query into L2-normalized vector."""
        # Optional prefix formatting if using Nomic
        if "nomic" in self.model_name.lower() and not text.startswith("search_query:"):
            text = f"search_query: {text}"

        with torch.no_grad():
            inputs = self.tokenizer(
                [text],
                padding=True,
                truncation=True,
                max_length=256,
                return_tensors="pt",
            ).to(self.device)

            outputs = self.model(**inputs)
            attention_mask = inputs["attention_mask"].unsqueeze(-1)
            token_embeddings = outputs.last_hidden_state
            sum_embeddings = torch.sum(token_embeddings * attention_mask, dim=1)
            sum_mask = torch.clamp(attention_mask.sum(dim=1), min=1e-9)
            mean_pooled = sum_embeddings / sum_mask
            l2_norm = F.normalize(mean_pooled, p=2, dim=1)
            return l2_norm.cpu().numpy().astype(np.float32)

    def query(self, query_str: str, top_k: int = 5) -> List[Tuple[float, Dict[str, Any]]]:
        """Search vector index for top-K matching frames."""
        query_vec = self.encode_text(query_str)
        distances, indices = self.index.search(query_vec, top_k)

        results: List[Tuple[float, Dict[str, Any]]] = []
        for sim, idx in zip(distances[0], indices[0]):
            if idx < len(self.frames_list):
                results.append((float(sim), self.frames_list[idx]))

        return results


def print_search_results(query: str, results: List[Tuple[float, Dict[str, Any]]]):
    """Format and display vector search results from raw records."""
    print("\n" + "=" * 80)
    print(f'VECTOR QUERY: "{query}"')
    print("=" * 80)

    for rank, (score, frame) in enumerate(results, start=1):
        frame_id = frame.get("frame_id", "N/A")
        name = frame.get("name", "N/A")
        roles_list = frame.get("roles_list", [])
        roles_detail = frame.get("roles_detail", {})

        print(f"Rank {rank} | Sim Score: {score:.4f} | Frame: {frame_id}")
        print(f"  Name: {name}")
        print(f"  Allowed Args: {roles_list}")
        if roles_detail:
            roles_fmt = ", ".join(f"{k}={v}" for k, v in sorted(roles_detail.items()))
            print(f"  Role Descriptions: {roles_fmt}")
        print("-" * 80)


def print_word_lookup(word: str, frames: List[Dict[str, Any]]):
    """Format and display word lemma frame lookup."""
    print("\n" + "=" * 80)
    print(f'LEMMA LOOKUP FOR WORD: "{word}" ({len(frames)} candidate frames found)')
    print("=" * 80)

    for f in frames:
        print(f"• Frame ID: {f['frame_id']} | Name: \"{f['name']}\"")
        print(f"  Valid Roles: {f['roles_list']}")
        for arg, desc in f.get("roles_detail", {}).items():
            print(f"    - {arg}: {desc}")
        print("-" * 40)


def main():
    parser = argparse.ArgumentParser(
        description="Test FAISS index with conditional compute device selection."
    )
    parser.add_argument("--query", type=str, help="Search query string")
    parser.add_argument(
        "--lemma", type=str, help="Lookup candidate frames and argument schemas for a word lemma"
    )
    parser.add_argument("--top-k", type=int, default=10, help="Top K vector results")
    parser.add_argument("--interactive", action="store_true", help="Run interactive mode")
    parser.add_argument("--jsonl-path", type=Path, default=DEFAULT_JSONL_PATH)
    parser.add_argument("--faiss-path", type=Path, default=DEFAULT_FAISS_PATH)
    parser.add_argument("--lemma-map-path", type=Path, default=DEFAULT_LEMMA_MAP_PATH)
    parser.add_argument("--model-name", type=str, default=DEFAULT_MODEL_NAME)
    parser.add_argument(
        "--device", type=str, default="cpu", help="Override device ('cuda', 'mps', 'cpu')"
    )
    args = parser.parse_args()

    retriever = PropBankRetriever(
        jsonl_path=args.jsonl_path,
        faiss_path=args.faiss_path,
        lemma_map_path=args.lemma_map_path,
        model_name=args.model_name,
        device=args.device,
    )

    if args.lemma:
        candidate_frames = retriever.get_candidate_frames_for_word(args.lemma)
        print_word_lookup(args.lemma, candidate_frames)

    if args.query:
        results = retriever.query(args.query, top_k=args.top_k)
        print_search_results(args.query, results)

    if args.interactive or (not args.query and not args.lemma):
        print("\n--- Entering Interactive Mode (type 'exit' or 'quit' to stop) ---")
        while True:
            try:
                user_input = input("\nEnter search query or lemma > ").strip()
                if user_input.lower() in {"exit", "quit", ""}:
                    break
                start_time = time.time()
                results = retriever.query(user_input, top_k=args.top_k)
                end_time = time.time()
                print_search_results(user_input, results)

                print(f"Query time: {end_time - start_time:.2f} seconds")
            except (KeyboardInterrupt, EOFError):
                break


if __name__ == "__main__":
    main()
