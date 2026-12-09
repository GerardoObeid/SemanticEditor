#!/bin/bash
# Local edit-locator service (the router of graph_editing/: which sentences and nodes an edit request touches). Port 8102 (EDITOR_PORT to change). No LLM, no GPU.
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE TOKENIZERS_PARALLELISM=false
exec venv/bin/python -m uvicorn app:app --app-dir serving/editor --host 127.0.0.1 --port "${EDITOR_PORT:-8102}" --workers 1
