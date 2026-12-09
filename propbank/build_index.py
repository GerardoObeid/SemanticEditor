"""
Builds data/frames.faiss from data/frames.jsonl.

Embeddings come from BAAI/bge-base-en-v1.5 (or facebook/bart-base), L2-normalised, so the
inner product is the cosine similarity. Runs in plain PyTorch, no Ollama needed.
"""

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import faiss
import numpy as np
import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer
import time

# Environment variables to prevent OpenMP crashes between PyTorch and FAISS
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
os.environ["OMP_NUM_THREADS"] = "1"

DATA = Path(__file__).resolve().parent / "data"  # defaults do not depend on the working directory
DEFAULT_JSONL_PATH = DATA / "frames.jsonl"
DEFAULT_FAISS_PATH = DATA / "frames.faiss"
DEFAULT_MODEL_NAME = "BAAI/bge-base-en-v1.5"  # Standard, rock-solid 768-dim SOTA embedding model

start = time.time()


def get_optimal_device(device_override: Optional[str] = None) -> Tuple[torch.device, str]:
    """Select compute hardware (CUDA GPU -> MPS -> CPU)."""
    if device_override:
        return torch.device(device_override), f"User-specified device: {device_override}"

    if torch.cuda.is_available():
        gpu_name = torch.cuda.get_device_name(0)
        return torch.device("cuda"), f"NVIDIA CUDA GPU ({gpu_name})"
    elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
        return torch.device("mps"), "Apple Silicon MPS"
    else:
        return torch.device("cpu"), f"CPU ({os.cpu_count() or 1} cores)"


def format_embedding_text(
    frame: Dict[str, Any], strategy: str = "full", model_name: str = DEFAULT_MODEL_NAME
) -> str:
    """Format frame text and add model prefixes if required."""
    frame_id = frame.get("frame_id", "")
    name = frame.get("name", "")
    roles_detail = frame.get("roles_detail", {})
    roles_list = frame.get("roles_list", [])

    if strategy == "full":
        role_str = "; ".join(f"{k}: {v}" for k, v in sorted(roles_detail.items()))
        raw_text = f"{frame_id}: {name}"
        if role_str:
            raw_text += f"; {role_str}"
    elif strategy == "compact":
        role_str = ", ".join(roles_list)
        raw_text = f"{frame_id}: {name} [{role_str}]" if role_str else f"{frame_id}: {name}"
    elif strategy == "id_name":
        raw_text = f"{frame_id}: {name}"
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    # BGE models work best without prefix or with passage prefix
    if "nomic" in model_name.lower():
        return f"search_document: {raw_text}"
    return raw_text


def build_faiss_index(
    input_jsonl: Path = DEFAULT_JSONL_PATH,
    output_faiss: Path = DEFAULT_FAISS_PATH,
    model_name: str = DEFAULT_MODEL_NAME,
    strategy: str = "full",
    batch_size: int = 128,
    device: Optional[str] = None,
):
    """Encode vectors using standard Hugging Face model and build FAISS index."""
    input_path = Path(input_jsonl)
    output_path = Path(output_faiss)

    if not input_path.exists():
        raise FileNotFoundError(f"Missing input file {input_path}. Run extract_propbank.py first.")

    frames: List[Dict[str, Any]] = []
    with input_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                frames.append(json.loads(line))

    texts = [format_embedding_text(f, strategy=strategy, model_name=model_name) for f in frames]
    print(f"[Build] Loaded {len(frames)} frame records from {input_path}.")
    print(f"[Build] Model: '{model_name}' | Strategy: '{strategy}' | Sample text -> \"{texts[0]}\"")

    device_obj, device_desc = get_optimal_device(device)
    print(f"[Build] Accelerator: {device_desc}")

    # Load Tokenizer & Model
    print(f"[Build] Loading Hugging Face model '{model_name}'...")
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModel.from_pretrained(model_name, trust_remote_code=True).to(device_obj)
    model.eval()

    embeddings_list: List[np.ndarray] = []

    with torch.no_grad():
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i : i + batch_size]
            inputs = tokenizer(
                batch_texts,
                padding=True,
                truncation=True,
                max_length=256,
                return_tensors="pt",
            ).to(device_obj)

            outputs = model(**inputs)

            # Mean pooling
            attention_mask = inputs["attention_mask"].unsqueeze(-1)
            token_embeddings = outputs.last_hidden_state
            sum_embeddings = torch.sum(token_embeddings * attention_mask, dim=1)
            sum_mask = torch.clamp(attention_mask.sum(dim=1), min=1e-9)
            mean_pooled = sum_embeddings / sum_mask

            # L2 Normalization
            l2_norm = F.normalize(mean_pooled, p=2, dim=1)
            embeddings_list.append(l2_norm.cpu().numpy())

            if (i // batch_size + 1) % 20 == 0 or (i + batch_size) >= len(texts):
                print(f"[Build] Encoded {min(i + batch_size, len(texts))}/{len(texts)} frames...")

    all_embeddings = np.vstack(embeddings_list).astype(np.float32)
    embedding_dim = all_embeddings.shape[1]
    print(f"[Build] Matrix shape: {all_embeddings.shape} ({embedding_dim} dimensions)")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Build FAISS Inner-Product Index
    index = faiss.IndexFlatIP(embedding_dim)
    index.add(all_embeddings)

    faiss.write_index(index, str(output_path))
    print(f"[Build] Saved FAISS index to {output_path}.")


def main():
    parser = argparse.ArgumentParser(description="Build FAISS index natively in PyTorch.")
    parser.add_argument("--input-jsonl", type=Path, default=DEFAULT_JSONL_PATH)
    parser.add_argument("--output-faiss", type=Path, default=DEFAULT_FAISS_PATH)
    parser.add_argument(
        "--model-name",
        type=str,
        default=DEFAULT_MODEL_NAME,
        help="Model name (e.g. 'BAAI/bge-base-en-v1.5' or 'facebook/bart-base')",
    )
    parser.add_argument(
        "--strategy", type=str, default="full", choices=["full", "compact", "id_name"]
    )
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--device", type=str, default="cpu", help="Device ('cpu', 'mps', 'cuda')")
    args = parser.parse_args()

    build_faiss_index(
        input_jsonl=args.input_jsonl,
        output_faiss=args.output_faiss,
        model_name=args.model_name,
        strategy=args.strategy,
        batch_size=args.batch_size,
        device=args.device,
    )


if __name__ == "__main__":
    main()
    print(f"[Build] Total time: {time.time() - start:.2f} seconds.")
