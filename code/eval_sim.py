"""Offline evidence: how do the CURRENT classifiers do on the simulated test regimes?

For every crop in crops_<mod>_sim (real crops + simulated colour-palette IR / far-view EO crops), use only the
fold models that never saw that crop's scene, and report AP on real vs simulated crops. If the simulated regime
collapses, the classifier is out of its depth exactly where v10 puts 90% of its hotspots / 75% of its cracks,
and training on the simulated crops (train_cls.py --set sim) is the fix.

  python eval_sim.py --mod IR            # [--set sim] to evaluate the retrained models the same way
"""
import argparse

import numpy as np
import torch

from cls_model import CropSet, Net, tta_predict
from common import WORK, load_json
from train_cls import w_ap, w_best_f1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--set", default="", help="evaluate models from cls/<mod>_<set>/ instead of the current ones")
    ap.add_argument("--bs", type=int, default=64)
    ap.add_argument("--crops", default="sim", help="crop set to evaluate on: crops_<mod>_<crops>")
    args = ap.parse_args()
    mod, dev = args.mod, ("cuda" if torch.cuda.is_available() else "cpu")
    X = np.load(WORK / f"crops_{mod}_{args.crops}.npy", mmap_mode="r")
    meta = load_json(WORK / f"crops_{mod}_{args.crops}.json")
    items = [dict(m, x=i) for i, m in enumerate(meta)]
    p = np.full(len(meta), np.nan, np.float32)
    mdir = WORK / "cls" / (mod + (f"_{args.set}" if args.set else ""))
    cks = sorted(c for c in mdir.glob("*.pt") if not c.stem.endswith("_full"))
    folds = {}
    for ck in cks:
        d = torch.load(ck, map_location="cpu")
        folds.setdefault(tuple(sorted(d["val_groups"])), []).append(d)
    for vg, ds in folds.items():
        sel = [it for it in items if it["group"] in vg]
        if not sel:
            continue
        models = []
        for d in ds:
            m = Net(d["backbone"], pretrained=False)
            m.load_state_dict({n: v.float() for n, v in d["state"].items()})
            models.append(m.to(dev).eval())
        dl = torch.utils.data.DataLoader(CropSet(X, sel, mod, False), batch_size=args.bs, num_workers=4)
        out = []
        with torch.no_grad(), torch.autocast(dev, enabled=dev == "cuda"):
            for x, s, *_ in dl:
                out.append(tta_predict(models, x.to(dev), s.to(dev))[0].float().cpu().numpy())
        p[[it["x"] for it in sel]] = np.concatenate(out)
        print(f"  fold {vg}: {len(sel)} crops, {len(models)} models", flush=True)
    y = np.array([m["y"] for m in meta], np.float32)
    w = np.array([m["w"] for m in meta], np.float32)
    var = np.array([m.get("kind", m["variant"]) for m in meta])
    grp = np.array([m["group"] for m in meta])
    print(f"\n[{mod}] models from {mdir.name}/ on scenes they never saw")
    for v in sorted(set(var), key=lambda x: x != "orig"):
        s = ~np.isnan(p) & (var == v)
        if s.any() and y[s].sum():
            f, t, pr, rc = w_best_f1(p[s], y[s], w[s])
            per = "  ".join(f"{g} {w_ap(p[s & (grp == g)], y[s & (grp == g)], w[s & (grp == g)]):.2f}"
                            for g in sorted(set(grp[s & (y > 0)])))
            print(f"  {'real crops' if v == 'orig' else 'simulated ' + v:24s} AP {w_ap(p[s], y[s], w[s]):.3f}  "
                  f"best F1 {f:.3f}  | per scene AP: {per}")
            normal = s & (y == 0)
            print(f"  {'':24s} normal modules with p >= 0.5: {float((p[normal] >= 0.5).mean()):.1%}")


if __name__ == "__main__":
    main()
