"""Crops of CLOSE-UP EO modules only, for a dedicated close-up crack classifier (training set only).

Every training crack is on a large module (smallest ~51k px). The general EO classifier also learned far-view
modules and gives almost every close-up module a score near 1.0, so it cannot rank close-up cracks. This set keeps
only modules of at least MIN_AREA px (half the smallest training crack), all cracks plus up to --normals normal
close-up modules per frame (hard negatives from the same panels).

  python make_crops_close.py      # -> ~/solar/work/crops_EO_close.{npy,json}
  python train_cls.py --mod EO --set close ...
"""
import argparse

import cv2
import numpy as np

from common import CAUSES, TRAIN_ROOT, WORK, category, load_groups, load_json, save_json
from crops import CROP_H, CROP_W, Frame


def area(p):
    return float(cv2.contourArea(np.asarray(p, np.float32)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--normals", type=int, default=20)
    ap.add_argument("--set", default="close", help="output crops_EO_<set>.{npy,json}")
    args = ap.parse_args()
    groups = load_groups()
    labs = [l for l in sorted((TRAIN_ROOT / "EO" / "label").glob("*.json"))
            if (TRAIN_ROOT / "EO" / "image" / (l.stem + ".jpg")).exists()]
    cracks = [area(s["points"]) for l in labs for s in load_json(l)["shapes"] if s["label"] == "crack"]
    min_area = 0.5 * min(cracks)
    print(f"smallest training crack {min(cracks):.0f} px -> close-up modules >= {min_area:.0f} px")
    rng = np.random.RandomState(0)
    plan = []
    for lab in labs:
        shapes = [s for s in load_json(lab)["shapes"] if area(s["points"]) >= min_area]
        an = [s for s in shapes if s["label"] == "crack"]
        no = [s for s in shapes if s["label"] == "solar_panel"]
        keep = [no[i] for i in rng.permutation(len(no))[:args.normals]]
        if an or keep:
            plan.append((lab, an, keep, len(no)))
    n = sum(len(a) + len(k) for _, a, k, _ in plan)
    X = np.lib.format.open_memmap(WORK / f"crops_EO_{args.set}.npy", mode="w+", dtype=np.uint8, shape=(n, CROP_H, CROP_W, 3))
    meta, i = [], 0
    for li, (lab, an, keep, n_no) in enumerate(plan):
        fr = Frame(cv2.imread(str(TRAIN_ROOT / "EO" / "image" / (lab.stem + ".jpg")), cv2.IMREAD_COLOR), "EO")
        wn = n_no / max(len(keep), 1)
        for s in an + keep:
            c, sc = fr.crop(s["points"])
            y = int(s["label"] == "crack")
            X[i] = c
            meta.append({"image": lab.stem, "group": groups[lab.stem], "y": y, "w": 1.0 if y else wn,
                         "cause": CAUSES["EO"].index(category(s["label"], s["reason"])) if y else -1,
                         "scal": sc, "variant": "orig"})
            i += 1
        if li % 100 == 0:
            print(f"  {li}/{len(plan)} frames, {i} crops", flush=True)
    X.flush()
    save_json(meta, WORK / f"crops_EO_{args.set}.json")
    ys = np.array([m["y"] for m in meta])
    by_g = {}
    for m in meta:
        by_g.setdefault(m["group"], [0, 0])[m["y"]] += 1
    print(f"close-up crops: {i} ({ys.sum()} cracks); per group [normal, crack]: {dict(sorted(by_g.items()))}")


if __name__ == "__main__":
    main()
