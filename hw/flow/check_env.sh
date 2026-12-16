#!/usr/bin/env bash
# Verify that everything the accelerator flow needs is present on this machine. Prints what is missing.
cd "$(dirname "$0")" && source ./env.sh
ok=1
need() { if [ -e "$2" ]; then echo "  ok       $1: $2"; else echo "  MISSING  $1: $2"; ok=0; fi; }
need "Vitis HLS settings"        "$VITIS_SETTINGS"
need "Yosys"                     "$YOSYS"
need "OpenROAD"                  "$OPENROAD"
need "flow python"               "$FLOW_PY"
need "RouteVision python"        "$RV_PY"
need "Nangate45 liberty"         "$ORFS_PLAT/lib/NangateOpenCellLibrary_typical.lib"
need "Nangate45 tech LEF"        "$ORFS_PLAT/lef/NangateOpenCellLibrary.tech.lef"
need "placement script"          "$PHYSHLS_WORK/server/pnr.tcl"
need "feature extraction"        "$PHYSHLS_WORK/server/extract.py"
need "report parser"             "$PHYSHLS_WORK/server/parse.py"
need "RouteVision package"       "$PHYSHLS_TRAIN/routevision/models.py"
need "hotspot tracing"           "$PHYSHLS_TRAIN/physhls/local/attribute.py"
need "RouteVision weights"       "$RV_CKPT/physhls_unet.pt"
need "RouteVision normaliser"    "$RV_CKPT/physhls_norm.json"
need "accelerator kernel"        "$HW_ROOT/edge/kernel/edgecls.cpp"
if [ $ok = 1 ]; then echo "all good"; else
  echo "Some paths are missing. Run physhls/server/setup_flow.sh first"
  echo "or export the variables in env.sh to the new locations."
  exit 1
fi
