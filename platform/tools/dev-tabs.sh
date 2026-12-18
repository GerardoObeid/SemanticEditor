#!/bin/bash
# Opens one Terminal window per service, each following its log (macOS Terminal). Closing them does not stop the services.
DIR="$(cd "$(dirname "$0")/.." && pwd)"
for name in web api parser editor frames; do
  osascript -e "tell application \"Terminal\" to do script \"cd '$DIR' && printf '\\\\033]0;$name\\\\007' && bash tools/logs.sh $name\"" >/dev/null
done
osascript -e 'tell application "Terminal" to activate' >/dev/null
