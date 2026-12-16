#!/usr/bin/env bash
# Where the EDA tools and the RouteVision (PhysHLS) flow live on the EDA server. Override by exporting before use.
export PHYSHLS_WORK=${PHYSHLS_WORK:-/tmp/physhls/work}      # server/pnr.tcl, server/extract.py, server/parse.py
export PHYSHLS_TRAIN=${PHYSHLS_TRAIN:-/tmp/physhls/train}   # routevision/, physhls/local/attribute.py, physhls/train/out/
export RV_CKPT=${RV_CKPT:-$PHYSHLS_TRAIN/physhls/train/out}      # physhls_unet.pt + physhls_norm.json
export ORFS_PLAT=${ORFS_PLAT:-/tmp/physhls/orfs/flow/platforms/nangate45}
export CONDA_ENVS=${CONDA_ENVS:-$HOME/miniforge3/envs}
export VITIS_SETTINGS=${VITIS_SETTINGS:-/tools/Xilinx/Vitis_HLS/2024.1/settings64.sh}
export HW_ROOT=${HW_ROOT:-${SOLAR_ROOT:-$HOME/solar}/hw_out}   # everything this subsystem writes
export YOSYS=${YOSYS:-$CONDA_ENVS/physhls-yosys/bin/yosys}
export OPENROAD=${OPENROAD:-$CONDA_ENVS/physhls-openroad/bin/openroad}
export FLOW_PY=${FLOW_PY:-$CONDA_ENVS/physhls-yosys/bin/python}  # numpy only (extract.py / parse.py)
export RV_PY=${RV_PY:-$CONDA_ENVS/physhls-train/bin/python}      # torch + RouteVision
