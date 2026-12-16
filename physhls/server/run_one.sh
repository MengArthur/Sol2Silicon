#!/usr/bin/env bash
# One config: Vitis HLS -> Yosys (Nangate45) -> OpenROAD placement + global route.
# Usage: run_one.sh <name> <kernel> <directives.tcl> <util> [max_layer] [params a,b,c,d,e,f]
# Writes runs/<name>/summary.json and keeps only small files.
set -u
NAME=$1; KERNEL=$2; DIRECTIVES=$3; UTIL=$4
MAX_LAYER=${5:-${MAX_LAYER:-metal6}}
PARAMS=${6:-$UTIL,${MAX_LAYER#metal},0,0,0,0}
# HIER=1 keeps the HLS module hierarchy, so placed cell names carry their module path (for tracing to C)
HIER=${HIER:-0}
if [ "$HIER" = 1 ]; then FLAT=""; else FLAT="-flatten"; fi
ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENVS=${ENVS:-$HOME/miniforge3/envs}
PLAT=${PLAT:-/tmp/physhls/orfs/flow/platforms/nangate45}
LIB=$PLAT/lib/NangateOpenCellLibrary_typical.lib
RUN=$ROOT/runs/$NAME

[ -f "$RUN/summary.json" ] && { echo "skip $NAME (done)"; exit 0; }
rm -rf "$RUN" && mkdir -p "$RUN" && cd "$RUN" || exit 1
START=$(date +%s)
stage() { echo "$1" > stage.txt; }

# ---- 1. HLS ----
stage hls
cat > hls.tcl <<EOF
open_project -reset hls
set_top $KERNEL
add_files $ROOT/kernels/$KERNEL.cpp
open_solution -reset sol -flow_target vivado
set_part xc7z020clg400-1
create_clock -period 10
config_compile -pipeline_loops 0
source $ROOT/configs/directives/$DIRECTIVES
csynth_design
exit
EOF
bash -c "source ${VITIS_SETTINGS:-/tools/Xilinx/Vitis_HLS/2024.1/settings64.sh} >/dev/null 2>&1; timeout 1800 vitis_hls -f hls.tcl" > hls.log 2>&1
cp hls/sol/syn/report/csynth.xml . 2>/dev/null
ls hls/sol/syn/verilog/*.v >/dev/null 2>&1 || { stage hls_failed; echo "{\"name\":\"$NAME\",\"status\":\"hls_failed\"}" > summary.json; exit 1; }

# ---- 2. Yosys ----
stage yosys
cat > synth.ys <<EOF
read_verilog -sv $(ls hls/sol/syn/verilog/*.v | tr '\n' ' ')
hierarchy -check -top $KERNEL
synth -top $KERNEL $FLAT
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
timeout 1800 $ENVS/physhls-yosys/bin/yosys -q -s synth.ys -l yosys.log > /dev/null 2>&1
[ -s netlist.v ] || { stage yosys_failed; echo "{\"name\":\"$NAME\",\"status\":\"yosys_failed\"}" > summary.json; exit 1; }

# ---- 3. OpenROAD ----
stage openroad
TOP=$KERNEL UTIL=$UTIL PLAT=$PLAT MAX_LAYER=$MAX_LAYER \
  timeout 3600 $ENVS/physhls-openroad/bin/openroad -threads 4 -no_init -exit $ROOT/server/pnr.tcl > openroad.log 2>&1
if grep -q "PNR_DONE" openroad.log; then
  stage extract
  timeout 1200 $ENVS/physhls-yosys/bin/python $ROOT/server/extract.py . $PLAT/lef/NangateOpenCellLibrary.tech.lef $PLAT/lef/NangateOpenCellLibrary.macro.mod.lef $MAX_LAYER $PARAMS > extract.log 2>&1 || stage extract_failed
else
  stage openroad_failed
fi

# ---- 4. summary + cleanup ----
END=$(date +%s)
$ENVS/physhls-yosys/bin/python $ROOT/server/parse.py "$NAME" "$KERNEL" "$DIRECTIVES" "$UTIL" "$MAX_LAYER" $((END-START)) > summary.json
rm -rf hls .Xil vitis_hls.log netlist.v
gzip -f placed.def route.guide 2>/dev/null
[ -f sample.npz ] && stage done
