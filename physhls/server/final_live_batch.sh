#!/usr/bin/env bash
# Final-workflow experiment (five-group experiment): Haiku medium, real closed loop,
# groups A B C E D, repeats fft=2 hist=2 others=5 (120 sessions), order shuffled, time budget 120 virtual minutes.
# Usage (in tmux):  bash ~/rv_final/physhls/server/final_live_batch.sh [PARALLEL]
# Re-running the same command continues where it stopped (--resume skips the finished cells), e.g. after the
# Claude usage limit stopped it.
set -u
PARALLEL=${1:-6}
SRC=$(cd "$(dirname "$0")/../.." && pwd)
ENVS=${ENVS:-$HOME/miniforge3/envs}
PY=$ENVS/physhls-train/bin/python
export PLAT=$SRC/orfs/flow/platforms/nangate45 PHYSHLS_WORK=$SRC/work ENVS
export PATH=$HOME/.local/bin:$PATH
cd "$SRC" || exit 1

echo "== 1. flow scripts  $(date)"
bash physhls/server/setup_flow.sh || exit 1
command -v claude >/dev/null || { echo "claude CLI not found"; exit 1; }

echo "== 2. live RouteVision models  $(date)"
"$PY" physhls/train/live_models.py --seeds 3 || exit 1

echo "== 2b. flow self-test  $(date)"
"$PY" physhls/agent/live.py --selftest || exit 1

echo "== 3. final-workflow sessions (parallel $PARALLEL)  $(date)"
rc=1
for try in 1 2 3 4 5 6; do
"$PY" physhls/agent/run_live.py --groups A B C E D --reps 'fft=2,hist=2,*=5' --model haiku --effort medium \
    --parallel "$PARALLEL" --budget-min 120 --soft-min 100 --hard-min 150 --seed 0 --resume \
    | tee -a physhls/agent/sessions_live/final_batch.txt
  rc=${PIPESTATUS[0]}
  { [ "$rc" -ge 128 ] || [ "$rc" = 3 ]; } && [ $try -lt 6 ] || break     # >= 128: killed by a signal (e.g. earlyoom); 3: some cells missing
  echo "!! run_live.py stopped early (exit $rc) $(date): going on with the missing sessions in 5 minutes"
  sleep 300
done

echo "== 4. summary + pack  $(date)"
"$PY" physhls/agent/analyze_live.py > /dev/null && cat physhls/agent/results/live_groups.md || echo "!! analyze_live.py failed"
bash physhls/server/pack_live.sh
if [ "$rc" = 0 ]; then
  echo "ALL 120 SESSIONS DONE $(date)"
else
  echo "!! NOT FINISHED (run_live.py exit $rc) $(date): run this same command again to go on"
  exit "$rc"
fi
