#!/usr/bin/env bash
# Rebuild the PhysHLS flow in the home folder (/tmp was cleared by a reboot). Safe to re-run.
#   ~/rv_final/work   kernels, directives, config lists, flow scripts, runs/
#   ~/rv_final/orfs   Nangate45 platform files (sparse checkout of OpenROAD-flow-scripts, a few MB)
set -u
SRC=$(cd "$(dirname "$0")/../.." && pwd)
WORK=$SRC/work
ORFS=$SRC/orfs
ENVS=${ENVS:-$HOME/miniforge3/envs}
mkdir -p "$WORK/server" "$WORK/kernels" "$WORK/configs/directives" "$WORK/local" "$WORK/runs"
cp "$SRC"/physhls/server/*.sh "$SRC"/physhls/server/*.tcl "$SRC"/physhls/server/*.py "$WORK/server/"
cp "$SRC"/physhls/kernels/* "$WORK/kernels/"
cp "$SRC"/physhls/configs/directives/*.tcl "$WORK/configs/directives/"
cp "$SRC"/physhls/configs/*.txt "$WORK/configs/"
cp "$SRC/physhls/local/attribute.py" "$WORK/local/"

if [ ! -f "$ORFS/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib" ]; then
  echo "downloading the Nangate45 platform (OpenROAD-flow-scripts, sparse checkout)"
  rm -rf "$ORFS"
  git clone --depth 1 --filter=blob:none --sparse https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts.git "$ORFS" \
    && (cd "$ORFS" && git sparse-checkout set flow/platforms/nangate45)
fi

ok=1
for p in "$ORFS/flow/platforms/nangate45/lib/NangateOpenCellLibrary_typical.lib" \
         "$ORFS/flow/platforms/nangate45/lef/NangateOpenCellLibrary.tech.lef" \
         "$ORFS/flow/platforms/nangate45/make_tracks.tcl" \
         "$ENVS/physhls-yosys/bin/yosys" "$ENVS/physhls-openroad/bin/openroad" "$ENVS/physhls-train/bin/python" \
         "${VITIS_SETTINGS:-/tools/Xilinx/Vitis_HLS/2024.1/settings64.sh}"; do
  if [ -e "$p" ]; then echo "ok       $p"; else echo "MISSING  $p"; ok=0; fi
done
[ $ok = 1 ] && echo "flow ready in $WORK" || { echo "flow NOT ready (see MISSING above)"; exit 1; }
