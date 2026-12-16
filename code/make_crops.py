"""Cut every labelled module out of the training images (all anomalies + a sample of normal modules).

Output: ~/solar/work/crops_<mod>.npy (N, 320, 192, 3 uint8) and crops_<mod>.json (labels, groups, weights...)
"""
import argparse

import cv2
import numpy as np

from common import ANOMALY, CAUSES, TRAIN_ROOT, WORK, category, load_groups, load_json, save_json
from crops import Frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--normals", type=int, default=12, help="normal modules sampled per image")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    groups = load_groups()
    for mod in ("EO", "IR"):
        rng = np.random.RandomState(0)
        X, meta = [], []
        labs = sorted((TRAIN_ROOT / mod / "label").glob("*.json"))
        for li, lab in enumerate(labs):
            ip = TRAIN_ROOT / mod / "image" / (lab.stem + ".jpg")
            if not ip.exists():
                continue
            shapes = load_json(lab)["shapes"]
            fr = Frame(cv2.imread(str(ip), cv2.IMREAD_COLOR), mod)
            an = [s for s in shapes if s["label"] == ANOMALY[mod]]
            no = [s for s in shapes if s["label"] == "solar_panel"]
            keep = [no[i] for i in rng.permutation(len(no))[:args.normals]]
            wn = len(no) / max(len(keep), 1)                 # each sampled normal stands for wn normals
            for s in an + keep:
                c, sc = fr.crop(s["points"])
                y = int(s["label"] != "solar_panel")
                cause = CAUSES[mod].index(category(s["label"], s["reason"])) if y else -1
                X.append(c)
                meta.append({"image": lab.stem, "group": groups[lab.stem], "y": y, "cause": cause,
                             "w": 1.0 if y else wn, "scal": sc})
            if li % 200 == 0:
                print(f"  {mod} {li}/{len(labs)}", flush=True)
        X = np.stack(X)
        np.save(WORK / f"crops_{mod}.npy", X)
        save_json(meta, WORK / f"crops_{mod}.json")
        ys = np.array([m["y"] for m in meta])
        print(f"{mod}: {len(X)} crops ({ys.sum()} anomalies, {len(ys) - ys.sum()} normal) -> {WORK / f'crops_{mod}.npy'}")


if __name__ == "__main__":
    main()
