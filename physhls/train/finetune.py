"""
Adapt RouteVision's U-Net (multimodal) to the PhysHLS dataset (HLS kernels, Yosys + OpenROAD, Nangate45).

Leave-one-kernel-out, like the leave-one-design-out test on CircuitNet: each kernel is the test set once, the other
three are split 85 / 15 into train / validation. On the held-out kernel it compares
    RUDY (linear calibrated)   EDA-style estimate, fitted on the training layouts
    CircuitNet (zero-shot)        the CircuitNet-trained U-Net, no weight update (normaliser refitted, params neutral)
    Fine-tuned                 starts from the CircuitNet weights
    From scratch               same U-Net, ImageNet encoder only
Pixel level: Pearson, SSIM, NRMSE. Patch level (32x32 mean >= 0.6 is a hotspot): ROC-AUC, PR-AUC, F1 with the
threshold chosen on validation. Afterwards one fine-tuned model is trained on all kernels for the agent loop.

Run from the folder that contains routevision/ and physhls/:
    python physhls/train/finetune.py --data physhls/dataset/physhls_nangate45.npz --init checkpoints/UNet.pt
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

sys.path.insert(0, os.getcwd())
from routevision import dataset as D                                        # noqa: E402
from routevision.models import UNet                                         # noqa: E402
from routevision.pixel import MapDataset, fit_linear, pearson, pixel_metrics, plot_maps  # noqa: E402
from routevision.train import DEVICE, WORKERS, best_threshold, metrics      # noqa: E402

KERNELS = ['gemm', 'hist', 'fft', 'stencil']


class Store:
    """One split, normalised; has what MapDataset / plot_maps expect (items, X, label_map, params)."""

    def __init__(self, data, idx, norm):
        self.items = list(idx)
        self.X = norm.x(data['X'][idx])
        self.label_map = data['label'][idx].astype(np.float32)
        self.params = norm.p(data['params'][idx])
        self.rudy = data['X'][idx, 1].astype(np.float32)
        self.y = (D.patch_means(self.label_map) >= D.HOT_THRESHOLD).reshape(-1).astype(np.float32)


def split(kernels, test, seed=42, val_frac=0.15):
    rng = np.random.default_rng(seed)
    rest = np.where(kernels != test)[0]
    rng.shuffle(rest)
    n_val = max(1, int(round(len(rest) * val_frac)))
    return np.sort(rest[n_val:]), np.sort(rest[:n_val]), np.where(kernels == test)[0]


@torch.no_grad()
def predict(model, store, bs=8, neutral_params=False):
    model.eval()
    out = []
    for i in range(0, len(store.items), bs):
        x = torch.from_numpy(np.ascontiguousarray(store.X[i:i + bs])).to(DEVICE)
        p = torch.from_numpy(store.params[i:i + bs]).to(DEVICE)
        if neutral_params:
            p = torch.zeros_like(p)
        with torch.autocast(DEVICE.type, dtype=torch.float16, enabled=DEVICE.type == 'cuda'):
            out.append(model(x, p).float().cpu())
    return torch.cat(out).numpy()


def train(model, tr, va, epochs, lr, bs, tag, wd=1e-4, seed=42):
    """MSE on the utilisation map, mirrored augmentation, keep the epoch with the lowest validation MSE."""
    torch.manual_seed(seed)
    loader = torch.utils.data.DataLoader(MapDataset(tr, augment=True), batch_size=bs, shuffle=True,
                                         num_workers=WORKERS, drop_last=False)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=epochs * len(loader), pct_start=0.1)
    scaler = torch.amp.GradScaler('cuda', enabled=DEVICE.type == 'cuda')
    best, best_state, best_ep, t0 = float('inf'), None, 0, time.perf_counter()
    for ep in range(1, epochs + 1):
        model.train()
        for x, p, y in loader:
            x, p, y = x.to(DEVICE), p.to(DEVICE), y.to(DEVICE)
            with torch.autocast(DEVICE.type, dtype=torch.float16, enabled=DEVICE.type == 'cuda'):
                pred = model(x, p)
            loss = F.mse_loss(pred.float(), y)
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward(); scaler.step(opt); scaler.update()
            sched.step()
        vp = predict(model, va)
        v_mse = float(np.mean((vp - va.label_map) ** 2))
        if v_mse < best:
            best, best_ep = v_mse, ep
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        if ep % 10 == 0 or ep == epochs:
            print(f'  [{tag}] epoch {ep}/{epochs}  val MSE {v_mse:.5f}  val Pearson {np.mean(pearson(vp, va.label_map)):.4f}',
                  flush=True)
    model.load_state_dict(best_state)
    return model, {'best_epoch': best_ep, 'best_val_mse': round(best, 6), 'minutes': round((time.perf_counter() - t0) / 60, 2)}


def evaluate(name, test_maps, val_maps, te, va, patch_test=None, patch_val=None):
    """patch_* override the patch scores (RUDY ranks patches by raw RUDY, not by a calibrated map)."""
    st = D.patch_means(test_maps).reshape(-1) if patch_test is None else patch_test
    sv = D.patch_means(val_maps).reshape(-1) if patch_val is None else patch_val
    thr = best_threshold(va.y, sv)
    row = {'method': name, **pixel_metrics(test_maps, te.label_map), **metrics(te.y, st, thr), 'threshold': thr}
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items()}


def new_model(init=None):
    model = UNet(use_params=True, pretrained=init is None).to(DEVICE)
    if init:
        model.load_state_dict(torch.load(init, map_location=DEVICE))
    return model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='physhls/dataset/physhls_nangate45.npz')
    ap.add_argument('--init', default='checkpoints/UNet.pt', help='CircuitNet U-Net (multimodal) weights')
    ap.add_argument('--out', default='physhls/train/out')
    ap.add_argument('--epochs-ft', type=int, default=40)
    ap.add_argument('--epochs-scratch', type=int, default=60)
    ap.add_argument('--lr-ft', type=float, default=1e-4)
    ap.add_argument('--lr-scratch', type=float, default=3e-4)
    ap.add_argument('--bs', type=int, default=8)
    ap.add_argument('--skip-final', action='store_true')
    ap.add_argument('--folds', nargs='*', default=KERNELS, help='held-out kernels to run (default: all; none = final only)')
    ap.add_argument('--final-scratch', action='store_true', help='train the final model from ImageNet init, not the CircuitNet weights')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    z = np.load(a.data)
    data = {k: z[k] for k in ('X', 'label', 'params')}
    kernels = z['kernels']
    print(f'{len(kernels)} layouts, device {DEVICE}', flush=True)
    if DEVICE.type == 'cuda':
        free, total = torch.cuda.mem_get_info()
        print(f'GPU free {free / 2**30:.1f} / {total / 2**30:.1f} GB', flush=True)

    rows = []
    for test in a.folds:
        tr_i, va_i, te_i = split(kernels, test)
        norm = D.Normalizer().fit(data['X'][tr_i], data['params'][tr_i])
        tr, va, te = Store(data, tr_i, norm), Store(data, va_i, norm), Store(data, te_i, norm)
        hot = te.y.mean()
        print(f'\n=== test kernel {test}: train {len(tr_i)}, val {len(va_i)}, test {len(te_i)} layouts, '
              f'hotspot rate {hot:.1%} ===', flush=True)
        maps, fold = {}, []

        a_, b_ = fit_linear(tr.rudy, tr.label_map)
        maps['RUDY'] = np.clip(a_ * te.rudy + b_, 0, 1)
        fold.append(evaluate('RUDY (linear calibrated)', maps['RUDY'], np.clip(a_ * va.rudy + b_, 0, 1), te, va,
                             D.patch_means(te.rudy).reshape(-1), D.patch_means(va.rudy).reshape(-1)))

        m = new_model(a.init)
        maps['CircuitNet (zero-shot)'] = predict(m, te, neutral_params=True)
        fold.append(evaluate('CircuitNet (zero-shot)', maps['CircuitNet (zero-shot)'], predict(m, va, neutral_params=True), te, va))

        m, h = train(new_model(a.init), tr, va, a.epochs_ft, a.lr_ft, a.bs, f'{test} fine-tune')
        maps['Fine-tuned'] = predict(m, te)
        fold.append({**evaluate('Fine-tuned', maps['Fine-tuned'], predict(m, va), te, va), **h})

        m, h = train(new_model(None), tr, va, a.epochs_scratch, a.lr_scratch, a.bs, f'{test} scratch')
        maps['From scratch'] = predict(m, te)
        fold.append({**evaluate('From scratch', maps['From scratch'], predict(m, va), te, va), **h})

        for r in fold:
            r.update(test_kernel=test, hotspot_rate=round(float(hot), 4))
            print(f"  {r['method']:26s} Pearson {r['Pearson']:.3f}  ROC-AUC {r['ROC-AUC']:.3f}  PR-AUC {r['PR-AUC']:.3f}  "
                  f"F1 {r['F1(hotspot)']:.3f}", flush=True)
        rows += fold
        plot_maps(te, maps, os.path.join(a.out, f'maps_{test}.png'))
        pd.DataFrame(rows).to_csv(os.path.join(a.out, 'results.csv'), index=False)

    if rows:
        df = pd.DataFrame(rows)
        summary = df.groupby('method', sort=False)[['Pearson', 'SSIM', 'NRMSE', 'ROC-AUC', 'PR-AUC', 'F1(hotspot)']].mean().round(4)
        summary.to_csv(os.path.join(a.out, 'summary.csv'))
        print('\n=== mean over the 4 held-out kernels ===\n' + summary.to_string(), flush=True)

    if not a.skip_final:
        # one model for the agent loop: fine-tuned on all kernels, validation = 15% of every kernel
        rng = np.random.default_rng(42)
        idx = rng.permutation(len(kernels))
        n_val = int(round(len(idx) * 0.15))
        va_i, tr_i = np.sort(idx[:n_val]), np.sort(idx[n_val:])
        norm = D.Normalizer().fit(data['X'][tr_i], data['params'][tr_i])
        if a.final_scratch:
            m, h = train(new_model(None), Store(data, tr_i, norm), Store(data, va_i, norm),
                         a.epochs_scratch, a.lr_scratch, a.bs, 'final from scratch')
        else:
            m, h = train(new_model(a.init), Store(data, tr_i, norm), Store(data, va_i, norm),
                         a.epochs_ft, a.lr_ft, a.bs, 'final fine-tune')
        torch.save(m.state_dict(), os.path.join(a.out, 'physhls_unet.pt'))
        norm.to_json(os.path.join(a.out, 'physhls_norm.json'))
        with open(os.path.join(a.out, 'physhls_unet.json'), 'w') as f:
            json.dump({'name': 'U-Net (multimodal), ' + ('trained from scratch' if a.final_scratch else 'fine-tuned') + ' on PhysHLS',
                       'use_params': True,
                       'param_names': [str(s) for s in z['param_names']], **h}, f, indent=1)
        print(f"final model -> {a.out}/physhls_unet.pt (best epoch {h['best_epoch']})", flush=True)


if __name__ == '__main__':
    main()
