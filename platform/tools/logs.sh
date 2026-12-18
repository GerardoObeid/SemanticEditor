#!/bin/bash
# pnpm logs            -> all services, each line prefixed with its name
# pnpm logs api        -> one service (web, api, parser, editor, idp)
cd "$(dirname "$0")/../.logs" 2>/dev/null || { echo "no logs yet: run pnpm dev" >&2; exit 1; }
if [ -n "$1" ]; then exec tail -n 200 -F "$1.log"; fi
for f in web api parser editor frames idp; do
  tail -n 20 -F "$f.log" 2>/dev/null | sed -u "s/^/[$f] /" &
done
trap 'kill 0' INT TERM
wait
