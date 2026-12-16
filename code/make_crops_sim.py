"""Training crops = real crops + crops from training frames simulated into the test regimes (see sim.py).

No test-set information is used (see sim.py). Where v10 puts its flags: 1429/1581 hotspots in the 200 colour-palette IR frames and 537/711 cracks in the
far-view EO frames. Neither regime exists in training: test colour-IR modules are ~2,100 px and go through the
palette inversion; training hotspot modules are 9k-31k px gray. Test EO modules are mostly 1k-26k px; training
crack modules are 98k-220k px. sim.variants() shrinks each training frame to a module size drawn from the test
distribution of its regime and, for the colour regime, renders it through the measured palette with a measured
temperature window; the crops are then cut through the normal test path (crops.Frame).
Frames with the rare anomalies (few physical modules) get extra simulated copies.
Simulated crops keep their frame's group, so the group folds stay honest.

  python make_crops_sim.py            # -> ~/solar/work/crops_<mod>_sim.{npy,json}
  python train_cls.py --mod IR --set sim ... ; python predict_cls.py --mod IR --split test --set sim
"""
import argparse
import collections

import cv2
import numpy as np

from common import ANOMALY, CAUSES, TRAIN_ROOT, WORK, category, load_groups, load_json, save_json
from crops import CROP_H, CROP_W, Frame
from sim import variants

# extra simulated copies for frames that contain these rare anomalies (G02's 190 hotspots are one module)
EXTRA = {"IR": {"G01": 2, "G03": 2, "G04": 2}, "EO": {"G01": 2, "G07": 2, "G04": 1}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--normals", type=int, default=12)
    ap.add_argument("--mods", default="IR,EO")
    ap.add_argument("--set", default="sim", help="output name: crops_<mod>_<set>.{npy,json}")
    args = ap.parse_args()
    groups = load_groups()
    for mod in args.mods.split(","):
        rng = np.random.RandomState(1)
        labs = [l for l in sorted((TRAIN_ROOT / mod / "label").glob("*.json"))
                if (TRAIN_ROOT / mod / "image" / (l.stem + ".jpg")).exists()]
        per = []
        for lab in labs:
            shapes = load_json(lab)["shapes"]
            per.append(sum(s["label"] == ANOMALY[mod] for s in shapes) +
                       min(args.normals, sum(s["label"] == "solar_panel" for s in shapes)))
        cap = 6 * sum(per)                                     # orig + at most 5 simulated copies per frame
        path = WORK / f"crops_{mod}_{args.set}.npy"
        X = np.lib.format.open_memmap(path, mode="w+", dtype=np.uint8, shape=(cap, CROP_H, CROP_W, 3))
        meta, k, n_var = [], 0, collections.Counter()
        for li, lab in enumerate(labs):
            img = cv2.imread(str(TRAIN_ROOT / mod / "image" / (lab.stem + ".jpg")), cv2.IMREAD_COLOR)
            shapes = load_json(lab)["shapes"]
            g = groups[lab.stem]
            has_anom = any(s["label"] == ANOMALY[mod] for s in shapes)
            extra = EXTRA[mod].get(g, 0) if has_anom else 0
            frames = [("orig", img, shapes)] + variants(mod, img, shapes, rng, n_extra=extra)
            for var, im, shp in frames:
                fr = Frame(im, mod)
                fr.set_modules([s["points"] for s in shp])            # only active with SOLAR_DIFF=1
                an = [s for s in shp if s["label"] == ANOMALY[mod]]
                no = [s for s in shp if s["label"] == "solar_panel"]
                keep = [no[i] for i in rng.permutation(len(no))[:args.normals]]
                wn = len(no) / max(len(keep), 1)
                for s in an + keep:
                    c, sc = fr.crop(s["points"])
                    y = int(s["label"] != "solar_panel")
                    X[k] = c
                    meta.append({"image": lab.stem, "group": g, "y": y, "w": 1.0 if y else wn,
                                 "cause": CAUSES[mod].index(category(s["label"], s["reason"])) if y else -1,
                                 "scal": sc, "variant": "orig" if var == "orig" else "sim", "kind": var})
                    k += 1
                n_var[var] += 1
            if li % 100 == 0:
                print(f"  {mod} {li}/{len(labs)}  crops {k}", flush=True)
        X.flush()
        del X
        full = np.load(path, mmap_mode="r")                    # trim to the crops actually written
        np.save(WORK / f"crops_{mod}_{args.set}.tmp.npy", full[:k])
        del full
        (WORK / f"crops_{mod}_{args.set}.tmp.npy").replace(path)
        save_json(meta, WORK / f"crops_{mod}_{args.set}.json")
        kinds = collections.Counter((m["kind"], m["y"]) for m in meta)
        print(f"{mod}: {k} crops; frames per variant {dict(n_var)}; crops (variant, anomaly): {dict(kinds)}")


if __name__ == "__main__":
    main()
