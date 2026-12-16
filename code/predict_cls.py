"""Classify every detected module (anomaly probability + root-cause probabilities) with the fold ensemble + TTA.

  python predict_cls.py --mod IR --split val     # honest: only models that never saw the validation groups
  python predict_cls.py --mod IR --split test    # all models
Input : ~/solar/work/raw_<mod>_<split>.json (from predict.py)
Output: ~/solar/work/cls_<mod>_<split>.json  {image: [[p_anomaly, p_cause0, p_cause1, p_cause2], ...]} (same order)
"""
import argparse
from pathlib import Path

import cv2
import numpy as np
import torch

from common import TEST_ROOT, TRAIN_ROOT, WORK, load_groups, load_json, save_json
from cls_model import Net, norm_scal, to_tensor, tta_predict
from crops import Frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--split", choices=["val", "test", "ext"], required=True)
    ap.add_argument("--images", default=None, help="--split ext: folder of extra images (all models, like test)")
    ap.add_argument("--name", default="ext", help="--split ext: reads raw_<mod>_<name>.json, writes cls_<mod>_<name>.json")
    ap.add_argument("--bs", type=int, default=64)
    ap.add_argument("--set", default="", help="model set suffix: 'sim' -> work/cls/<mod>_sim/")
    args = ap.parse_args()
    mod = args.mod
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tag = args.name if args.split == "ext" else args.split
    raw = load_json(WORK / f"raw_{mod}_{tag}.json")
    root = (Path(args.images).expanduser() if args.split == "ext"
            else (TRAIN_ROOT if args.split == "val" else TEST_ROOT) / mod / "image")

    need = set()
    if args.split == "val":
        g = load_groups()
        need = {g[n[:-4]] for n in raw}
    models = []
    for ck in sorted((WORK / "cls" / (mod + (f"_{args.set}" if args.set else ""))).glob("*.pt")):
        d = torch.load(ck, map_location="cpu")
        if need and not need <= set(d["val_groups"]):
            continue                                            # this fold was trained on the validation scenes
        m = Net(d["backbone"], pretrained=False)
        m.load_state_dict({n: v.float() for n, v in d["state"].items()})
        models.append(m.to(dev).eval())
        print("  model", ck.name)
    assert models, "no classifier checkpoints found (run train_cls.py first)"

    out, buf, owner = {}, [], []

    def flush():
        if not buf:
            return
        x = torch.stack([b[0] for b in buf]).to(dev)
        s = torch.stack([b[1] for b in buf]).to(dev)
        with torch.no_grad(), torch.autocast(dev, enabled=dev == "cuda"):
            pa, pc = tta_predict(models, x, s)
        pa, pc = pa.float().cpu().numpy(), pc.float().cpu().numpy()
        for (name, j), a, c in zip(owner, pa, pc):
            out[name][j] = [round(float(a), 5)] + [round(float(v), 4) for v in c]
        buf.clear()
        owner.clear()

    for i, (name, dets) in enumerate(sorted(raw.items())):
        out[name] = [None] * len(dets)
        if dets:
            fr = Frame(cv2.imread(str(root / name), cv2.IMREAD_COLOR), mod)
            # same-frame reference for SOLAR_DIFF=1 (no effect otherwise): confident module outlines of this image
            fr.set_modules([d["points"] for d in dets if d.get("conf", 1) >= 0.5] or [d["points"] for d in dets])
            for j, d in enumerate(dets):
                c, sc = fr.crop(d["points"])
                buf.append((to_tensor(c), norm_scal(sc, mod)))
                owner.append((name, j))
                if len(buf) >= args.bs:
                    flush()
        if i % 100 == 0:
            print(f"  {i}/{len(raw)}", flush=True)
    flush()
    save_json(out, WORK / f"cls_{mod}_{tag}.json")
    p = np.array([v[0] for dets in out.values() for v in dets])
    print(f"{mod} {args.split}: {len(p)} modules, {int((p >= 0.5).sum())} with p_anomaly >= 0.5, models: {len(models)}")


if __name__ == "__main__":
    main()
