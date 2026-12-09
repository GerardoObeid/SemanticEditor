#!/bin/bash
# Phase 1: judge + repair of the flagged sentences of the 20 new documents (data/new_docs/judge/phase1_docs.json), GPT-5.4 mini, passes 1-3 (+4).
# Caps in EUR per pass (sum 5.5; the phase cap is 6.5, the whole budget 12). Resumable: run it again after a stop. Keys: AZURE_* from .env, never printed.
#   cd /Users/gerardo_obeid/Desktop/SEMPROJ && nohup dataset/code/history/run_phase1.sh > dataset/data/work/growth/new20.log 2>&1 &
set -e
cd "$(dirname "$0")/../../.."
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=1 KMP_DUPLICATE_LIB_OK=TRUE UMR_LLM_LIVE=1
D=dataset/code/improve; PY=venv/bin/python
echo "== pass 1 ($(date +%T))";  $PY $D/judge_growth.py --split new20 --live --cap 2.5
echo "== pass 2";                 $PY $D/judge_growth.py --split new20 --live --second --rounds 3 --patience 2 --cap 1.8
$PY $D/merge_passes.py new20 merged_new20.json judged judged2
echo "== pass 3";                 $PY $D/judge_growth.py --split new20 --live --third --rounds 3 --patience 2 --cap 1.2
$PY $D/merge_passes.py new20 merged3_new20.json judged judged2 judged3
echo "== done passes 1-3 ($(date +%T)); pass 4 is run by hand only if the cost per sentence allows it"
