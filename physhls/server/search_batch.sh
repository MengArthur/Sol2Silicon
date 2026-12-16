#!/usr/bin/env bash
# Non-LLM search baselines for the real closed loop (physhls/agent/search_baseline.py), on the EDA server.
# Same tools, budget (12 evaluations) and scoring as the Claude Code sessions; the search writes its own directives.
# Usage (in tmux):  bash ~/rv_final/physhls/server/search_batch.sh [PARALLEL] [SEEDS]
#   e.g. search_batch.sh 6 3
#   1. flow scripts (setup_flow.sh)   2. live RouteVision models (skipped when present)
#   3. greedy (6 kernels x {hls, rv}) first, then random search (SEEDS seeds x 6 kernels x {hls, rv})
#   4. pack everything in sessions_live + work/live_runs into ~/rv_live_results.tgz
# Safe to stop with Ctrl-C at any time and run step 4 alone:  bash ~/rv_final/physhls/server/pack_live.sh
# Re-running reuses every design that already went through the flow.
set -u
PARALLEL=${1:-6}
SEEDS=${2:-3}
SRC=$(cd "$(dirname "$0")/../.." && pwd)
ENVS=${ENVS:-$HOME/miniforge3/envs}
PY=$ENVS/physhls-train/bin/python
export PLAT=$SRC/orfs/flow/platforms/nangate45 PHYSHLS_WORK=$SRC/work ENVS PYTHONUTF8=1
export LIVE_FLOW_TIMEOUT=${LIVE_FLOW_TIMEOUT:-1500}     # per flow stage; random designs can blow up HLS
cd "$SRC" || exit 1

echo "== 1. flow scripts  $(date)"
bash physhls/server/setup_flow.sh || exit 1

echo "== 2. live RouteVision models  $(date)"
"$PY" physhls/train/live_models.py --seeds 3 || exit 1

echo "== 3a. greedy search (parallel $PARALLEL)  $(date)"
"$PY" physhls/agent/search_baseline.py --methods greedy --parallel "$PARALLEL" 2>&1 | tee -a physhls/agent/sessions_live/search_batch.txt

echo "== 3b. random search ($SEEDS seeds, parallel $PARALLEL)  $(date)"
"$PY" physhls/agent/search_baseline.py --methods random --seeds "$SEEDS" --parallel "$PARALLEL" 2>&1 | tee -a physhls/agent/sessions_live/search_batch.txt

echo "== 4. pack  $(date)"
bash physhls/server/pack_live.sh
echo "all done $(date)"
