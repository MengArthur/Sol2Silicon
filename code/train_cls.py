"""Train the per-module anomaly classifier with group-wise 3-fold cross-validation.

  python train_cls.py --mod IR --backbone convnext_small.fb_in22k_ft_in1k
  python train_cls.py --mod EO --backbone vit_base_patch14_dinov2.lvd142m --lr 3e-5
Each fold is validated on scenes (groups) it never saw; one more model ("full") is trained on all scenes
and is only used for the test set. Models that are already trained are skipped.
Output: ~/solar/work/cls/<mod>/<tag>_f<k>.pt and ~/solar/work/cls/oof_<mod>_<tag>.json
"""
import argparse
import math
import time

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from common import CAUSES, DATA, FOLDS, WORK, load_json, save_json
from cls_model import SCAL_MEAN, CropSet, Net, tta_predict
from crops import CROP_H, CROP_W, local_norm

EXT_MAP = {"No-Anomaly": (0, -1), "Cell": (1, 1), "Cell-Multi": (1, 1), "Hot-Spot": (1, 1), "Hot-Spot-Multi": (1, 1),
           "Diode": (1, 2), "Diode-Multi": (1, 2), "Cracking": (1, 0)}


def _ext_consistent(g, rng):
    """External crop -> the same 3 channels + 4 scalars as crops.Frame.crop, with a simulated frame around it.
    (v1 copied the module-normalised channel into the image-normalised slot and used constant scalars, which lets
    a model recognise external crops by their format instead of by their content.)"""
    g = g.astype(np.float32)
    med = float(np.median(g))
    lo, hi = np.percentile(g, [5, 95])
    sd_mod = max((hi - lo) / 3.29, 2.0)
    f_std = sd_mod * rng.uniform(1.0, 3.0)                    # spread of the (unseen) frame
    f_med = med - rng.normal(0, 0.7) * f_std                  # the module may be warmer or cooler than the frame
    norm = np.clip((g - f_med) / (3 * f_std) * 127 + 128, 0, 255)
    scal = [float(rng.uniform(-6.5, -4.0)), float(1.667 + rng.normal(0, 0.05)),
            float((g.mean() - f_med) / f_std), float((np.percentile(g, 99) - f_med) / f_std)]
    g8 = np.clip(g, 0, 255).astype(np.uint8)
    return np.dstack([g8, norm.astype(np.uint8), local_norm(g8)]), scal


def load_external(n_max=3000, seed=0, weight=0.3, consistent=False):
    """InfraredSolarModules (Raptor Maps, MIT licence): 24x40 px IR module crops. Optional.
    n_max per class (anomaly / normal); 'Offline-Module', 'Shadowing', 'Soiling', 'Vegetation' are not used
    (whole-module heating is a different defect type from a local hotspot)."""
    root = DATA / "InfraredSolarModules"
    try:
        meta = load_json(root / "module_metadata.json")
        rng = np.random.RandomState(seed)
        by = {0: [], 1: []}
        for v in meta.values():
            if v.get("anomaly_class") in EXT_MAP:
                by[EXT_MAP[v["anomaly_class"]][0]].append(v)
        items = []
        for y, lst in by.items():
            for j in rng.permutation(len(lst))[:n_max]:
                v = lst[j]
                g = cv2.imread(str(root / v["image_filepath"]), cv2.IMREAD_GRAYSCALE)
                if g is None:
                    continue
                g = cv2.resize(g, (CROP_W, CROP_H), interpolation=cv2.INTER_CUBIC)
                if consistent:
                    x, scal = _ext_consistent(g, rng)
                else:
                    ln = local_norm(g)
                    x, scal = np.dstack([g, ln, ln]), list(SCAL_MEAN["IR"])
                items.append({"x": x, "y": y, "cause": EXT_MAP[v["anomaly_class"]][1],
                              "scal": scal, "lw": weight, "src": 1, "w": 1.0, "group": "EXT"})
        print(f"external InfraredSolarModules: {len(items)} crops")
        return items
    except Exception as e:                                     # the dataset is optional
        print(f"external data not used ({type(e).__name__}: {e})")
        return []


def w_ap(p, y, w):
    o = np.argsort(-p)
    y, w = y[o], w[o]
    tp, fp = np.cumsum(w * y), np.cumsum(w * (1 - y))
    prec = tp / np.maximum(tp + fp, 1e-9)
    return float((prec * w * y).sum() / max((w * y).sum(), 1e-9))


