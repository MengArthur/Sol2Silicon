"""Choose the two thresholds per modality and report the official-style score of the whole system.

  anomaly threshold : from the out-of-fold predictions of ALL groups (every scene judged by models that never saw it)
  box threshold     : from the detector's validation groups, with the official localization metric
Output: ~/solar/work/thresholds2.json
"""
import argparse

import numpy as np

from assemble import build, strip
from common import CAUSES, WORK, load_gt, load_json, save_json
from metric import evaluate, format_report
from train_cls import w_ap, w_best_f1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recall-bias", type=float, default=0.85,
                    help="multiply the best-F1 anomaly threshold by this (a missed root-cause category zeroes the text score)")
    args = ap.parse_args()
    thr = {}
    for mod in ("EO", "IR"):
        meta = load_json(WORK / f"crops_{mod}.json")
        y = np.array([m["y"] for m in meta], np.float32)
        w = np.array([m["w"] for m in meta], np.float32)
        cz = np.array([m["cause"] for m in meta])
        grp = np.array([m["group"] for m in meta])
        ps = []
        for f in sorted((WORK / "cls").glob(f"oof_{mod}_*.json")):
            p = np.array([np.nan if v is None else v for v in load_json(f)["p"]], np.float32)
            ok = ~np.isnan(p)
            print(f"[{mod}] {f.stem[len('oof_' + mod) + 1:]:36s} AP {w_ap(p[ok], y[ok], w[ok]):.3f}  F1 {w_best_f1(p[ok], y[ok], w[ok])[0]:.3f}")
            ps.append(p)
        p = np.nanmean(np.stack(ps), 0)
        ok = ~np.isnan(p)
        f1, t, pr, rc = w_best_f1(p[ok], y[ok], w[ok])
        ta = round(t * args.recall_bias, 3)
        print(f"[{mod}] ensemble of {len(ps)}: AP {w_ap(p[ok], y[ok], w[ok]):.3f}  F1 {f1:.3f} (P {pr:.2f} R {rc:.2f}) at {t:.2f}"
              f" -> anomaly threshold {ta}")
        for ci, name in enumerate(CAUSES[mod]):
            sel = ok & (cz == ci)
            if sel.any():
                per = {g: f"{float((p[sel & (grp == g)] >= ta).mean()):.2f}" for g in sorted(set(grp[sel]))}
                print(f"      {name:14s} n={int(sel.sum()):4d} detected {float((p[sel] >= ta).mean()):.2f}  by group {per}")
        thr[mod] = {"anom": ta, "box": 0.25}

    gts = {mod: load_gt(mod, list(load_json(WORK / f"raw_{mod}_val.json"))) for mod in ("EO", "IR")}
    for mod in ("EO", "IR"):
        best = (-1, 0.25)
        for b in np.arange(0.05, 0.8, 0.05):
            t2 = {m: dict(v) for m, v in thr.items()}
            t2[mod]["box"] = float(b)
            f = evaluate(gts[mod], {k: strip(v) for k, v in build("val", t2)[mod].items()})["F1_TIoU"]
            if f > best[0]:
                best = (f, float(round(b, 2)))
        thr[mod]["box"] = best[1]
        print(f"[{mod}] box threshold {best[1]:.2f} (val F1_TIoU {best[0]:.4f})")

    final = build("val", thr)
    gt_all, pr_all = {}, {}
    for mod in ("EO", "IR"):
        print(f"\n== {mod} validation groups (models never saw these scenes)")
        print(format_report(evaluate(gts[mod], {k: strip(v) for k, v in final[mod].items()})))
        gt_all.update({f"{mod}/{k}": v for k, v in gts[mod].items()})
        pr_all.update({f"{mod}/{k}": strip(v) for k, v in final[mod].items()})
    print("\n== EO + IR pooled (how the official metric computes F1_TIoU)")
    print(format_report(evaluate(gt_all, pr_all)))
    save_json(thr, WORK / "thresholds2.json")
    print("wrote", WORK / "thresholds2.json", thr)


if __name__ == "__main__":
    main()
