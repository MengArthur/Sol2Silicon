#!/usr/bin/env bash
# Start the fine-tuning in the background on the server. It waits until the GPU has at least 5 GB free
# (e.g. after your other training's Jupyter kernel is shut down), then runs finetune.py.
# Progress: tail -f /tmp/physhls/train/train.log
cd /tmp/physhls/train || exit 1
PY=$HOME/miniforge3/envs/physhls-train/bin/python
nohup setsid bash -c "
  echo \"waiting for 5 GB of free GPU memory ... \$(date)\"
  until [ \$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits | head -1) -ge 5000 ]; do sleep 60; done
  echo \"GPU free, starting \$(date)\"
  $PY physhls/train/finetune.py --data physhls/dataset/physhls_nangate45.npz --init checkpoints/UNet.pt --out physhls/train/out
  echo \"finished \$(date)\"
" > train.log 2>&1 < /dev/null &
echo "started; log: /tmp/physhls/train/train.log"
