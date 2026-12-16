#!/usr/bin/env bash
# Hardware-acceleration subsystem, end to end:
#   train the edge classifier -> 8-bit integers -> HLS C++ (bit-exact check) -> closed-loop optimisation.
# Needs ~/solar/work/crops_IR.npy (code/make_crops.py, part of run_stage2.sh).
# Usage: bash hw/run_hw.sh [target_us] [strategy] [iterations]      e.g.  bash hw/run_hw.sh 1000 llm 8
set -euo pipefail
cd "$(dirname "$0")/.."
TARGET=${1:-1000}; STRATEGY=${2:-rule}; ITERS=${3:-6}
R=${SOLAR_ROOT:-$HOME/solar}

[ -f "$R/hw_out/edge/edge_model.json" ] || python hw/edge/train_edge.py
python hw/edge/gen_hls.py                     # also proves the C++ kernel equals the integer reference

if bash hw/flow/check_env.sh; then
  python hw/agent/optimize.py --target-us "$TARGET" --strategy "$STRATEGY" --iters "$ITERS"
else
  echo "!! EDA flow not available on this machine - running the analytic model instead (not a measurement)"
  python hw/agent/optimize.py --target-us "$TARGET" --strategy "$STRATEGY" --iters "$ITERS" --dry-run
fi
