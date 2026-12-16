"""In-frame feature anomaly score for IR modules (PatchCore-style, NO training, no labels at inference).

Idea: a far-view frame holds ~80 modules and almost all are normal. Every module is rectified to the same upright
size, a frozen ImageNet backbone (WideResNet50, layers 2+3, as in PatchCore) gives a grid of local features, and a
module's anomaly score is how far its local features are from the features of the OTHER modules of the same frame.
Parts every module has (junction box, frame, busbars) and the frame's temperature level find close neighbours in the
siblings and cancel; a hot cell / hot spot / hot string does not. The model never learns "what a hotspot looks like",
so there is no train->test domain gap for the colour far-view frames.

Two variants are computed per module:
  s_glob : nearest neighbour among all patches of the other modules (and of their 180-degree rotations)
  s_pos  : nearest neighbour only among patches at the same relative position (+-2 cells) -> location-aware
Module score = mean of its 3 largest patch scores; also given as per-frame robust z-score (*_z).

  python patchcore_ir.py --eval-train                      # AP per training scene, GT outlines, no training needed
  python patchcore_ir.py --raw raw_IR_test.json --images <dir> --out pc_IR_test.json [--min-conf 0.25]
Output format = our_scores_test.json: {"IR": {img: [{"pts", "conf", "p", "s_glob", "s_pos", ...}]}}, p = s_pos.
"""
import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from common import TRAIN_ROOT, WORK, load_groups, load_json, save_json
from crops import order_quad
from ir_palette import to_gray3

W_, H_ = 128, 224          # upright module crop fed to the backbone (portrait, like crops.py)
DIM = 256                  # random projection of the 1536-d WRN50 layer2+3 features
TOPK = 3


class Extractor:
    def __init__(self, dev):
        import torchvision
        self.dev = dev
        m = torchvision.models.wide_resnet50_2(weights=torchvision.models.Wide_ResNet50_2_Weights.IMAGENET1K_V1)
        self.body = torch.nn.Sequential(m.conv1, m.bn1, m.relu, m.maxpool, m.layer1, m.layer2).to(dev).eval()
        self.l3 = m.layer3.to(dev).eval()
        g = torch.Generator().manual_seed(0)
        self.proj = (torch.randn(1536, DIM, generator=g) / DIM ** 0.5).to(dev)
        self.mean = torch.tensor([0.485, 0.456, 0.406], device=dev).view(1, 3, 1, 1)
        self.std = torch.tensor([0.229, 0.224, 0.225], device=dev).view(1, 3, 1, 1)

    @torch.no_grad()
    def __call__(self, crops):
        """crops: (N, H_, W_) float32 in [0,1] -> (N, DIM, h, w) features"""
        x = torch.from_numpy(np.stack(crops)).to(self.dev)[:, None].repeat(1, 3, 1, 1)
        x = (x - self.mean) / self.std
        outs = []
        for i in range(0, len(x), 64):
            f2 = self.body(x[i:i + 64])
            f3 = self.l3(f2)
            f3 = F.interpolate(f3, size=f2.shape[-2:], mode="bilinear", align_corners=False)
            f = torch.cat([f2, f3], 1)
            f = F.avg_pool2d(f, 3, 1, 1)                                   # PatchCore local neighbourhood aggregation
            f = torch.einsum("nchw,cd->ndhw", f, self.proj)
            outs.append(f)
        return torch.cat(outs)


def frame_crops(img, polys):
    """luminance image -> per-frame normalised upright crops (H_, W_) in [0,1]"""
    g = to_gray3(img)[..., 0].astype(np.float32)
    fg = img.max(axis=2) > 12
    v = g[fg] if fg.any() else g.ravel()
    med = float(np.median(v))
    lo, hi = np.percentile(v, [2, 98])
    sd = max((hi - lo) / 4.0, 2.0)
    out = []
    dst = np.float32([[0, 0], [W_, 0], [W_, H_], [0, H_]])
    for p in polys:
        q = order_quad(p)
        c = cv2.warpPerspective(g, cv2.getPerspectiveTransform(q.astype(np.float32), dst), (W_, H_), flags=cv2.INTER_LINEAR)
        out.append(np.clip((c - med) / (4 * sd) + 0.5, 0, 1).astype(np.float32))
    return out


@torch.no_grad()
def scores_for_frame(ext, crops, win=2):
    """-> (s_glob, s_pos) arrays (n,), NaN when fewer than 3 modules"""
    n = len(crops)
    if n < 3:
        return np.full(n, np.nan), np.full(n, np.nan)
    f = ext(crops)                                                       # (n, D, h, w)
    fr = torch.flip(f, dims=(2, 3))                                       # 180-degree rotated modules
    n_, d, h, w = f.shape
    s_glob, s_pos = np.zeros(n), np.zeros(n)
    flat = f.permute(0, 2, 3, 1).reshape(n, h * w, d)
    flat_r = fr.permute(0, 2, 3, 1).reshape(n, h * w, d)
    for i in range(n):
        others = [j for j in range(n) if j != i]
        bank = torch.cat([flat[others].reshape(-1, d), flat_r[others].reshape(-1, d)])
        dist = torch.cdist(flat[i], bank).min(1).values                  # (h*w,)
        s_glob[i] = float(dist.topk(min(TOPK, len(dist))).values.mean())
        # location-aware: compare cell (r, c) only with cells (r+dr, c+dc) of the other modules (both rotations)
        ob = torch.cat([f[others], fr[others]])                           # (2(n-1), d, h, w)
        best = torch.full((h, w), float("inf"), device=f.device)
        fi = f[i]
        for dr in range(-win, win + 1):
            for dc in range(-win, win + 1):
                sh = torch.roll(ob, shifts=(dr, dc), dims=(2, 3))
                dd = ((sh - fi[None]) ** 2).sum(1).min(0).values          # (h, w)
                best = torch.minimum(best, dd)
        best = best[win:h - win, win:w - win].sqrt().flatten()            # ignore wrapped border cells
        s_pos[i] = float(best.topk(min(TOPK, len(best))).values.mean())
    return s_glob, s_pos


