"""EO crack features that compare every module with the OTHER modules of the same picture.

  python features_eo.py --split train    # all ground-truth modules of the training images (+ labels, groups)
  python features_eo.py --split val      # detected modules (raw_EO_val.json)
  python features_eo.py --split test     # detected modules (raw_EO_test.json)
Output: ~/solar/work/feat_EO_<split>.npz

1. Self-referential patch score (AnomalyDINO, WACV 2025 / MuSc, ICLR 2024 idea, training-free):
   DINOv2 patch features of a module are matched against the patches of its sibling modules. Normal glass,
   cell grid, reflections and panel type are shared by the siblings, so they find close matches; a chip or a
   crack exists only on one module, so its patches stay far from everything -> high score.
   The reference comes from the test picture itself, so new scenes are not "unseen".
2. White-chip detector: small, compact, bright blobs (morphological top-hat), also relative to the siblings.
"""
import argparse

import cv2
import numpy as np
import torch

from common import TEST_ROOT, TRAIN_ROOT, WORK, CAUSES, category, load_groups, load_json
from crops import Frame

PH, PW = 23, 14                     # patch grid -> input 322 x 196 for a patch-14 ViT
MAX_BANK = 40                       # at most this many sibling modules as reference
NAMES = ["sr_top1", "sr_top3", "sr_top10", "sr_mean", "sr_med", "sr_rel3", "sr_local3",
         "chip_n", "chip_max", "chip_con", "chip_n_rel", "chip_max_rel",
         "bright_rel", "std_rel", "log_area", "aspect", "log_n_mod"]
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


class Embedder:
    def __init__(self, name, dev, pretrained=True):
        import timm
        self.dev = dev
        self.m = timm.create_model(name, pretrained=pretrained, num_classes=0, img_size=(PH * 14, PW * 14)).to(dev).eval()
        self.pre = getattr(self.m, "num_prefix_tokens", 1)

    @torch.no_grad()
    def __call__(self, crops, bs=64):
        out = []
        for i in range(0, len(crops), bs):
            x = np.stack([cv2.resize(cv2.cvtColor(c, cv2.COLOR_BGR2RGB), (PW * 14, PH * 14),
                                     interpolation=cv2.INTER_AREA) for c in crops[i:i + bs]]).astype(np.float32) / 255
            x = torch.from_numpy(((x - MEAN) / STD).transpose(0, 3, 1, 2)).to(self.dev)
            with torch.autocast(self.dev, enabled=self.dev == "cuda"):
                t = self.m.forward_features(x)[:, self.pre:, :]
            t = torch.nn.functional.normalize(t.float(), dim=-1).reshape(len(x), PH, PW, -1)
            out.append(t[:, 1:-1, 1:-1].reshape(len(x), -1, t.shape[-1]))      # drop the border ring of patches
        return torch.cat(out)                                                    # N x P x D (on device)


def selfref(P, sib, rng):
    """P: N x P x D unit vectors. For every module: distance of each patch to its nearest sibling patch."""
    n = len(P)
    f = np.full((n, 7), np.nan, np.float32)
    sib_idx = np.nonzero(sib)[0]
    for i in range(n):
        others = sib_idx[sib_idx != i]
        if len(others) < 2:
            continue
        if len(others) > MAX_BANK:
            others = rng.choice(others, MAX_BANK, replace=False)
        bank = P[torch.as_tensor(others, device=P.device)].reshape(-1, P.shape[-1])
        sim = torch.cat([(P[i] @ bank[j:j + 8192].T).max(1).values[:, None] for j in range(0, len(bank), 8192)], 1).max(1).values
        d = np.sort((1 - sim).cpu().numpy())[::-1]
        f[i, :5] = [d[0], d[:3].mean(), d[:10].mean(), d.mean(), np.median(d)]
    f[:, 6] = f[:, 1] - f[:, 4]                                                   # outlier patches vs the module's own level
    ref = np.nanmedian(f[sib, 1]) if np.isfinite(f[sib, 1]).any() else np.nan
    f[:, 5] = f[:, 1] / ref if np.isfinite(ref) and ref > 0 else np.nan          # vs the picture's typical module
    return f


