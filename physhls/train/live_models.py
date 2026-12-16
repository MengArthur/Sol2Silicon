"""Saved RouteVision models for the live agent (designs the agent writes itself have no stored prediction).

Same recipe and seeds as folds.py, but the weights are kept so any new placement can be predicted:
  live/<kernel>/seed<s>.pt + norm.json   for gemm / hist / fft / stencil: trained WITHOUT that kernel
  live/all/seed<s>.pt + norm.json        all training kernels (for fir, edgecls and any new kernel)
The live agent never sees a prediction from a model that was trained on the kernel it optimises.

Run from the folder that contains routevision/ and physhls/ (2080 Ti: about 1 min per model, 15 models):
    python physhls/train/live_models.py --seeds 3
"""
import argparse
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from finetune import KERNELS, Store, new_model, split, train   # noqa: E402
from routevision import dataset as D                             # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='physhls/dataset/physhls_nangate45.npz')
    ap.add_argument('--out', default='physhls/train/live')
    ap.add_argument('--seeds', type=int, default=3)
    ap.add_argument('--epochs', type=int, default=60)
    ap.add_argument('--lr', type=float, default=3e-4)
    ap.add_argument('--bs', type=int, default=8)
    a = ap.parse_args()
    z = np.load(a.data)
    data = {k: z[k] for k in ('X', 'label', 'params')}
    kernels = z['kernels']
    folds = {}
    for test in KERNELS:
        tr_i, va_i, _ = split(kernels, test)
        folds[test] = (tr_i, va_i)
    rng = np.random.default_rng(42)
    idx = rng.permutation(len(kernels))
    n_val = int(round(len(idx) * 0.15))
    folds['all'] = (np.sort(idx[n_val:]), np.sort(idx[:n_val]))
    for name, (tr_i, va_i) in folds.items():
        d = os.path.join(a.out, name)
        os.makedirs(d, exist_ok=True)
        norm = D.Normalizer().fit(data['X'][tr_i], data['params'][tr_i])
        norm.to_json(os.path.join(d, 'norm.json'))
        tr, va = Store(data, tr_i, norm), Store(data, va_i, norm)
        for seed in range(a.seeds):
            f = os.path.join(d, f'seed{seed}.pt')
            if os.path.exists(f):
                print(f'{f} exists, skip', flush=True)
                continue
            torch.manual_seed(seed)
            m, h = train(new_model(None), tr, va, a.epochs, a.lr, a.bs, f'live {name}, seed {seed}', seed=seed)
            torch.save({k: v.cpu() for k, v in m.state_dict().items()}, f)
            print(f'saved {f}  {json.dumps(h)}', flush=True)
    print('live models ready in', a.out)


if __name__ == '__main__':
    main()
