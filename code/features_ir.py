"""Physical hotspot features for every IR module, all RELATIVE (to the module itself or to its sibling modules).

  python features_ir.py --split train    # all ground-truth modules of the training images (+ labels, groups)
  python features_ir.py --split val      # detected modules (raw_IR_val.json)
  python features_ir.py --split test     # detected modules (raw_IR_test.json)
Output: ~/solar/work/feat_IR_<split>.npz

Why relative: the test set has new scenes, other cameras and colour palettes. "Is part of this module much
hotter than the rest of it / than the other modules in the same picture" does not depend on any of that
(IEC TS 62446-3 also defines hotspots by the temperature difference to a reference).
"""
import argparse
from multiprocessing import Pool

import cv2
import numpy as np

from common import TEST_ROOT, TRAIN_ROOT, WORK, category, load_groups, load_json
from crops import Frame
from ir_palette import is_colored

H, W = 80, 48                 # module resampled to 80 x 48 (portrait) - 6 cell columns of 8 px
KS = (10, 40, 160)
NAMES = ([f"own_hot_{k}" for k in KS] + [f"sib_hot_{k}" for k in KS] +
         ["sib_abs_40", "strip_own", "strip_sib", "strip_own_min", "cell_hot", "cell_n_hot", "blob_n", "blob_max",
          "mod_vs_img", "own_range", "own_std", "is_colour", "log_area", "aspect", "log_n_mod", "img_std"])


def _topk_mean(a, k):
    return np.sort(a.reshape(len(a), -1), 1)[:, -k:].mean(1)


def image_features(img, polys, sib):
    """img: BGR image; polys: list of point lists; sib: bool mask of modules used as reference ("siblings")."""
    fr = Frame(img, "IR")
    raw, scal = [], []
    for p in polys:
        c, s = fr.crop(p)
        raw.append(cv2.resize(c[..., 0].astype(np.float32), (W, H), interpolation=cv2.INTER_AREA))
        scal.append(s)
    g = np.stack(raw)                                                  # N x H x W  "temperature"
    scal = np.asarray(scal, np.float32)
    sib = np.asarray(sib, bool)
    if sib.sum() < 3:
        sib = np.ones(len(g), bool)
    ref = np.median(g[sib], 0)                                        # the typical module of this picture
    mad = np.median(np.abs(g[sib] - ref), 0) + 2.0
    dev = (g - ref) / mad                                             # deviation from the siblings, per pixel
    med = np.median(g.reshape(len(g), -1), 1)
    own = g - med[:, None, None]
    omad = np.median(np.abs(own).reshape(len(g), -1), 1) + 2.0
    on = own / omad[:, None, None]                                    # deviation from the module itself

    f = [_topk_mean(on, k) for k in KS] + [_topk_mean(dev, k) for k in KS] + [_topk_mean(np.abs(dev), 40)]
    t_own = np.stack([on[:, :, i * 16:(i + 1) * 16].mean((1, 2)) for i in range(3)], 1)   # bypass substrings
    t_sib = np.stack([dev[:, :, i * 16:(i + 1) * 16].mean((1, 2)) for i in range(3)], 1)
    f += [t_own.max(1) - np.median(t_own, 1), t_sib.max(1) - np.median(t_sib, 1), np.median(t_own, 1) - t_own.min(1)]
    cells = on.reshape(len(g), 10, 8, 6, 8).mean((2, 4)).reshape(len(g), -1)              # 10 x 6 cells
    cm = np.median(cells, 1)
    cmad = np.median(np.abs(cells - cm[:, None]), 1) + 0.25
    f += [(cells.max(1) - cm) / cmad, ((cells - cm[:, None]) > 3 * cmad[:, None]).sum(1).astype(np.float32)]
    bn, bm = [], []
    for x in on:                                                      # small hot blobs (difference of Gaussians)
        big = cv2.resize(x, (W * 2, H * 2), interpolation=cv2.INTER_LINEAR)
        dog = cv2.GaussianBlur(big, (0, 0), 1.5) - cv2.GaussianBlur(big, (0, 0), 4.0)
        peak = (dog == cv2.dilate(dog, np.ones((5, 5), np.uint8))) & (dog > 1.5)
        bn.append(float(peak.sum()))
        bm.append(float(dog.max()))
    f += [np.asarray(bn), np.asarray(bm)]
    sm = med[sib]
    f += [(med - np.median(sm)) / (np.median(np.abs(sm - np.median(sm))) + 1.0),
          (np.percentile(g.reshape(len(g), -1), 99, 1) - np.percentile(g.reshape(len(g), -1), 1, 1)) / fr.std,
          g.reshape(len(g), -1).std(1) / fr.std]
    n = len(g)
    f += [np.full(n, float(is_colored(img))), scal[:, 0], scal[:, 1], np.full(n, np.log(n)), np.full(n, fr.std)]
    return np.stack(f, 1).astype(np.float32)