def chips(crop):
    """Small compact bright blobs (white chips on the glass); thin grid lines are filtered out by shape."""
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    th = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))[8:-8, 8:-8]
    med = float(np.median(th))
    mad = float(np.median(np.abs(th - med))) + 1.0
    b = (th > max(20.0, med + 6 * mad)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(b, connectivity=8)
    cnt, best_a, best_c = 0, 0.0, 0.0
    for k in range(1, n):
        x, y, w, h, a = st[k]
        if a < 3 or a > 600 or max(w, h) > 30 or max(w, h) > 3 * min(w, h) or a < 0.3 * w * h:
            continue
        cnt += 1
        best_a = max(best_a, float(a))
        best_c = max(best_c, float(th[lab == k].max() - med) / mad)
    return cnt, best_a, best_c, float(g.mean()), float(g.std())


def image_features(emb, img, polys, sib, rng):
    fr = Frame(img, "EO")
    crops, scal = [], []
    for p in polys:
        c, s = fr.crop(p)
        crops.append(c)
        scal.append(s)
    scal = np.asarray(scal, np.float32)
    sib = np.asarray(sib, bool)
    if sib.sum() < 3:
        sib = np.ones(len(crops), bool)
    sr = selfref(emb(crops), sib, rng)
    ch = np.array([chips(c) for c in crops], np.float32)
    rel = lambda v: v - np.median(v[sib])
    sd = lambda v: float(np.median(np.abs(v[sib] - np.median(v[sib])))) + 1.0
    n = len(crops)
    return np.column_stack([sr, ch[:, :3], rel(ch[:, 0]), rel(ch[:, 1]),
                            rel(ch[:, 3]) / sd(ch[:, 3]), rel(ch[:, 4]) / sd(ch[:, 4]),
                            scal[:, 0], scal[:, 1], np.full(n, np.log(n))]).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["train", "val", "test"], required=True)
    ap.add_argument("--backbone", default="vit_small_patch14_dinov2.lvd142m")
    ap.add_argument("--no-pretrained", action="store_true", help="only for smoke tests")
    args = ap.parse_args()
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    emb = Embedder(args.backbone, dev, pretrained=not args.no_pretrained)
    rng = np.random.RandomState(0)
    out = WORK / f"feat_EO_{args.split}.npz"
    rows, ys, cz, img_of, idx = [], [], [], [], []
    if args.split == "train":
        groups = load_groups()
        labs = sorted(p for p in (TRAIN_ROOT / "EO" / "label").glob("*.json")
                      if (TRAIN_ROOT / "EO" / "image" / (p.stem + ".jpg")).exists())
        for k, lab in enumerate(labs):
            sh = load_json(lab)["shapes"]
            if not sh:
                continue
            img = cv2.imread(str(TRAIN_ROOT / "EO" / "image" / (lab.stem + ".jpg")), cv2.IMREAD_COLOR)
            rows.append(image_features(emb, img, [s["points"] for s in sh], [True] * len(sh), rng))
            for i, s in enumerate(sh):
                y = int(s["label"] == "crack")
                ys.append(y)
                cz.append(CAUSES["EO"].index(category("crack", s["reason"])) if y else -1)
                img_of.append(lab.stem)
                idx.append(i)
            if k % 100 == 0:
                print(f"  {k}/{len(labs)}", flush=True)
        np.savez_compressed(out, X=np.concatenate(rows), y=np.array(ys, np.int8), cause=np.array(cz, np.int8),
                            image=np.array(img_of), group=np.array([groups[s] for s in img_of]),
                            sidx=np.array(idx, np.int32), names=np.array(NAMES))
        print(f"train: {len(ys)} modules ({sum(ys)} cracks) -> {out}")
    else:
        raw = load_json(WORK / f"raw_EO_{args.split}.json")
        root = (TRAIN_ROOT if args.split == "val" else TEST_ROOT) / "EO" / "image"
        for k, (name, dets) in enumerate(sorted(raw.items())):
            if not dets:
                continue
            img = cv2.imread(str(root / name), cv2.IMREAD_COLOR)
            rows.append(image_features(emb, img, [d["points"] for d in dets], [d["conf"] >= 0.3 for d in dets], rng))
            img_of += [name] * len(dets)
            idx += list(range(len(dets)))
            if k % 100 == 0:
                print(f"  {k}/{len(raw)}", flush=True)
        X = np.concatenate(rows) if rows else np.zeros((0, len(NAMES)), np.float32)
        np.savez_compressed(out, X=X, image=np.array(img_of), idx=np.array(idx, np.int32), names=np.array(NAMES))
        print(f"{args.split}: {len(X)} detected modules -> {out}")


if __name__ == "__main__":
    main()
