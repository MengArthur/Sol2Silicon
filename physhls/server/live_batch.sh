#!/usr/bin/env bash
# Real closed loop on the EDA server: the agent writes its own directives, every evaluate runs the real flow.
# Usage (in tmux, from anywhere):  bash ~/rv_final/physhls/server/live_batch.sh [PARALLEL] [REPEATS] [MODEL] [EFFORT]
#   e.g. live_batch.sh 3 1 sonnet   |   live_batch.sh 3 1 haiku medium (same Haiku setting as the 36-config experiments)
#   EXPLORE=1 live_batch.sh 3 1 sonnet  -> prompt asks the agent to use the whole evaluation budget (agent label .../explore)
#   1. copy the flow scripts into ~/rv_final/work (setup_flow.sh, also checks the tools)
#   2. train the saved RouteVision models for the live loop if missing (15 models, ~20 min on the GPU)
#   3. run Claude Code sessions: 6 kernels x {only HLS, prediction + tracing} x REPEATS
#   4. pack the results into ~/rv_live_results.tgz
# Re-running skips the trained models and reuses every design that already went through the flow.
set -u
PARALLEL=${1:-3}
REPEATS=${2:-1}
MODEL=${3:-sonnet}
EFFORT=${4:-}
EXPLORE=${EXPLORE:-}
SRC=$(cd "$(dirname "$0")/../.." && pwd)
ENVS=${ENVS:-$HOME/miniforge3/envs}
PY=$ENVS/physhls-train/bin/python
export PLAT=$SRC/orfs/flow/platforms/nangate45 PHYSHLS_WORK=$SRC/work ENVS
export PATH=$HOME/.local/bin:$PATH
cd "$SRC" || exit 1

echo "== 1. flow scripts  $(date)"
bash physhls/server/setup_flow.sh || exit 1
command -v claude >/dev/null || { echo "claude CLI not found: install it (see instructions) and log in once"; exit 1; }

echo "== 2. live RouteVision models  $(date)"
"$PY" physhls/train/live_models.py --seeds 3 || exit 1

echo "== 2b. flow self-test: one new design through place + predict + trace + route  $(date)"
"$PY" physhls/agent/live.py --selftest || exit 1

echo "== 3. Claude Code live sessions (parallel $PARALLEL, repeats $REPEATS, model $MODEL, effort ${EFFORT:-default}${EXPLORE:+, explore})  $(date)"
"$PY" physhls/agent/run_live.py --levels hls rv_trace --repeats "$REPEATS" --parallel "$PARALLEL" --model "$MODEL" ${EFFORT:+--effort "$EFFORT"} ${EXPLORE:+--explore}

echo "== 4. pack  $(date)"
bash physhls/server/pack_live.sh
echo "all done $(date)"
