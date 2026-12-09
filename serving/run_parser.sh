#!/bin/bash
# Local parser service for the platform. Port 8101 (override: PARSER_PORT). Models come from serving/models.json (override the file: SERVING_MODELS=/path/to/models.json).
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE TOKENIZERS_PARALLELISM=false
exec venv/bin/python -m uvicorn app:app --app-dir serving/parser --host 127.0.0.1 --port "${PARSER_PORT:-8101}" --workers 1
