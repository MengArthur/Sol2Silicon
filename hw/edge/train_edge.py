"""Train the tiny module classifier that becomes the hardware accelerator, then quantise it to 8-bit integers.

  python hw/edge/train_edge.py                 # IR hot-spot classifier, 32x20 input, 4/8 channels
  python hw/edge/train_edge.py --c1 8 --c2 16  # wider model (the agent may ask for a smaller/larger one)
Input : ~/solar/work/crops_IR.npy (+ .json) from code/make_crops.py
Output: ~/solar/hw_out/edge/edge_model.json (integer weights + shifts) and a float-vs-integer accuracy report
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "code"))
sys.path.insert(0, str(HERE))
from common import FOLDS, ROOT, WORK, load_json, save_json   # noqa: E402
from synth import synth_hotspot                               # noqa: E402
from train_cls import w_ap, w_best_f1                         # noqa: E402
import edge_int                                               # noqa: E402

K = 4      # outputs: anomaly logit + 3 root-cause logits


class EdgeNet(nn.Module):
    def __init__(self, c1, c2, h, w):
        super().__init__()
        self.c1 = nn.Conv2d(1, c1, 3)
        self.c2 = nn.Conv2d(c1, c2, 3)
        p1 = ((h - 2) // 2, (w - 2) // 2)
        p2 = ((p1[0] - 2) // 2, (p1[1] - 2) // 2)
        self.fc = nn.Linear(c2 * p2[0] * p2[1], K)

    def feats(self, x):
        a1 = F.max_pool2d(F.relu(self.c1(x)), 2)
        a2 = F.max_pool2d(F.relu(self.c2(a1)), 2)
        return a1, a2

    def forward(self, x):
        return self.fc(self.feats(x)[1].flatten(1))


def small(crop, h, w):
    """Full-size crop (H, W, 3) -> the accelerator's input: module-normalised channel, h x w, uint8."""
    return cv2.resize(np.ascontiguousarray(crop[..., 2]), (w, h), interpolation=cv2.INTER_AREA)


def build_data(args):
    X = np.load(WORK / f"crops_{args.mod}.npy", mmap_mode="r")
    meta = load_json(WORK / f"crops_{args.mod}.json")
    rng = np.random.RandomState(0)
    imgs = np.stack([small(X[i], args.h, args.w) for i in range(len(meta))])
    y = np.array([m["y"] for m in meta])
    cause = np.array([m["cause"] for m in meta])
    w = np.array([m["w"] for m in meta], np.float32)
    grp = np.array([m["group"] for m in meta])
    # synthetic hot spots on normal modules of every scene (the real ones are a handful of physical modules)
    normals = np.nonzero(y == 0)[0]
    pick = rng.choice(normals, min(len(normals), max(3 * int(y.sum()), 300)), replace=False)
    s_img, s_cause = [], []
    for i in pick:
        c, cz = synth_hotspot(np.array(X[i]), rng)
        s_img.append(small(c, args.h, args.w))
        s_cause.append(cz)
    return dict(img=imgs, y=y, cause=cause, w=w, grp=grp,
                s_img=np.stack(s_img), s_cause=np.array(s_cause), s_grp=grp[pick])


def to_x(img):
    return (torch.from_numpy(img.astype(np.float32)) - 128)[:, None] / 128


def fit(d, train_idx, syn_idx, args, seed=0):
    torch.manual_seed(seed)
    rng = np.random.RandomState(seed)
    img = np.concatenate([d["img"][train_idx], d["s_img"][syn_idx]])
    y = np.concatenate([d["y"][train_idx], np.ones(len(syn_idx), int)])
    cause = np.concatenate([d["cause"][train_idx], d["s_cause"][syn_idx]])
    lw = np.concatenate([np.ones(len(train_idx)), np.full(len(syn_idx), 0.5)]).astype(np.float32)
    pos = y == 1
    p = np.where(pos, 0.3 / max(pos.sum(), 1), 0.7 / max((~pos).sum(), 1))
    p = p / p.sum()
    cc = np.bincount(cause[cause >= 0], minlength=3) + 1.0
    cw = torch.tensor((1 / cc) / (1 / cc).sum() * 3, dtype=torch.float32)
    model = EdgeNet(args.c1, args.c2, args.h, args.w)
    opt = torch.optim.AdamW(model.parameters(), lr=3e-3, weight_decay=1e-3)
    steps = args.epochs * args.iters
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-3, total_steps=steps)
    model.train()
    for _ in range(steps):
        b = rng.choice(len(img), args.bs, p=p)
        x = to_x(img[b])
        if rng.rand() < 0.5:
            x = x.flip(-1)
        if rng.rand() < 0.5:
            x = x.flip(-2)
        x = x * float(rng.uniform(0.8, 1.25)) + float(rng.uniform(-0.08, 0.08))      # gain / offset
        out = model(x)
        loss = (F.binary_cross_entropy_with_logits(out[:, 0], torch.from_numpy(y[b]).float(), reduction="none")
                * torch.from_numpy(lw[b])).mean()
        cb = torch.from_numpy(cause[b])
        if (cb >= 0).any():
            loss = loss + 0.5 * F.cross_entropy(out[cb >= 0, 1:], cb[cb >= 0], weight=cw)
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()
    return model.eval()


