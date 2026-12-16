"""Detect modules with a trained OBB model, then snap every box to the blacked-out background.

  python predict.py --mod EO --split val  --weights ~/solar/runs/EO_v2/weights/best.pt
  python predict.py --mod IR --split test --weights ...
Output (conf >= 0.05, sorted by conf):
  ~/solar/work/raw_<mod>_<split>.json            refined outlines (+ modules recovered from the mask)
  ~/solar/work/raw_<mod>_<split>_norefine.json   detector boxes as they are (for comparison)
"""
import argparse
from pathlib import Path

import cv2
import numpy as np

from common import TEST_ROOT, TRAIN_ROOT, WORK, load_json, save_json
from geometry import refine
from ir_palette import to_gray3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--split", choices=["val", "test", "ext"], required=True)
    ap.add_argument("--images", default=None, help="--split ext: folder of extra images (inference only)")
    ap.add_argument("--name", default="ext", help="--split ext: output raw_<mod>_<name>.json")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--imgsz", type=int, default=None)
    ap.add_argument("--iou", type=float, default=0.3, help="NMS IoU (class-agnostic)")
    ap.add_argument("--bs", type=int, default=4)
    args = ap.parse_args()

    from ultralytics import YOLO as UYOLO

    imgsz = args.imgsz or (1280 if args.mod == "EO" else 1024)
    if args.split == "val":
        names = load_json(WORK / "splits.json")[args.mod]["val"]
        paths = [TRAIN_ROOT / args.mod / "image" / n for n in names]
    elif args.split == "ext":
        paths = sorted(p for p in Path(args.images).expanduser().iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    else:
        paths = sorted((TEST_ROOT / args.mod / "image").glob("*.jpg"))
    print(f"{len(paths)} images, imgsz={imgsz}")

    model = UYOLO(str(Path(args.weights).expanduser()))
    refined, plain = {}, {}
    n_drop = n_extra = 0
    for b in range(0, len(paths), args.bs):
        chunk = paths[b:b + args.bs]
        imgs = [cv2.imread(str(p), cv2.IMREAD_COLOR) for p in chunk]
        # undo colour palettes; curve=False = the mapping the current raw_IR_*.json were made with (module order)
        feed = [to_gray3(im, curve=False) for im in imgs] if args.mod == "IR" else imgs
        results = model.predict(source=feed, imgsz=imgsz, conf=0.05, iou=args.iou, agnostic_nms=True,
                                max_det=450, half=True, verbose=False)
        for p, im, r in zip(chunk, imgs, results):
            ob = r.obb
            pts = ob.xyxyxyxy.cpu().numpy().astype(np.float64)
            cls = ob.cls.cpu().numpy().astype(int)
            conf = ob.conf.cpu().numpy()
            order = conf.argsort()[::-1]
            pts, cls, conf = pts[order], cls[order], conf[order]
            labels = [r.names[int(c)] for c in cls]
            plain[p.name] = [{"label": l, "conf": round(float(c), 4), "points": np.round(q, 1).tolist()}
                             for l, c, q in zip(labels, conf, pts)]
            extras = []
            new = refine(im, list(pts), conf, extras=extras)        # mask from the ORIGINAL image
            dets = [{"label": l, "conf": round(float(c), 4), "points": q}
                    for l, c, q in zip(labels, conf, new) if q is not None]
            dets += [{"label": "solar_panel", "conf": 0.9, "points": q, "recovered": True} for q in extras]
            n_drop += sum(q is None for q in new)
            n_extra += len(extras)
            refined[p.name] = sorted(dets, key=lambda d: -d["conf"])
        if (b // args.bs) % 25 == 0:
            print(f"  {min(b + args.bs, len(paths))}/{len(paths)}", flush=True)

    tag = args.name if args.split == "ext" else args.split
    save_json(refined, WORK / f"raw_{args.mod}_{tag}.json")
    save_json(plain, WORK / f"raw_{args.mod}_{tag}_norefine.json")
    print(f"detections: {sum(len(v) for v in plain.values())} -> refined {sum(len(v) for v in refined.values())}"
          f" (dropped {n_drop} on black/duplicates, recovered {n_extra} from the mask)")


if __name__ == "__main__":
    main()
