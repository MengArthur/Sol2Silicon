"""Second opinion on "is this module defective": the YOLO detector's own crack / hotspot class.

The detector was trained end to end on the whole image (it sees the neighbours, the scene, the glare), while the
crop classifier only sees one rectified module. This script asks the detector for every crack/hotspot box down to
conf 0.001 (no class-agnostic NMS, so a module can be both "panel" and "hotspot"), gives each refined module the
highest anomaly confidence of a box that overlaps it, and compares on the validation scenes (the detector never saw
them; the classifier scores there come from fold models that never saw them either):

  cnn       : classifier p_anomaly (what v3/v6 used)
  det       : detector anomaly confidence
  mean_w    : w * rank(cnn) + (1 - w) * rank(det)      (ranks inside the split, so no calibration is needed)
  max       : max(rank(cnn), rank(det))

  python det_score.py --mod IR --weights ~/solar/runs/IR_v2/weights/best.pt      # score val + test, print table
  python det_score.py --mod IR --write mean_0.5                                  # reuse cached scores, write cls file

--write replaces p_anomaly in work/cls_<mod>_{val,test}.json (root-cause probabilities stay the classifier's) and
backs up the classifier file once to cls_<mod>_<split>_cnn.json. The new score is a rank, NOT a probability:
make the submission with --n-eo / --n-ir (fixed number of flagged modules), never with the default threshold.
Undo: --write cnn.
"""
import argparse
import shutil
from pathlib import Path

import cv2
import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon

from common import ANOMALY, CLASSES, TEST_ROOT, TRAIN_ROOT, WORK, load_groups, load_gt, load_json, save_json
from ir_palette import to_gray3
from train_cls import w_ap, w_best_f1

WEIGHTS = (0.3, 0.5, 0.7)


def poly(points):
    g = Polygon([(float(x), float(y)) for x, y in points])
    return g if g.is_valid else g.buffer(0)


def iou(a, b):
    i = a.intersection(b).area
    return i / max(a.area + b.area - i, 1e-9)


def image_paths(mod, split):
    raw = load_json(WORK / f"raw_{mod}_{split}.json")
    root = (TRAIN_ROOT if split == "val" else TEST_ROOT) / mod / "image"
    return raw, [root / n for n in raw]


def multi_label_nms():
    """Ultralytics NMS keeps only each anchor's TOP class (multi_label=False), so classes=[anomaly] drops every
    anchor where 'solar_panel' scores higher and most modules get an anomaly score of exactly 0 (no ranking).
    With multi_label=True every anchor contributes its anomaly confidence."""
    import functools
    import importlib
    patched = []
    for name in ("ultralytics.utils.ops", "ultralytics.utils.nms"):
        try:
            m = importlib.import_module(name)
        except ImportError:
            continue
        f = getattr(m, "non_max_suppression", None)
        if f is not None and not isinstance(f, functools.partial):
            setattr(m, "non_max_suppression", functools.partial(f, multi_label=True))
            patched.append(name)
    print("multi-label NMS patched in:", patched or "NOTHING (check the ultralytics version)")


