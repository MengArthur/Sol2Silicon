"""RouteVision predictions for the agent, never from a model that saw the kernel, with a seed ensemble.

  leave-one-kernel-out: for each training kernel, SEEDS U-Nets (from scratch, the best setting in results.csv)
                        trained on the other three kernels predict every layout of the held-out kernel
  unseen kernels:       SEEDS U-Nets trained on all 132 layouts predict the layouts in configs/unseen.txt
For every layout the mean map is the prediction and the per-pixel std across seeds is the model disagreement
that the confidence gate uses (disagreement high -> worth paying for one real routing).

Run from the folder that contains routevision/ and physhls/ (2080 Ti: about 1 min per model):
    python physhls/train/folds.py --seeds 3 --unseen-runs /tmp/physhls/work/runs
Output (physhls/train/out_folds/): fold_preds.npz  (<layout> -> mean, <layout>__std -> std, float16 256x256),
                                   fold_metrics.csv (held-out kernel metrics of every seed and of the ensemble)
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from finetune import KERNELS, Store, evaluate, new_model, predict, split, train   # noqa: E402
from routevision import dataset as D                                             # noqa: E402
from routevision.train import DEVICE                                             # noqa: E402


def ensemble(models_preds):
    s = np.stack(models_preds)
    return s.mean(0), s.std(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='physhls/dataset/physhls_nangate45.npz')
    ap.add_argument('--out', default='physhls/train/out_folds')
    ap.add_argument('--seeds', type=int, default=3)
    ap.add_argument('--epochs', type=int, default=60)
    ap.add_argument('--lr', type=float, default=3e-4)
    ap.add_argument('--bs', type=int, default=8)
    ap.add_argument('--unseen-runs', default=None, help='runs/ folder that holds the unseen kernels\' sample.npz')
    ap.add_argument('--unseen-list', default='physhls/configs/unseen.txt')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    z = np.load(a.data)
    data = {k: z[k] for k in ('X', 'label', 'params')}
    kernels, names = z['kernels'], z['names']
    preds, rows = {}, []

    # ---- leave-one-kernel-out
    for test in KERNELS:
        tr_i, va_i, te_i = split(kernels, test)
        norm = D.Normalizer().fit(data['X'][tr_i], data['params'][tr_i])
        tr, va, te = Store(data, tr_i, norm), Store(data, va_i, norm), Store(data, te_i, norm)
        pt, pv = [], []
        for seed in range(a.seeds):
            torch.manual_seed(seed)
            m, h = train(new_model(None), tr, va, a.epochs, a.lr, a.bs, f'{test} held out, seed {seed}', seed=seed)
            pt.append(predict(m, te))
            pv.append(predict(m, va))
            rows.append({**evaluate(f'seed {seed}', pt[-1], pv[-1], te, va), **h, 'test_kernel': test})
        mean, std = ensemble(pt)
        rows.append({**evaluate(f'ensemble of {a.seeds}', mean, ensemble(pv)[0], te, va), 'test_kernel': test})
        r = rows[-1]
        print(f"  {test}: ensemble Pearson {r['Pearson']:.3f}  ROC-AUC {r['ROC-AUC']:.3f}  F1 {r['F1(hotspot)']:.3f}  "
              f"mean seed std {std.mean():.3f}", flush=True)
        for j, i in enumerate(te_i):
            preds[str(names[i])] = np.clip(mean[j], 0, None).astype(np.float16)
            preds[str(names[i]) + '__std'] = std[j].astype(np.float16)
        pd.DataFrame(rows).to_csv(os.path.join(a.out, 'fold_metrics.csv'), index=False)

    # ---- unseen kernels: models trained on every training layout
    if a.unseen_runs:
        todo = []
        for line in open(a.unseen_list):
            if line.strip() and not line.startswith('#'):
                n = line.split()[0]
                f = os.path.join(a.unseen_runs, n, 'sample.npz')
                if os.path.exists(f):
                    todo.append((n, np.load(f)))
        print(f'unseen layouts with features: {len(todo)}', flush=True)
        if todo:
            rng = np.random.default_rng(42)
            idx = rng.permutation(len(kernels))
            n_val = int(round(len(idx) * 0.15))
            va_i, tr_i = np.sort(idx[:n_val]), np.sort(idx[n_val:])
            norm = D.Normalizer().fit(data['X'][tr_i], data['params'][tr_i])
            tr, va = Store(data, tr_i, norm), Store(data, va_i, norm)
            X = torch.from_numpy(norm.x(np.stack([s['X'] for _, s in todo]).astype(np.float32)))
            P = torch.from_numpy(norm.p(np.stack([s['params'] for _, s in todo]).astype(np.float32)))
            outs = []
            for seed in range(a.seeds):
                torch.manual_seed(seed)
                m, _ = train(new_model(None), tr, va, a.epochs, a.lr, a.bs, f'all kernels, seed {seed}', seed=seed)
                m.eval()
                with torch.no_grad():
                    outs.append(np.concatenate([m(X[i:i + 8].to(DEVICE), P[i:i + 8].to(DEVICE)).float().cpu().numpy()
                                                for i in range(0, len(todo), 8)]))
            mean, std = ensemble(outs)
            for j, (n, _) in enumerate(todo):
                preds[n] = np.clip(mean[j], 0, None).astype(np.float16)
                preds[n + '__std'] = std[j].astype(np.float16)

    np.savez_compressed(os.path.join(a.out, 'fold_preds.npz'), **preds)
    print(f'{sum(1 for k in preds if not k.endswith("__std"))} predictions -> {a.out}/fold_preds.npz')


if __name__ == '__main__':
    main()
