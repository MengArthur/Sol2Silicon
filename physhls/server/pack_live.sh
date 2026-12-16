#!/usr/bin/env bash
# Pack the live closed-loop results (sessions + the small files of every design the agents ran) into
# ~/rv_live_results.tgz. Layout files (placed.def, route.guide) stay on the server.
SRC=$(cd "$(dirname "$0")/../.." && pwd)
cd "$SRC" || exit 1
LIST=$(mktemp)
ls physhls/agent/sessions_live/*.json physhls/agent/sessions_live/*.jsonl physhls/agent/sessions_live/*.txt 2>/dev/null >> "$LIST"
for d in work/live_runs/*/; do
  for f in directives.tcl stage.txt seconds_place.txt seconds_route.txt csynth.xml yosys_stat.txt sample.npz \
           trace_index.json hls.log openroad_place.log openroad_route.log trace_error.txt mem_peak.txt mem_limit.txt killed.txt; do
    [ -f "$d$f" ] && echo "$d$f" >> "$LIST"
  done
done
tar -czf "$HOME/rv_live_results.tgz" -T "$LIST"
rm -f "$LIST"
ls -la "$HOME/rv_live_results.tgz"
echo "sessions: $(ls physhls/agent/sessions_live/*.transcript.jsonl 2>/dev/null | wc -l)   new designs run: $(ls -d work/live_runs/*/ 2>/dev/null | wc -l)"
