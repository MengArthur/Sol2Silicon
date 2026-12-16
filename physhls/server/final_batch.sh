#!/usr/bin/env bash
# Final-project batch on the EDA server; everything runs inside the server, in ~/rv_final (not /tmp).
# Usage (in tmux):  bash ~/rv_final/physhls/server/final_batch.sh [JOBS]
#   part A (~3 h): unseen kernels (72) + HIER=1 tracing checks (8) + trace index + RouteVision seed ensembles
#                  -> ~/rv_final_results.tgz   (already enough for the agent experiments)
#   part B (~6 h): re-run the 132 training layouts (their placed.def was lost with /tmp) + trace index
#                  -> ~/rv_final_results.tgz again, now with tracing for every kernel
# Re-running the script skips every finished layout.
set -u
JOBS=${1:-2}
SRC=$(cd "$(dirname "$0")/../.." && pwd)
WORK=$SRC/work
ENVS=${ENVS:-$HOME/miniforge3/envs}
export PLAT=$SRC/orfs/flow/platforms/nangate45
bash "$SRC/physhls/server/setup_flow.sh" || exit 1

trace_and_pack() {
  "$ENVS/physhls-yosys/bin/python" "$WORK/server/trace_index.py" --all "$WORK/runs" "$WORK/kernels" | tail -n 5
  bash "$SRC/physhls/server/pack_results.sh" "$SRC" "$WORK"
}

echo "== A1. real flow for the unseen kernels"
(cd "$WORK" && bash server/run_batch.sh configs/unseen.txt "$JOBS")
echo "== A2. tracing check: 8 configurations with the HLS module hierarchy kept (HIER=1)"
(cd "$WORK" && HIER=1 bash server/run_batch.sh configs/hier_check.txt "$JOBS")
echo "== A3. RouteVision seed ensembles (leave-one-kernel-out + unseen kernels)"
(cd "$SRC" && "$ENVS/physhls-train/bin/python" physhls/train/folds.py --seeds 3 --out physhls/train/out_folds \
   --unseen-runs "$WORK/runs" --unseen-list physhls/configs/unseen.txt)
echo "== A4. trace index + pack (part A)"
trace_and_pack

echo "== B1. re-run the 132 training layouts (for their placed.def)"
(cd "$WORK" && bash server/run_batch.sh configs/dataset.txt "$JOBS")
echo "== B2. trace index + pack (part B)"
trace_and_pack
echo "all done"