def w_best_f1(p, y, w):
    best = (0.0, 0.5, 0.0, 0.0)
    # thresholds taken from the scores themselves (a fixed 0.05..0.95 grid misses very confident models)
    cand = np.unique(np.concatenate([np.quantile(p, np.linspace(0, 1, 400)), p[y > 0], np.arange(0.05, 0.96, 0.05)]))
    for t in cand:
        k = p >= t
        tp, fp, fn = (w * y * k).sum(), (w * (1 - y) * k).sum(), (w * y * ~k).sum()
        f = 2 * tp / max(2 * tp + fp + fn, 1e-9)
        if f > best[0]:
            best = (float(f), float(t), float(tp / max(tp + fp, 1e-9)), float(tp / max(tp + fn, 1e-9)))
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--backbone", default="convnext_small.fb_in22k_ft_in1k")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--bs", type=int, default=32)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--synth", type=float, default=0.15, help="probability of painting a synthetic anomaly")
    ap.add_argument("--iters", type=int, default=300, help="iterations per epoch")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--no-pretrained", action="store_true")
    ap.add_argument("--no-ext", action="store_true")
    ap.add_argument("--ext-max", type=int, default=3000, help="external crops per class (anomaly / normal)")
    ap.add_argument("--ext-weight", type=float, default=0.3)
    ap.add_argument("--ext-share", type=float, default=None, help="max fraction of each class drawn from external data")
    ap.add_argument("--ext-v2", action="store_true", help="external crops with consistent channels / scalars")
    ap.add_argument("--out-set", default=None, help="model directory suffix (default = --set)")
    ap.add_argument("--name", default="", help="model file tag (default: backbone name); use to add more models")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--set", default="", help="crop set suffix, e.g. 'sim' -> crops_<mod>_sim.*, models in cls/<mod>_sim/")
    args = ap.parse_args()
    mod, tag = args.mod, (args.name or args.backbone.split(".")[0])
    if args.seed is not None:
        torch.manual_seed(args.seed)
        np.random.seed(args.seed)
    sfx = f"_{args.set}" if args.set else ""
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    out = WORK / "cls" / (mod + (f"_{args.out_set}" if args.out_set else sfx))
    out.mkdir(parents=True, exist_ok=True)

    X = np.load(WORK / f"crops_{mod}{sfx}.npy", mmap_mode="r")
    meta = load_json(WORK / f"crops_{mod}{sfx}.json")
    items = [dict(m, x=i) for i, m in enumerate(meta)]
    ext = (load_external(args.ext_max, weight=args.ext_weight, consistent=args.ext_v2)
           if (mod == "IR" and not args.no_ext) else [])
    y_all = np.array([m["y"] for m in meta], np.float32)
    w_all = np.array([m["w"] for m in meta], np.float32)
    oof_p, oof_c = np.full(len(meta), np.nan, np.float32), np.zeros((len(meta), 3), np.float32)

    jobs = [(f"f{i}", vg) for i, vg in enumerate(FOLDS[mod])] + [("full", [])]   # "full" = all scenes, for the test set
    for k, val_groups in jobs:
        ck = out / f"{tag}_{k}.pt"
        if k == "full" and ck.exists():
            print(f"[{mod} {tag} full] found {ck.name}, skip")
            continue
        va = [it for it in items if it["group"] in val_groups]
        tr = [it for it in items if it["group"] not in val_groups] + ext
        model = Net(args.backbone, pretrained=not args.no_pretrained).to(dev)
        if ck.exists():
            print(f"[{mod} {tag} {k}] found {ck.name}, skip training")
            model.load_state_dict({n: v.float() for n, v in torch.load(ck, map_location="cpu")["state"].items()})
        else:
            pos = np.array([it["y"] for it in tr], bool)
            cc = np.bincount([it["cause"] for it in tr if it["cause"] >= 0 and it.get("src", 0) == 0], minlength=3) + 1.0
            cw = torch.tensor((1 / cc) / (1 / cc).sum() * 3, dtype=torch.float32, device=dev)
            sw = np.where(pos, 0.25 / max(pos.sum(), 1), 0.75 / max((~pos).sum(), 1))
            if args.ext_share is not None:                     # cap the external share of each class
                ext_m = np.array([it.get("src", 0) == 1 for it in tr], bool)
                for cls_m, tot in ((pos, 0.25), (~pos, 0.75)):
                    a, b = cls_m & ext_m, cls_m & ~ext_m
                    if a.any() and b.any():
                        sw[a] = tot * args.ext_share / a.sum()
                        sw[b] = tot * (1 - args.ext_share) / b.sum()
            sampler = torch.utils.data.WeightedRandomSampler(sw, num_samples=args.iters * args.bs, replacement=True)
            dl = torch.utils.data.DataLoader(CropSet(X, tr, mod, True, args.synth), batch_size=args.bs, sampler=sampler,
                                             num_workers=args.workers, drop_last=True, persistent_workers=args.workers > 0)
            head = [p for n, p in model.named_parameters() if not n.startswith("b.")]
            opt = torch.optim.AdamW([{"params": model.b.parameters(), "lr": args.lr},
                                     {"params": head, "lr": args.lr * 10}], weight_decay=0.05)
            total, warm = args.epochs * args.iters, args.iters // 2
            sched = torch.optim.lr_scheduler.LambdaLR(
                opt, lambda s: (s + 1) / warm if s < warm else 0.5 * (1 + math.cos(math.pi * (s - warm) / max(total - warm, 1))))
            scaler = torch.amp.GradScaler(enabled=dev == "cuda")
            print(f"[{mod} {tag} {k}] train {len(tr)} ({int(pos.sum())} anomalies), held-out groups {val_groups}", flush=True)
            for ep in range(args.epochs):
                model.train()
                t0, tot = time.time(), 0.0
                for x, s, y, c, w in dl:
                    x, s, y, c, w = (t.to(dev, non_blocking=True) for t in (x, s, y, c, w))
                    with torch.autocast(dev, enabled=dev == "cuda"):
                        la, lc = model(x, s)
                    loss = (F.binary_cross_entropy_with_logits(la.float(), y, reduction="none") * w).mean()
                    m = c >= 0
                    if m.any():
                        loss = loss + 0.5 * F.cross_entropy(lc[m].float(), c[m], weight=cw)
                    opt.zero_grad(set_to_none=True)
                    scaler.scale(loss).backward()
                    scaler.unscale_(opt)
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
                    scaler.step(opt)
                    scaler.update()
                    sched.step()
                    tot += loss.item()
                print(f"   epoch {ep + 1}/{args.epochs} loss {tot / len(dl):.4f} ({time.time() - t0:.0f}s)", flush=True)
            torch.save({"state": {n: v.half() if v.is_floating_point() else v for n, v in model.state_dict().items()},
                        "backbone": args.backbone, "mod": mod, "val_groups": val_groups}, ck)

        if not va:
            del model
            continue
        # out-of-fold predictions on scenes this fold never saw
        model.eval()
        vl = torch.utils.data.DataLoader(CropSet(X, va, mod, False), batch_size=args.bs * 2, num_workers=args.workers)
        ps, pcs = [], []
        with torch.no_grad(), torch.autocast(dev, enabled=dev == "cuda"):
            for x, s, *_ in vl:
                a, c = tta_predict([model], x.to(dev), s.to(dev))
                ps.append(a.float().cpu().numpy())
                pcs.append(c.float().cpu().numpy())
        idx = np.array([it["x"] for it in va])
        if len(idx):
            oof_p[idx], oof_c[idx] = np.concatenate(ps), np.concatenate(pcs)
            yv, wv, pv = y_all[idx], w_all[idx], oof_p[idx]
            f, t, pr, rc = w_best_f1(pv, yv, wv)
            print(f"[{mod} {tag} {k}] unseen groups {val_groups}: {int(yv.sum())} anomalies, "
                  f"AP {w_ap(pv, yv, wv):.3f}, best F1 {f:.3f} (P {pr:.2f} R {rc:.2f} at {t:.3f})", flush=True)
        del model

    ok = ~np.isnan(oof_p)
    f, t, pr, rc = w_best_f1(oof_p[ok], y_all[ok], w_all[ok])
    print(f"== {mod} {tag} all folds: AP {w_ap(oof_p[ok], y_all[ok], w_all[ok]):.3f}, "
          f"F1 {f:.3f} (P {pr:.2f} R {rc:.2f}) at threshold {t:.3f}")
    if "variant" in meta[0]:                                   # make_crops_sim: real crops vs simulated test regime
        var = np.array([m["variant"] for m in meta])
        for v in ("orig", "sim"):
            sel = ok & (var == v)
            if sel.any() and y_all[sel].sum():
                print(f"   {v:5s} crops: AP {w_ap(oof_p[sel], y_all[sel], w_all[sel]):.3f}  "
                      f"best F1 {w_best_f1(oof_p[sel], y_all[sel], w_all[sel])[0]:.3f}  ({int(y_all[sel].sum())} anomalies)")
    cz = np.array([m["cause"] for m in meta])
    for ci, name in enumerate(CAUSES[mod]):
        sel = ok & (cz == ci)
        if sel.any():
            print(f"   {name:14s} n={int(sel.sum()):4d}  detected at that threshold {float((oof_p[sel] >= t).mean()):.2f}"
                  f"  cause predicted correctly {float((oof_c[sel].argmax(1) == ci).mean()):.2f}")
    save_json({"p": [None if np.isnan(v) else round(float(v), 5) for v in oof_p],
               "pc": np.round(oof_c, 4).tolist()}, WORK / "cls" / f"oof{('_' + args.out_set) if args.out_set else sfx}_{mod}_{tag}.json")


if __name__ == "__main__":
    main()
