# propbank/: PropBank frame inventory and FAISS index

The concept/role inventory of the project (PropBank rolesets) and a similarity index over it.
Run everything from anywhere: default paths are relative to this folder.

| path | what |
|---|---|
| `extract_frames.py` | downloads the PropBank frames (GitHub zip) and writes `data/frames.jsonl` and `data/lemma_map.jsonl` |
| `build_index.py` | embeds every frame with `BAAI/bge-base-en-v1.5` and writes `data/frames.faiss` (inner product on L2-normalised vectors; `--strategy full\|compact\|id_name`) |
| `retriever.py` | `PropBankRetriever`: lemma lookup (`get_candidate_frames_for_word`) and FAISS search (`query`), plus a small CLI |
| `data/frames.jsonl` | 11,198 frames: `frame_id`, `lemma`, `name`, `roles_list`, `roles_detail`, `aliases` (no example sentences) |
| `data/lemma_map.jsonl` | lemma or alias -> candidate frame ids |
| `data/frames.faiss` | the index (34 MB, same row order as `frames.jsonl`) |
| `requirements.txt` | torch, transformers, faiss-cpu, numpy |

## Commands
```bash
venv/bin/python propbank/extract_frames.py                 # step 1 (needs network)
venv/bin/python propbank/build_index.py --strategy full    # step 2
venv/bin/python propbank/retriever.py --lemma destroy      # try it
venv/bin/python propbank/retriever.py --query "demolish a building" --top-k 5
```
macOS: faiss and torch in one process segfault unless faiss is imported first (set `OMP_NUM_THREADS=1`, `KMP_DUPLICATE_LIB_OK=TRUE`). Offline: `HF_HUB_OFFLINE=1`, bge-base is cached.

## Who uses it
- `frames.jsonl`: read directly by the gate and the improvement scripts in `dataset/code/` (`gate/check.py`, `gate/validate.py`, `gate/standardize.py`, `improve/rules_check.py`, `improve/judge.py`); also named as the frame inventory in `dataset/guidelines/spec.json` and the guidelines.
- `frames.faiss`, `lemma_map.jsonl`, `retriever.py`: only `dataset/code/improve/frame_hints.py` (frame hints for the review files; senses are listed, not ranked).
- Not used by the trainers: `training/` reads `umr_curated/data/inventory.jsonl`, which is a separate file.

## Notes
- The first design (retrieval loss and hybrid retrieval inside the old BiLAD trainer) is not in the current parser; the index is only a review aid now.
- Changing the file names in `data/` breaks the consumers above; keep them.
