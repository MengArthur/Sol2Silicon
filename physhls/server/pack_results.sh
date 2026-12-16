#!/usr/bin/env bash
# Pack the small result files of final_batch.sh (no layouts) into ~/rv_final_results.tgz.
# Usage: pack_results.sh <unpacked upload dir> <PhysHLS work dir>
SRC=$1
WORK=$2
cd "$WORK" || exit 1
FILES=""
for n in $(grep -hv '^#' configs/unseen.txt configs/hier_check.txt configs/dataset.txt | cut -d' ' -f1); do
  for f in summary.json sample.npz extract.json csynth.xml stage.txt; do
    if [ -f "runs/$n/$f" ]; then FILES="$FILES runs/$n/$f"; fi
  done
done
for f in runs/*/trace_index.json; do
  if [ -f "$f" ]; then FILES="$FILES $f"; fi
done
tar -czf "$HOME/rv_final_results.tgz" $FILES -C "$SRC/physhls" train/out_folds configs/unseen.txt configs/hier_check.txt
ls -la "$HOME/rv_final_results.tgz"
echo "unseen + tracing-check runs by stage:"
for n in $(grep -hv '^#' configs/unseen.txt configs/hier_check.txt configs/dataset.txt | cut -d' ' -f1); do cat "runs/$n/stage.txt" 2>/dev/null || echo missing; done | sort | uniq -c
