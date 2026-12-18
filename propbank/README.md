# propbank/: PropBank frame inventory and FAISS index

This is the concept/role inventory of our project (PropBank rolesets) and a similarity index we built over it.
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
- Our trainers do not use it: `training/` reads `umr_curated/data/inventory.jsonl`, which is a separate file.

## Notes
- Our first design (retrieval loss and hybrid retrieval inside the old BiLAD trainer) is not in the current parser; we now use the index only as a review aid.
- If we change the file names in `data/`, the consumers above break, so we keep them.

## 2026-12-14: 10 rolesets added (check, rend)
`frames/check.xml` and `frames/rend.xml` are malformed in the upstream repository (check.xml line 304: an
`<arg>` closed by `</rel>`; rend.xml line 38: an unquoted `src` attribute), and `extract_frames.py` skips any
file that does not parse, without a warning. Comparing the repository's file list (GitHub API) with
`frames.jsonl` gave 81 candidate files; downloaded and parsed, only these two were really missing. After
repairing the two lines in a copy, their 10 rolesets (check-01/03/07/08, check_in-02/04, check_out-05/09,
check_up-06, rend-01) were APPENDED to `frames.jsonl` (11,208 lines; the existing rows keep their order),
added to `lemma_map.jsonl`, and their vectors appended to `frames.faiss` (same strategy `full`; re-embedding an
existing row gives the stored vector, cosine 1.0). A full re-extraction should repair or report malformed
files instead of skipping them. Not changed: `umr_curated/data/inventory.jsonl` (the trainers' inventory),
which also has no `check`. The frozen v2 data has 12 `check-00` nodes that the gate now reports.
