#!/bin/bash
# One command for the whole local stack: mock sign-in, parser (8101, reload), edit locator (8102, reload),
# API and web. Ctrl+C stops all of them.
cd "$(dirname "$0")/.."
ROOT="$(cd .. && pwd)"

# Everything started below is in this script's process group; on exit, stop the group.
trap 'trap - INT TERM EXIT; kill 0 2>/dev/null; wait 2>/dev/null' INT TERM EXIT

export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE TOKENIZERS_PARALLELISM=false

for port in 8101 8102 8103; do
  if lsof -ti "tcp:$port" >/dev/null 2>&1; then
    echo "port $port is already in use: run 'pnpm dev:stop' first" >&2
    exit 1
  fi
done

# Each service writes to its own log (tools/logs.sh shows them); this terminal stays quiet.
LOGS="$PWD/.logs"
mkdir -p "$LOGS"
: >"$LOGS/idp.log" ; : >"$LOGS/parser.log" ; : >"$LOGS/editor.log" ; : >"$LOGS/frames.log" ; : >"$LOGS/api.log" ; : >"$LOGS/web.log"

pnpm --filter @semproj/mock-idp start >"$LOGS/idp.log" 2>&1 &
(cd "$ROOT" && exec venv/bin/python -m uvicorn app:app --app-dir serving/parser --host 127.0.0.1 \
  --port "${PARSER_PORT:-8101}" --workers 1 --reload --reload-dir serving/parser --reload-dir pipeline) >"$LOGS/parser.log" 2>&1 &
(cd "$ROOT" && exec venv/bin/python -m uvicorn app:app --app-dir serving/editor --host 127.0.0.1 \
  --port "${EDITOR_PORT:-8102}" --workers 1 --reload --reload-dir serving/editor --reload-dir graph_editing) >"$LOGS/editor.log" 2>&1 &
(cd "$ROOT" && exec venv/bin/python -m uvicorn app:app --app-dir serving/frames --host 127.0.0.1 \
  --port "${FRAMES_PORT:-8103}" --workers 1) >"$LOGS/frames.log" 2>&1 &
pnpm --filter @semproj/api dev >"$LOGS/api.log" 2>&1 &
pnpm --filter @semproj/web dev >"$LOGS/web.log" 2>&1 &

echo "Running: web, api, parser (8101), editor locator (8102), frames (8103), mock sign-in."
echo "Logs in platform/.logs/. In other terminals: pnpm logs [name]  or  pnpm dev:tabs"
echo "Ctrl+C stops everything."
wait
