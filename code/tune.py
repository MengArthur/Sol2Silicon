"""Pick per-class confidence thresholds on the validation groups and report the official-style score.

  python tune.py            # uses ~/solar/work/raw_{EO,IR}_val.json
Output: ~/solar/work/thresholds.json  {"EO": {...}, "IR": {...}}
"""
import numpy as np

from common import CLASSES, WORK, load_gt, load_json, save_json
from metric import evaluate, format_report
from postprocess import postprocess

GRID = [round(t, 2) for t in np.arange(0.05, 0.951, 0.05)]


def main():
    thresholds, gt_all, pred_all = {}, {}, {}
    for mod, labels in CLASSES.items():
        raw_p = WORK / f"raw_{mod}_val.json"
        if not raw_p.exists():
            print(f"skip {mod}: {raw_p} not found")
            continue
        raw = load_json(raw_p)
        gt = load_gt(mod, list(raw))
        thr = {}
        for c in labels:
            best = (-1, None)
            row = []
            for t in GRID:
                pred = {k: [d for d in v if d["label"] == c and d["conf"] >= t] for k, v in raw.items()}
                f = evaluate(gt, pred)[c]["F1"]
                row.append(f"{t:.2f}:{f:.3f}")
                if f > best[0]:
                    best = (f, t)
            thr[c] = float(best[1])
            print(f"[{mod}] {c:12s} best thr={best[1]:.2f}  F1={best[0]:.4f}")
            print("     ", "  ".join(row))
        thresholds[mod] = thr
        final = {k: postprocess(v, thr) for k, v in raw.items()}
        print(f"\n== {mod} val (thresholds + one-label-per-module)")
        print(format_report(evaluate(gt, final)))
        plain_p = WORK / f"raw_{mod}_val_norefine.json"
        if plain_p.exists():
            plain = {k: postprocess(v, thr) for k, v in load_json(plain_p).items()}
            print(f"   (same thresholds, detector boxes without mask refinement: "
                  f"F1_TIoU = {evaluate(gt, plain)['F1_TIoU']:.4f})")
        gt_all.update({f"{mod}/{k}": v for k, v in gt.items()})
        pred_all.update({f"{mod}/{k}": v for k, v in final.items()})

    if len(thresholds) == 2:
        print("\n== EO + IR pooled (how the official metric computes F1_TIoU)")
        print(format_report(evaluate(gt_all, pred_all)))
    save_json(thresholds, WORK / "thresholds.json")
    print("wrote", WORK / "thresholds.json", thresholds)


if __name__ == "__main__":
    main()
