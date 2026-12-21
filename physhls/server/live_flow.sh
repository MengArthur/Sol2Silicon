#!/usr/bin/env bash
# Real flow for the live agent (directives written by the agent, not from a fixed list).
#   live_flow.sh <run_dir> <kernel> <directives.tcl (absolute)> <util> place   HLS -> Yosys -> OpenROAD placement
#   live_flow.sh <run_dir> <kernel> <directives.tcl (absolute)> <util> route   OpenROAD global route of that placement
# Same tools and settings as run_one.sh (the dataset flow). Writes stage.txt, csynth.xml, hls.log, yosys_stat.txt,
# openroad_place.log / openroad_route.log, placed.def, route.guide and seconds_<stage>.txt in <run_dir>.
#
# Memory: the tools of one run together may use MEM_LIMIT_GB (default 24). Above it only this run is killed and
# stage.txt says out_of_memory (mem_limit.txt). On 2026-12-10 one huge HLS run filled the shared server and earlyoom
# killed the whole experiment. killed.txt = somebody else (earlyoom, a person) killed the tool: not the design's fault.
set -u
RUN=$1; KERNEL=$2; DIRECTIVES=$3; UTIL=$4; STAGE=$5
MAX_LAYER=${MAX_LAYER:-metal6}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENVS=${ENVS:-$HOME/miniforge3/envs}
PLAT=${PLAT:-$(cd "$ROOT/.." && pwd)/orfs/flow/platforms/nangate45}
LIB=$PLAT/lib/NangateOpenCellLibrary_typical.lib
mkdir -p "$RUN" && cd "$RUN" || exit 1
START=$(date +%s)
stage() { echo "$1" > stage.txt; }
MEM_LIMIT_GB=${MEM_LIMIT_GB:-24}
rm -f mem_limit.txt killed.txt
echo 800 > /proc/self/oom_score_adj 2>/dev/null     # if memory runs out anyway: this run first, not the experiment or other users

tree() {   # pid $1 and all its descendants
  ps -e -o pid=,ppid= | awk -v r="$1" '{p[$1]=$2} END{for(i in p){j=i; while((j in p) && j!=r && j>1) j=p[j]; if(j==r) print i}}'
}
capped() {   # capped <log> <command...>: run it, watch the memory of its whole process tree
  local log=$1; shift
  "$@" > "$log" 2>&1 &
  local pid=$!
  rm -f .peak
  ( [ -n "${LOCK_FD:-}" ] && eval "exec $LOCK_FD>&-"      # the watcher must not keep the design locked
    peak=0
    while kill -0 $pid 2>/dev/null; do
      pids=$(tree $pid)
      kb=$(ps -o rss= -p "$(echo $pids | tr ' ' ,)" 2>/dev/null | awk '{s+=$1} END{print s+0}')
      [ "$kb" -gt "$peak" ] && { peak=$kb; echo $peak > .peak; }
      if [ "$kb" -gt $((MEM_LIMIT_GB * 1048576)) ]; then
        echo "${log%.log} used $((kb / 1048576)) GB > $MEM_LIMIT_GB GB" > mem_limit.txt
        kill -9 $pids 2>/dev/null
        break
      fi
      sleep 2
    done ) > /dev/null 2>&1 &
  local watch=$!
  wait $pid; local rc=$?
  kill $watch 2>/dev/null; wait $watch 2>/dev/null
  echo "${log%.log} $(( $(cat .peak 2>/dev/null || echo 0) / 1024 )) MB" >> mem_peak.txt; rm -f .peak
  if [ ! -f mem_limit.txt ] && { [ $rc = 143 ] || [ $rc = 137 ] || { [ $rc != 124 ] && [ $rc != 0 ] && tail -n 1 "$log" | grep -qE '^ *(Terminated|Killed) *$'; }; }; then
    echo "${log%.log} killed from outside (exit $rc)" > killed.txt
  fi
  return $rc
}
# fail <stage>: record why this run stopped (memory limit / killed from outside / the tool's own failure)
fail() {
  local s=$1
  if [ "$STAGE" = place ]; then
    [ -f killed.txt ] && s=killed
    [ -f mem_limit.txt ] && s=out_of_memory
  fi
  stage "$s"; echo $(( $(date +%s) - START )) > "seconds_$STAGE.txt"; exit 1
}

if [ "$STAGE" = place ]; then
  stage hls
  cat > hls.tcl <<EOF
open_project -reset hls
set_top $KERNEL
add_files $ROOT/kernels/$KERNEL.cpp
open_solution -reset sol -flow_target vivado
set_part xc7z020clg400-1
create_clock -period 10
config_compile -pipeline_loops 0
source $DIRECTIVES
csynth_design
exit
EOF
  rm -f mem_peak.txt
  capped hls.log bash -c "source ${VITIS_SETTINGS:-/tools/Xilinx/Vitis_HLS/2024.1/settings64.sh} >/dev/null 2>&1; timeout 1800 vitis_hls -f hls.tcl"
  cp hls/sol/syn/report/csynth.xml . 2>/dev/null
  { [ ! -f mem_limit.txt ] && [ ! -f killed.txt ] && ls hls/sol/syn/verilog/*.v >/dev/null 2>&1; } || fail hls_failed

  stage yosys
  cat > synth.ys <<EOF
read_verilog -sv $(ls hls/sol/syn/verilog/*.v | tr '\n' ' ')
hierarchy -check -top $KERNEL
synth -top $KERNEL -flatten
dfflibmap -liberty $LIB
abc -liberty $LIB
opt_clean -purge
hilomap -singleton -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
setundef -zero
splitnets -ports -format _
insbuf -buf BUF_X1 A Z
opt_clean -purge
tee -o yosys_stat.txt stat -liberty $LIB
write_verilog -noattr -noexpr -nohex -nodec netlist.v
EOF
  rm -f netlist.v
  capped yosys_out.log timeout 1800 $ENVS/physhls-yosys/bin/yosys -q -s synth.ys -l yosys.log
  { [ ! -f mem_limit.txt ] && [ ! -f killed.txt ] && [ -s netlist.v ]; } || fail yosys_failed

  stage placement
  export TOP=$KERNEL UTIL PLAT MAX_LAYER
  capped openroad_place.log timeout 3600 $ENVS/physhls-openroad/bin/openroad -threads 4 -no_init -exit $ROOT/server/place.tcl
  grep -q PLACE_DONE openroad_place.log || fail placement_failed
  mkdir -p rtl && cp hls/sol/syn/verilog/*.v rtl/ 2>/dev/null    # keep the RTL and the netlist for the design package
  gzip -c netlist.v > netlist.v.gz 2>/dev/null
  rm -rf hls .Xil vitis_hls.log netlist.v
  stage placed
  echo $(( $(date +%s) - START )) > seconds_place.txt
elif [ "$STAGE" = route ]; then
  [ -f placed.def ] || { echo "no placed.def"; exit 1; }
  stage routing
  export PLAT MAX_LAYER
  capped openroad_route.log timeout 3600 $ENVS/physhls-openroad/bin/openroad -threads 4 -no_init -exit $ROOT/server/route.tcl
  grep -q PNR_DONE openroad_route.log || fail route_failed
  stage routed
  echo $(( $(date +%s) - START )) > seconds_route.txt
else
  echo "stage must be place or route"; exit 2
fi
