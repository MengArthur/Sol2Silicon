"""Colour-palette copies of every training IR image, so the detector sees test-style colour images in training.

200 of the 696 test IR images (59% of the test IR modules) use a colour palette that never appears in training
(an iron-type palette). Rendering uses the generic iron palette of palettes.py (no test information).
Converting them back to gray loses most of the contrast: the modules sit in the orange-to-white end. Instead,
each training image (all groups) is rendered through that palette with a random temperature window that puts the
modules where they are in the test images, and the copies are added to the training set. The detector is then
used on the test images as they are (no palette inversion).

  python palette_aug.py            # -> ~/solar/yolo/IR/{images,labels}/pal, ~/solar/yolo/data_IR_fullpal.yaml
  python train.py --mod IR --full --tag pal --data data_IR_fullpal.yaml
"""
import shutil

import cv2
import numpy as np
import yaml

from common import YOLO, load_groups
from palettes import iron_bgr


def render(gray, rng):
    """gray uint8 (H, W) -> BGR uint8 in the test palette"""
    g = gray.astype(np.float32)
    fg = g > 12
    if fg.sum() < 100:
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    lo, hi = np.percentile(g[fg], [2, 98])
    u, v = rng.uniform(0.25, 0.60), rng.uniform(0.88, 1.0)          # where the module pixels land on the curve
    t = np.clip(u + (g - lo) / max(hi - lo, 1.0) * (v - u), 0, 1)
    out = iron_bgr(t)
    out[~fg] = 0                                                       # blacked-out background stays black
    out = np.clip(out + rng.normal(0, 2.0, out.shape), 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(75, 95))])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


RENDERS = 2               # colour copies per training image (different random windows)
RENDERS_ANOM = 6          # frames with a hotspot from G01/G03/G04 (few physical modules -> oversample x3);
                          # G02's 190 hotspots are one physical module photographed again and again: not oversampled
OVERSAMPLE_GROUPS = {"G01", "G03", "G04"}


def main():
    base = YOLO / "IR"
    out_i, out_l = base / "images" / "pal", base / "labels" / "pal"
    for d in (out_i, out_l):
        if d.exists():
            shutil.rmtree(d)                                   # rerun = fresh set, no stale copies
        d.mkdir(parents=True)
    groups = load_groups()
    rng = np.random.default_rng(0)
    n = n_anom = 0
    for sub in ("train", "val"):
        for p in sorted((base / "images" / sub).glob("*.jpg")):
            img = cv2.imread(str(p), cv2.IMREAD_COLOR)
            lab = base / "labels" / sub / (p.stem + ".txt")
            text = lab.read_text() if lab.exists() else ""
            hot = any(line.split()[:1] == ["1"] for line in text.splitlines())
            k = RENDERS_ANOM if hot and groups.get(p.stem) in OVERSAMPLE_GROUPS else RENDERS
            n_anom += k == RENDERS_ANOM
            for r in range(k):
                cv2.imwrite(str(out_i / f"{p.stem}_pal{r}.jpg"), render(img[..., 1], rng))
                if lab.exists():
                    shutil.copy(lab, out_l / f"{p.stem}_pal{r}.txt")
                n += 1
    names = yaml.safe_load(open(YOLO / "data_IR_full.yaml"))["names"]
    with open(YOLO / "data_IR_fullpal.yaml", "w") as f:
        yaml.safe_dump({"path": str(base), "train": ["images/train", "images/val", "images/pal"],
                        "val": "images/val", "names": names}, f, sort_keys=False)
    cv2.imwrite(str(YOLO / "pal_example.jpg"), np.hstack([img, render(img[..., 1], rng)]))
    print(f"{n} colour copies ({n_anom} oversampled hotspot frames) -> {out_i}; dataset {YOLO / 'data_IR_fullpal.yaml'}; example {YOLO / 'pal_example.jpg'}")


if __name__ == "__main__":
    main()
