"""Training-free local hot-spot detector for IR modules (no learning, no labels at inference).

A hotspot in a far-view IR frame is a small bright blob (one cell or less) or a thin bright strip inside a module.
Every module is rectified to the same upright size; a grey-scale white top-hat (crop minus its morphological opening)
keeps only bright structures smaller than ~1.5 cells, so the smooth temperature gradient across a module and between
modules cancels. Structures that every module of the frame has at the same place (junction box, frame clamps) are
removed by subtracting the pixel-wise median top-hat map of all modules of the frame (both 180-degree rotations).
Module score = mean of the 3 largest remaining pixels / robust brightness spread of the frame.

  python spot_ir.py --eval-train --train <train/IR dir> --groups <train_groups.csv> [--out train_scores.json]
  python spot_ir.py --sub sub_v23.json --images <test/IR/image dir> --out spot_test.json
"""
import argparse
import csv
import json
import time
from pathlib import Path

import cv2
import numpy as np

from crops import order_quad
from ir_palette import to_gray3

W_, H_ = 40, 64          # upright module crop (portrait)
K = 11                   # opening size: removes bright structures narrower than ~1.5 cells
B = 2                    # ignored border


def frame_maps(img, polys):
    g = to_gray3(img)[..., 0].astype(np.float32)
    dst = np.float32([[0, 0], [W_, 0], [W_, H_], [0, H_]])
    crops = []
    for p in polys:
        q = order_quad(p).astype(np.float32)
        crops.append(cv2.warpPerspective(g, cv2.getPerspectiveTransform(q, dst), (W_, H_), flags=cv2.INTER_LINEAR))
    crops = np.stack(crops)
    v = crops[:, B:-B, B:-B].ravel()
    lo, hi = np.percentile(v, [5, 95])
    spread = max((hi - lo) / 3.29, 2.0)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (K, K))
    th = np.stack([c - cv2.morphologyEx(c, cv2.MORPH_OPEN, ker) for c in crops]) / spread
    th = th[:, B:-B, B:-B]
    return th


def scores(img, polys):
    """-> dict of arrays (n,): th (top-hat), pos (top-hat minus same-position median of the frame)"""
    n = len(polys)
    th = frame_maps(img, polys)
    top = lambda m: np.sort(m.reshape(len(m), -1), 1)[:, -3:].mean(1)
    s_th = top(th)
    if n >= 3:
        ref = np.median(np.concatenate([th, th[:, ::-1, ::-1]]), 0)
        s_pos = top(np.clip(th - ref[None], 0, None))
    else:
        s_pos = s_th.copy()
    return {"th": s_th, "pos": s_pos}


def zs(s):
    m = np.median(s)
    mad = max(np.median(np.abs(s - m)) * 1.4826, 1e-6)
    return (s - m) / mad


def ap(p, y):
    o = np.argsort(-p)
    y = y[o]
    tp = np.cumsum(y)
    return float((tp / np.arange(1, len(y) + 1) * y).sum() / max(y.sum(), 1))


def best_f1(p, y):
    o = np.argsort(-p)
    ys, ps = y[o], p[o]
    tp = np.cumsum(ys)
    k = np.arange(1, len(ys) + 1)
    f1 = 2 * tp / (k + ys.sum())
    i = int(f1.argmax())
    return float(f1[i]), float(ps[i])


def eval_train(a):
    groups = {r["frame_id"]: r["group"] for r in csv.DictReader(open(a.groups, encoding="utf-8"))}
    root = Path(a.train)
    rows = []
    t0 = time.time()
    labs = sorted((root / "label").glob("*.json"))
    for i, lab in enumerate(labs):
        sh = json.load(open(lab, encoding="utf-8"))["shapes"]
        if len(sh) < 3:
            continue
        img = cv2.imread(str(root / "image" / (lab.stem + ".jpg")), cv2.IMREAD_COLOR)
        if img is None:
            continue
        sc = scores(img, [s["points"] for s in sh])
        zt, zp = zs(sc["th"]), zs(sc["pos"])
        for j, s in enumerate(sh):
            rows.append({"img": lab.stem, "g": groups.get(lab.stem, "?"), "n": len(sh), "y": int(s["label"] == "hotspot"),
                         "th": float(sc["th"][j]), "pos": float(sc["pos"][j]), "zth": float(zt[j]), "zpos": float(zp[j])})
        if i % 200 == 0:
            print(f"  {i}/{len(labs)} {time.time() - t0:.0f}s", flush=True)
    keys = ("th", "pos", "zth", "zpos")
    print(f"\n{'subset':10s} {'hot':>5s} {'norm':>6s} | " + " ".join(f"{k:>6s}" for k in keys) + " | best F1 (zpos) @thr")
    subsets = [(g, lambda r, g=g: r["g"] == g) for g in sorted({r["g"] for r in rows})]
    subsets += [("far>=20", lambda r: r["n"] >= 20), ("ALL", lambda r: True)]
    for name, f in subsets:
        rr = [r for r in rows if f(r)]
        y = np.array([r["y"] for r in rr])
        if y.sum() == 0:
            continue
        aps = [ap(np.array([r[k] for r in rr]), y) for k in keys]
        bf, bt = best_f1(np.array([r["zpos"] for r in rr]), y)
        print(f"{name:10s} {int(y.sum()):5d} {int((y == 0).sum()):6d} | " + " ".join(f"{v:6.3f}" for v in aps) + f" | {bf:.3f} @ {bt:.2f}")
    if a.out:
        json.dump(rows, open(a.out, "w"))
        print("saved", a.out)


def score_sub(a):
    sub = json.load(open(a.sub, encoding="utf-8"))
    out = {}
    for key, objs in sub.items():
        if "/IR/" not in key:
            continue
        name = key.split("/")[-1]
        img = cv2.imread(str(Path(a.images) / name), cv2.IMREAD_COLOR)
        if img is None or len(objs) < 3:
            out[name] = []
            continue
        sc = scores(img, [o["points"] for o in objs])
        zt, zp = zs(sc["th"]), zs(sc["pos"])
        out[name] = [{"i": j, "label": o["label"], "th": round(float(sc["th"][j]), 4), "pos": round(float(sc["pos"][j]), 4),
                      "zth": round(float(zt[j]), 3), "zpos": round(float(zp[j]), 3)} for j, o in enumerate(objs)]
    json.dump(out, open(a.out, "w"))
    print("wrote", a.out, sum(len(v) for v in out.values()), "modules")


if __name__ == "__main__":
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--eval-train", action="store_true")
    ap_.add_argument("--train")
    ap_.add_argument("--groups")
    ap_.add_argument("--sub")
    ap_.add_argument("--images")
    ap_.add_argument("--out")
    a = ap_.parse_args()
    if a.eval_train:
        eval_train(a)
    if a.sub:
        score_sub(a)