def detect(mod, split, weights, imgsz, bs, min_iou, invert=True):
    """-> {image: [anomaly score per refined module, same order as raw_<mod>_<split>.json]}"""
    from ultralytics import YOLO as UYOLO
    multi_label_nms()
    raw, paths = image_paths(mod, split)
    cid = CLASSES[mod].index(ANOMALY[mod])
    model = UYOLO(str(Path(weights).expanduser()))
    out, n_box = {}, 0
    for b in range(0, len(paths), bs):
        chunk = paths[b:b + bs]
        imgs = [cv2.imread(str(p), cv2.IMREAD_COLOR) for p in chunk]
        feed = [to_gray3(im) for im in imgs] if (mod == "IR" and invert) else imgs
        res = model.predict(source=feed, imgsz=imgsz, conf=0.001, iou=0.5, agnostic_nms=False, classes=[cid],
                            max_det=1000, half=True, verbose=False)
        for p, r in zip(chunk, res):
            G = [poly(q) for q in r.obb.xyxyxyxy.cpu().numpy()]
            C = r.obb.conf.cpu().numpy().astype(float)
            n_box += len(G)
            M = [poly(d["points"]) for d in raw[p.name]]
            s = [0.0] * len(M)
            if G and M:
                mi, gi = STRtree(G).query(M, predicate="intersects")   # only overlapping pairs
                for a, b in zip(mi, gi):
                    if C[b] > s[a] and iou(M[a], G[b]) >= min_iou:
                        s[a] = float(C[b])
            out[p.name] = s
        if (b // bs) % 25 == 0:
            print(f"  {split} {min(b + bs, len(paths))}/{len(paths)}", flush=True)
    print(f"{mod} {split}: {n_box} anomaly boxes, {sum(len(v) for v in out.values())} modules scored")
    return out


def ranks(x):
    o = np.argsort(np.argsort(x, kind="stable"), kind="stable").astype(np.float64)
    # ties (e.g. many det scores of 0) get their average rank
    _, inv, cnt = np.unique(x, return_inverse=True, return_counts=True)
    sums = np.bincount(inv, weights=o)
    return (sums / cnt)[inv] / max(len(x) - 1, 1)


def candidates(cnn, det):
    rc, rd = ranks(cnn), ranks(det)
    c = {"cnn": cnn, "det": det, "max": np.maximum(rc, rd)}
    for w in WEIGHTS:
        c[f"mean_{w}"] = w * rc + (1 - w) * rd
    return c


def flat(mod, split, det):
    raw, cls = load_json(WORK / f"raw_{mod}_{split}.json"), base_cls(mod, split)
    names = list(raw)
    cnn = np.array([pr[0] for n in names for pr in cls[n]], np.float64)
    d = np.array([v for n in names for v in det[n]], np.float64)
    assert len(cnn) == len(d), "raw / cls / det files are out of sync - rerun det_score.py with --redo"
    return names, raw, cls, cnn, d


def base_cls(mod, split):
    bak = WORK / f"cls_{mod}_{split}_cnn.json"
    return load_json(bak if bak.exists() else WORK / f"cls_{mod}_{split}.json")


def evaluate_val(mod, det):
    names, raw, _, cnn, d = flat(mod, "val", det)
    gt = load_gt(mod, names)
    y, grp = [], []
    g_of = load_groups()
    for n in names:
        anom = [poly(s["points"]) for s in gt[n] if s["label"] == ANOMALY[mod]]
        for det_ in raw[n]:
            m = poly(det_["points"])
            y.append(float(any(iou(m, a) >= 0.5 for a in anom)))
            grp.append(g_of.get(Path(n).stem, "?"))
    y, grp = np.array(y), np.array(grp)
    w = np.ones_like(y)
    k = int(y.sum())
    print(f"\n[{mod}] validation: {len(y)} detected modules, {k} of them anomalous "
          f"(groups {sorted(set(grp[y > 0]))})")
    if k == 0:
        print("  no anomalies in the validation scenes - nothing to compare")
        return
    gs = sorted(set(grp[y > 0]))
    print(f"  {'score':10s} {'AP':>6s} {'P@K':>6s} {'bestF1':>7s}  " + "  ".join(f"AP {g}" for g in gs))
    for name, s in candidates(cnn, d).items():
        top = np.argsort(-s)[:k]
        per = "  ".join(f"{w_ap(s[grp == g], y[grp == g], w[grp == g]):6.3f}" for g in gs)
        print(f"  {name:10s} {w_ap(s, y, w):6.3f} {y[top].mean():6.3f} {w_best_f1(s, y, w)[0]:7.3f}  {per}")
    print(f"  (K = {k}: P@K = precision when flagging exactly as many modules as there are anomalies)")


def write(mod, which, det_cache):
    for split in ("val", "test"):
        names, raw, cls, cnn, d = flat(mod, split, det_cache[split])
        s = candidates(cnn, d)[which]
        bak = WORK / f"cls_{mod}_{split}_cnn.json"
        if not bak.exists():
            shutil.copy(WORK / f"cls_{mod}_{split}.json", bak)
        out, i = {}, 0
        for n in names:
            out[n] = []
            for pr in cls[n]:
                out[n].append([float(s[i])] + list(pr[1:]))
                i += 1
        save_json(out, WORK / f"cls_{mod}_{split}.json")
        print(f"{split}: wrote cls_{mod}_{split}.json with p_anomaly = {which}")
    if which != "cnn":
        print("score is a rank now -> build the submission with --n-eo / --n-ir")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--weights", default=None, help="default ~/solar/runs/<mod>_v2/weights/best.pt")
    ap.add_argument("--imgsz", type=int, default=None)
    ap.add_argument("--bs", type=int, default=4)
    ap.add_argument("--min-iou", type=float, default=0.3, help="anomaly box must overlap the module this much")
    ap.add_argument("--redo", action="store_true", help="run the detector again even if cached scores exist")
    ap.add_argument("--write", default=None, help="cnn | det | max | mean_0.3 | mean_0.5 | mean_0.7")
    ap.add_argument("--no-invert", action="store_true", help="IR: feed colour images as they are (palette-trained model)")
    ap.add_argument("--tag", default="", help="cache name suffix, one per detector (e.g. pal)")
    args = ap.parse_args()
    mod = args.mod
    weights = args.weights or str(WORK.parent / "runs" / f"{mod}_v2" / "weights" / "best.pt")
    imgsz = args.imgsz or (1280 if mod == "EO" else 1024)

    cache = {}
    for split in ("val", "test"):
        f = WORK / f"det_{mod}_{split}{'_' + args.tag if args.tag else ''}.json"
        if f.exists() and not args.redo:
            cache[split] = load_json(f)
        else:
            cache[split] = detect(mod, split, weights, imgsz, args.bs, args.min_iou, invert=not args.no_invert)
            save_json(cache[split], f)
    evaluate_val(mod, cache["val"])

    _, _, _, cnn_t, d_t = flat(mod, "test", cache["test"])
    print(f"\n[{mod}] test: {len(cnn_t)} modules; detector anomaly conf >0.1: {(d_t > 0.1).sum()}, "
          f">0.25: {(d_t > 0.25).sum()}; rank correlation cnn vs det "
          f"{np.corrcoef(ranks(cnn_t), ranks(d_t))[0, 1]:.2f}")
    if args.write:
        write(mod, args.write, cache)


if __name__ == "__main__":
    main()