def quantise(model, calib, args):
    """Post-training quantisation: 8-bit weights, 8-bit activations, power-of-two scales (shifts only)."""
    with torch.no_grad():
        a1, a2 = model.feats(to_x(calib))

    def wq(w):
        f = int(np.floor(np.log2(127 / max(float(w.abs().max()), 1e-6))))
        return np.clip(np.round(w.numpy() * 2 ** f), -127, 127).astype(int), f

    def act_frac(a):
        return int(np.floor(np.log2(255 / max(float(np.percentile(a.numpy(), 99.9)), 1e-6))))

    sd = {k: v.detach() for k, v in model.state_dict().items()}
    m = {"H": args.h, "W": args.w, "C1": args.c1, "C2": args.c2, "K": K}
    f_in = 7                                             # input = (pixel - 128) / 128
    W1, fw = wq(sd["c1.weight"])
    f1 = min(act_frac(a1), f_in + fw)
    m.update(W1=W1.tolist(), B1=np.round(sd["c1.bias"].numpy() * 2 ** (f_in + fw)).astype(int).tolist(), S1=f_in + fw - f1)
    W2, fw = wq(sd["c2.weight"])
    f2 = min(act_frac(a2), f1 + fw)
    m.update(W2=W2.tolist(), B2=np.round(sd["c2.bias"].numpy() * 2 ** (f1 + fw)).astype(int).tolist(), S2=f1 + fw - f2)
    WF, fw = wq(sd["fc.weight"])
    m.update(WF=WF.tolist(), BF=np.round(sd["fc.bias"].numpy() * 2 ** (f2 + fw)).astype(int).tolist(), out_frac=f2 + fw)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", default="IR")
    ap.add_argument("--h", type=int, default=32)
    ap.add_argument("--w", type=int, default=20)
    ap.add_argument("--c1", type=int, default=4)
    ap.add_argument("--c2", type=int, default=8)
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--iters", type=int, default=100)
    ap.add_argument("--bs", type=int, default=128)
    ap.add_argument("--out", default=str(ROOT / "hw_out" / "edge"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    d = build_data(args)
    n = len(d["y"])
    report = {"folds": []}

    # honest check: every fold is judged on scenes it never saw (float model vs its 8-bit integer version)
    pf, pi = np.full(n, np.nan), np.full(n, np.nan)
    for k, vg in enumerate(FOLDS[args.mod]):
        tr = np.nonzero(~np.isin(d["grp"], vg))[0]
        va = np.nonzero(np.isin(d["grp"], vg))[0]
        sy = np.nonzero(~np.isin(d["s_grp"], vg))[0]
        if not len(va) or not len(tr):
            continue
        model = fit(d, tr, sy, args, seed=k)
        q = quantise(model, d["img"][tr[:2000]], args)
        qm = {kk: np.asarray(v, np.int64) if isinstance(v, list) else v for kk, v in q.items()}
        with torch.no_grad():
            pf[va] = torch.sigmoid(model(to_x(d["img"][va]))[:, 0]).numpy()
        pi[va] = edge_int.prob(qm, edge_int.forward_int(qm, d["img"][va]))
        yv, wv = d["y"][va].astype(np.float32), d["w"][va]
        row = {"held_out": vg, "anomalies": int(yv.sum()), "ap_float": round(w_ap(pf[va], yv, wv), 4),
               "ap_int8": round(w_ap(pi[va], yv, wv), 4)}
        report["folds"].append(row)
        print(f"fold {k} unseen groups {vg}: {row}", flush=True)
    ok = ~np.isnan(pf)
    if ok.any():
        yv, wv = d["y"][ok].astype(np.float32), d["w"][ok]
        ff, fi = w_best_f1(pf[ok], yv, wv), w_best_f1(pi[ok], yv, wv)
        report.update(ap_float=round(w_ap(pf[ok], yv, wv), 4), ap_int8=round(w_ap(pi[ok], yv, wv), 4),
                      f1_float=round(ff[0], 4), f1_int8=round(fi[0], 4), threshold_int8=round(fi[1], 4))
        print(f"all folds: AP float {report['ap_float']} -> int8 {report['ap_int8']} | "
              f"F1 float {report['f1_float']} -> int8 {report['f1_int8']} (threshold {report['threshold_int8']})")

    # final model for the accelerator: all scenes
    model = fit(d, np.arange(n), np.arange(len(d["s_img"])), args, seed=99)
    q = quantise(model, d["img"][:3000], args)
    q["threshold"] = report.get("threshold_int8", 0.5)
    q["params"] = int(sum(p.numel() for p in model.parameters()))
    q["report"] = report
    save_json(q, out / "edge_model.json")
    np.save(out / "calib_images.npy", d["img"][np.random.RandomState(1).choice(n, min(n, 256), replace=False)])
    print(f"wrote {out / 'edge_model.json'}: {q['params']} parameters, shifts S1={q['S1']} S2={q['S2']} out_frac={q['out_frac']}")


if __name__ == "__main__":
    main()