def _train_job(stem):
    d = load_json(TRAIN_ROOT / "IR" / "label" / (stem + ".json"))
    sh = d["shapes"]
    img = cv2.imread(str(TRAIN_ROOT / "IR" / "image" / (stem + ".jpg")), cv2.IMREAD_COLOR)
    if img is None or not sh:
        return None
    X = image_features(img, [s["points"] for s in sh], [True] * len(sh))
    y = [int(s["label"] == "hotspot") for s in sh]
    cz = [["H_panel_crack", "H_microcrack", "H_bypass"].index(category("hotspot", s["reason"])) if yy else -1
          for s, yy in zip(sh, y)]
    return stem, X, y, cz, list(range(len(sh)))


def _det_job(args):
    root, name, dets = args
    if not dets:
        return name, np.zeros((0, len(NAMES)), np.float32)
    img = cv2.imread(str(root / name), cv2.IMREAD_COLOR)
    return name, image_features(img, [d["points"] for d in dets], [d["conf"] >= 0.3 for d in dets])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "val", "test"], required=True)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    out = WORK / f"feat_IR_{args.split}.npz"
    with Pool(args.workers) as pool:
        if args.split == "train":
            groups = load_groups()
            stems = sorted(p.stem for p in (TRAIN_ROOT / "IR" / "label").glob("*.json")
                           if (TRAIN_ROOT / "IR" / "image" / (p.stem + ".jpg")).exists())
            res = [r for r in pool.imap(_train_job, stems, chunksize=4) if r is not None]
            X = np.concatenate([r[1] for r in res])
            y = np.concatenate([r[2] for r in res]).astype(np.int8)
            cz = np.concatenate([r[3] for r in res]).astype(np.int8)
            img = np.concatenate([[r[0]] * len(r[2]) for r in res])
            grp = np.array([groups[s] for s in img])
            sidx = np.concatenate([r[4] for r in res]).astype(np.int32)
            np.savez_compressed(out, X=X, y=y, cause=cz, image=img, group=grp, sidx=sidx, names=np.array(NAMES))
            print(f"train: {len(X)} modules ({int(y.sum())} hotspots) from {len(res)} images -> {out}")
        else:
            raw = load_json(WORK / f"raw_IR_{args.split}.json")
            root = (TRAIN_ROOT if args.split == "val" else TEST_ROOT) / "IR" / "image"
            res = dict(pool.imap(_det_job, [(root, n, d) for n, d in raw.items()], chunksize=4))
            names = sorted(raw)
            X = np.concatenate([res[n] for n in names]) if names else np.zeros((0, len(NAMES)), np.float32)
            img = np.concatenate([[n] * len(raw[n]) for n in names]) if names else np.array([])
            idx = np.concatenate([np.arange(len(raw[n])) for n in names]) if names else np.array([])
            np.savez_compressed(out, X=X, image=img, idx=idx, names=np.array(NAMES))
            print(f"{args.split}: {len(X)} detected modules from {len(names)} images -> {out}")


if __name__ == "__main__":
    main()
