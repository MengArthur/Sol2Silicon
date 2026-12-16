#!/usr/bin/env bash
# One accelerator configuration: Vitis HLS -> Yosys (Nangate45) -> OpenROAD placement + global route
# -> RouteVision features. Same stages as the PhysHLS run_one.sh, for a kernel that lives in its own
# directory (C++ + weight header) and with the module hierarchy kept so hot spots can be traced to C lines.
#
# Usage: run_accel.sh <name> <kernel_dir> <directives.tcl> <util> <params a,b,c,d,e,f> [top]
# Writes $HW_ROOT/runs/<name>/{summary.json, sample.npz, extract.json, placed.def.gz, ...}
set -u
cd "$(dirname "$0")" && source ./env.sh
NAME=$1; KDIR=$(cd "$2" && pwd); DIRECTIVES=$(readlink -f "$3"); UTIL=$4; PARAMS=$5; TOP=${6:-edgecls}
MAX_LAYER=${MAX_LAYER:-metal6}
CLOCK=${CLOCK:-10}
LIB=$ORFS_PLAT/lib/NangateOpenCellLibrary_typical.lib
RUN=$HW_ROOT/runs/$NAME

[ -f "$RUN/summary.json" ] && grep -q '"status": "ok"' "$RUN/summary.json" && { echo "skip $NAME (done)"; exit 0; }
rm -rf "$RUN" && mkdir -p "$RUN" && cd "$RUN" || exit 1
START=$(date +%s)
stage() { echo "$1" > stage.txt; }
fail()  { stage "$1"; echo "{\"name\":\"$NAME\",\"status\":\"$1\"}" > summary.json; echo "$NAME: $1 (see $RUN)"; exit 1; }
cp "$DIRECTIVES" directives.tcl

# ---- 1. HLS ----
stage hls
cat > hls.tcl <<EOF
open_project -reset hls
set_top $TOP
add_files $KDIR/$TOP.cpp -cflags "-I$KDIR"
open_solution -reset sol -flow_target vivado
set_part xc7z020clg400-1
create_clock -period $CLOCK
config_compile -pipeline_loops 0
source $RUN/directives.tcl
csynth_design
exit
EOF
bash -c "source $VITIS_SETTINGS >/dev/null 2>&1; timeout ${HLS_TIMEOUT:-3600} vitis_hls -f hls.tcl" > hls.log 2>&1
cp hls/sol/syn/report/csynth.xml . 2>/dev/null
ls hls/sol/syn/verilog/*.v >/dev/null 2>&1 || fail hls_failed
# ROMs (the weights) are initialised with \$readmemh("./x.dat"): Yosys resolves that from the run directory
cp hls/sol/syn/verilog/*.dat . 2>/dev/null

# ---- 2. Yosys ----
stage yosys
cat > synth.ys <<EOF
read_verilog -sv $(ls hls/sol/syn/verilog/*.v | tr '\n' ' ')
hierarchy -check -top $TOP
synth -top $TOP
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
timeout ${YOSYS_TIMEOUT:-3600} "$YOSYS" -q -s synth.ys -l yosys.log > /dev/null 2>&1
[ -s netlist.v ] || fail yosys_failed

# ---- 3. OpenROAD placement + global route ----
stage openroad
TOP=$TOP UTIL=$UTIL PLAT=$ORFS_PLAT MAX_LAYER=$MAX_LAYER \
  timeout ${PNR_TIMEOUT:-7200} "$OPENROAD" -threads 4 -no_init -exit "$PHYSHLS_WORK/server/pnr.tcl" > openroad.log 2>&1
grep -q "PNR_DONE" openroad.log || fail openroad_failed

# ---- 4. RouteVision features (X) and the true congestion map (label) ----
stage extract
timeout 1800 "$FLOW_PY" "$PHYSHLS_WORK/server/extract.py" . "$ORFS_PLAT/lef/NangateOpenCellLibrary.tech.lef" \
  "$ORFS_PLAT/lef/NangateOpenCellLibrary.macro.mod.lef" "$MAX_LAYER" "$PARAMS" > extract.log 2>&1 || fail extract_failed

# ---- 5. summary + cleanup ----
END=$(date +%s)
"$FLOW_PY" "$PHYSHLS_WORK/server/parse.py" "$NAME" "$TOP" "$(basename "$DIRECTIVES")" "$UTIL" "$MAX_LAYER" $((END-START)) > summary.json
rm -rf hls .Xil vitis_hls.log netlist.v ./*.dat
gzip -f placed.def route.guide 2>/dev/null
[ -f sample.npz ] && stage done
echo "$NAME: done in $((END-START)) s"
