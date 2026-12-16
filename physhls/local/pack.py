"""Merge every finished dataset run into one file for Colab: physhls/dataset/physhls_nangate45.npz

Keys follow RouteVision's prepare.py: X (N,4,256,256) float16, label (N,256,256) float16, params (N,6),
plus names, kernels, pragma tags, channel and parameter names. There is no eGR map in this flow.
"""
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
CHANNELS = ['cell_density', 'rudy', 'rudy_pin', 'macro']
PARAM_NAMES = ['util', 'max_layer', 'log2_unroll', 'log2_part', 'pipelined', 'part_type']

rows = [l.split() for l in (HERE / 'configs' / 'dataset.txt').read_text().splitlines() if l and not l.startswith('#')]
X, label, params, names, kernels, missing = [], [], [], [], [], []
for name, kernel, *_ in rows:
    f = HERE / 'runs' / name / 'sample.npz'
    if not f.exists():
        missing.append(name)
        continue
    d = np.load(f)
    X.append(d['X']); label.append(d['label']); params.append(d['params'])
    names.append(name); kernels.append(kernel)

out = HERE / 'dataset' / 'physhls_nangate45.npz'
out.parent.mkdir(exist_ok=True)
label = np.stack(label)
np.savez_compressed(out, X=np.stack(X), label=label, params=np.stack(params).astype(np.float32),
                    names=np.array(names), kernels=np.array(kernels),
                    channels=np.array(CHANNELS), param_names=np.array(PARAM_NAMES))
print(f'{len(names)} samples -> {out} ({out.stat().st_size / 1e6:.1f} MB); missing {len(missing)}: {missing}')

patch = label.astype(np.float32).reshape(len(label), 8, 32, 8, 32).mean(axis=(2, 4))
kernels = np.array(kernels)
print(f"{'kernel':8s} {'n':>3s} {'hot patches (>=0.6)':>20s} {'layouts with 0 hot':>19s}")
for k in ['gemm', 'hist', 'fft', 'stencil']:
    m = kernels == k
    hot = (patch[m] >= 0.6).mean(axis=(1, 2))
    print(f'{k:8s} {m.sum():3d} {hot.mean() * 100:19.1f}% {int((hot == 0).sum()):19d}')
hot = (patch >= 0.6).mean()
print(f"{'all':8s} {len(label):3d} {hot * 100:19.1f}%")