def zscore(s):
    ok = ~np.isnan(s)
    if ok.sum() < 3:
        return s
    m = np.median(s[ok])
    mad = max(np.median(np.abs(s[ok] - m)) * 1.4826, 1e-6)
    return (s - m) / mad


def ap(p, y):
    o = np.argsort(-p)
    y = y[o]
    tp = np.cumsum(y)
    return float((tp / np.arange(1, len(y) + 1) * y).sum() / max(y.sum(), 1))


def eval_train(ext, max_frames):
    groups = load_groups()
    labs = sorted((TRAIN_ROOT / "IR" / "label").glob("*.json"))
    by = {}
    t0 = time.time()
    for li, lab in enumerate(labs[:max_frames] if max_frames else labs):
        sh = load_json(lab)["shapes"]
        if len(sh) < 3:
            continue
        img = cv2.imread(str(TRAIN_ROOT / "IR" / "image" / (lab.stem + ".jpg")), cv2.IMREAD_COLOR)
        if img is None:
            continue
        sg, sp = scores_for_frame(ext, frame_crops(img, [s["points"] for s in sh]))
        r = by.setdefault(groups[lab.stem], {"y": [], "g": [], "p": [], "gz": [], "pz": [], "n": []})
        r["y"] += [int(s["label"] == "hotspot") for s in sh]
        r["n"] += [len(sh)] * len(sh)                                     # modules in the frame
        for k, v in (("g", sg), ("p", sp), ("gz", zscore(sg)), ("pz", zscore(sp))):
            r[k] += list(v)
        if li % 100 == 0:
            print(f"  {li}/{len(labs)} frames {time.time() - t0:.0f}s", flush=True)
    print("\nAP per training scene (no training at all, so every scene is 'unseen'):")
    print(f"  {'scene':6s} {'hot':>5s} {'normal':>7s} | {'glob':>6s} {'pos':>6s} {'glob_z':>6s} {'pos_z':>6s}")
    allr = {k: [] for k in ("y", "g", "p", "gz", "pz")}
    for gname in sorted(by):
        r = by[gname]
        y = np.array(r["y"])
        for k in allr:
            allr[k] += r[k]
        if y.sum() == 0:
            continue
        vals = [ap(np.nan_to_num(np.array(r[k]), nan=-1e9), y) for k in ("g", "p", "gz", "pz")]
        print(f"  {gname:6s} {int(y.sum()):5d} {int((y == 0).sum()):7d} | " + " ".join(f"{v:6.3f}" for v in vals))
    y = np.array(allr["y"])
    vals = [ap(np.nan_to_num(np.array(allr[k]), nan=-1e9), y) for k in ("g", "p", "gz", "pz")]
    print(f"  {'ALL':6s} {int(y.sum()):5d} {int((y == 0).sum()):7d} | " + " ".join(f"{v:6.3f}" for v in vals))
    print("  (reference, supervised sim3 classifier on unseen scenes: real crops AP 0.920, G02 0.83)")
    save_json({g: {k: [None if (isinstance(v, float) and np.isnan(v)) else v for v in r[k]] for k in r}
               for g, r in by.items()}, WORK / "pc_train_scores.json")
    print("saved", WORK / "pc_train_scores.json")


def score_raw(ext, raw_p, img_dir, out_p, min_conf):
    raw = load_json(raw_p)
    out, t0 = {}, time.time()
    for i, (n, dets) in enumerate(sorted(raw.items())):
        dets = [d for d in dets if d["conf"] >= min_conf]
        img = cv2.imread(str(Path(img_dir) / n), cv2.IMREAD_COLOR)
        if img is None or not dets:
            out[n] = []
            continue
        sg, sp = scores_for_frame(ext, frame_crops(img, [d["points"] for d in dets]))
        gz, pz = zscore(sg), zscore(sp)
        out[n] = [{"pts": [[round(x, 1), round(y, 1)] for x, y in d["points"]], "conf": round(d["conf"], 3),
                   "p": None if np.isnan(b) else round(float(b), 4),
                   "s_glob": None if np.isnan(a) else round(float(a), 4), "s_pos": None if np.isnan(b) else round(float(b), 4),
                   "s_glob_z": None if np.isnan(e) else round(float(e), 4), "s_pos_z": None if np.isnan(c) else round(float(c), 4)}
                  for d, a, b, e, c in zip(dets, sg, sp, gz, pz)]
        if i % 50 == 0:
            print(f"  {i}/{len(raw)} images {time.time() - t0:.0f}s", flush=True)
    save_json({"IR": out, "_info": "in-frame feature anomaly (patchcore_ir.py); p = s_pos (raw location-aware score; per-frame z-scores also given)"}, out_p)
    print("wrote", out_p, sum(len(v) for v in out.values()), "modules")


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--eval-train", action="store_true")
    ap_.add_argument("--max-frames", type=int, default=0)
    ap_.add_argument("--raw")
    ap_.add_argument("--images")
    ap_.add_argument("--out")
    ap_.add_argument("--min-conf", type=float, default=0.25)
    a = ap_.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    ext = Extractor(dev)
    if a.eval_train:
        eval_train(ext, a.max_frames)
    if a.raw:
        score_raw(ext, Path(a.raw).expanduser(), Path(a.images).expanduser(), Path(a.out).expanduser(), a.min_conf)


if __name__ == "__main__":
    main()
