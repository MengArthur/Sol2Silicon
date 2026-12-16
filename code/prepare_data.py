"""Convert the labelme polygons to YOLO-OBB format and make a group-wise train/val split.

Output: ~/solar/yolo/{EO,IR}/{images,labels}/{train,val}, data_<mod>.yaml (val split),
        data_<mod>_full.yaml (train on everything), ~/solar/work/splits.json
"""
import argparse
import collections
import csv
import os
from pathlib import Path

import cv2
import numpy as np
import yaml

from common import CLASSES, GROUPS_CSV, TRAIN_ROOT, WORK, YOLO, load_json, save_json


def to_obb(points, w, h):
    """Polygon (2 = rectangle corners, >=3 = vertices) -> 4 normalized corners of the min-area rectangle."""
    pts = np.asarray(points, dtype=np.float32)
    if len(pts) == 2:
        (x1, y1), (x2, y2) = pts
        pts = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32)
    box = cv2.boxPoints(cv2.minAreaRect(pts))
    box[:, 0] = np.clip(box[:, 0] / w, 0, 1)
    box[:, 1] = np.clip(box[:, 1] / h, 0, 1)
    return box.reshape(-1)


def link(src, dst):
    if dst.exists() or dst.is_symlink():
        dst.unlink()
    try:
        os.symlink(src, dst)
        return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--val-groups", default="G01,G03",
                    help="groups held out for validation (G01: 34 crack, G03: 31 hotspot)")
    args = ap.parse_args()
    val_groups = set(args.val_groups.split(","))

    with open(GROUPS_CSV, encoding="utf-8") as f:
        group = {r["frame_id"]: r["group"] for r in csv.DictReader(f)}

    splits = {"val_groups": sorted(val_groups)}
    for mod, names in CLASSES.items():
        cid = {n: i for i, n in enumerate(names)}
        base = YOLO / mod
        for sub in ("train", "val"):
            (base / "images" / sub).mkdir(parents=True, exist_ok=True)
            (base / "labels" / sub).mkdir(parents=True, exist_ok=True)
        stats = collections.defaultdict(collections.Counter)
        missing_img = failed_link = 0
        split_names = {"train": [], "val": []}
        for lab in sorted((TRAIN_ROOT / mod / "label").glob("*.json")):
            d = load_json(lab)
            stem = lab.stem
            sub = "val" if group[stem] in val_groups else "train"
            split_names[sub].append(stem + ".jpg")
            w, h = d["imageWidth"], d["imageHeight"]
            lines = []
            for s in d["shapes"]:
                if s["label"] not in cid:
                    raise ValueError(f"{lab}: unexpected label {s['label']} for {mod}")
                c = cid[s["label"]]
                lines.append(" ".join([str(c)] + [f"{v:.6f}" for v in to_obb(s["points"], w, h)]))
                stats[sub][s["label"]] += 1
            stats[sub]["images"] += 1
            (base / "labels" / sub / (stem + ".txt")).write_text("\n".join(lines) + "\n")
            img = TRAIN_ROOT / mod / "image" / (stem + ".jpg")
            if not img.exists():
                missing_img += 1
            elif not link(img, base / "images" / sub / (stem + ".jpg")):
                failed_link += 1
        splits[mod] = split_names

        names_map = {i: n for i, n in enumerate(names)}
        with open(YOLO / f"data_{mod}.yaml", "w") as f:
            yaml.safe_dump({"path": str(base), "train": "images/train", "val": "images/val",
                            "names": names_map}, f, sort_keys=False)
        with open(YOLO / f"data_{mod}_full.yaml", "w") as f:
            yaml.safe_dump({"path": str(base), "train": ["images/train", "images/val"],
                            "val": "images/val", "names": names_map}, f, sort_keys=False)

        print(f"== {mod}")
        for sub in ("train", "val"):
            print(f"   {sub:5s}", dict(stats[sub]))
        if missing_img or failed_link:
            print(f"   WARNING: {missing_img} images missing, {failed_link} symlinks failed")

    save_json(splits, WORK / "splits.json")
    print("wrote", YOLO, "and", WORK / "splits.json")


if __name__ == "__main__":
    main()
