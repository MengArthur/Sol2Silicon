#!/usr/bin/env bash
# Run every config in a list file, at most JOBS at a time, at low priority.
# Already finished configs (runs/<name>/summary.json) are skipped, so rerunning resumes.
# Usage: run_batch.sh configs/pilot.txt [JOBS]
ROOT=$(cd "$(dirname "$0")/.." && pwd)
LIST=$ROOT/$1
JOBS=${2:-2}
cd "$ROOT" && mkdir -p runs
echo "batch start $(date)  list=$1 jobs=$JOBS" >> runs/batch.log
grep -vE '^\s*(#|$)' "$LIST" | \
  xargs -P "$JOBS" -L 1 bash -c 'nice -n 15 bash server/run_one.sh "$0" "$1" "$2" "$3" "$4" "$5"; echo "$(date +%T) $0 -> $(cat runs/$0/stage.txt 2>/dev/null)" >> runs/batch.log'
cat runs/*/summary.json > runs/all_summaries.jsonl 2>/dev/null
echo "batch done $(date)" >> runs/batch.log
