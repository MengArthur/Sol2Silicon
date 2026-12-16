"""RouteVision on one accelerator layout: predicted congestion map, hot patches, and the C lines behind them.

  $RV_PY congestion.py <run_dir> <kernel.cpp>
Reads <run_dir>/sample.npz (from run_accel.sh). Writes <run_dir>/congestion.json (+ congestion.png).
The true map from global routing is in the same file, so prediction and reality are reported side by side.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

HOT = 0.6      # a 32x32 patch whose mean routing utilisation is >= 0.6 counts as a hot spot


def patches(m):
    return m.astype(np.float32).reshape(8, 32, 8, 32).mean(axis=(1, 3))


def main():
    run, src = Path(sys.argv[1]), Path(sys.argv[2])
    train = Path(os.environ.get("PHYSHLS_TRAIN", "/tmp/physhls/train"))
    ckpt = Path(os.environ.get("RV_CKPT", train / "physhls" / "train" / "out"))
    local = train / "physhls" / "local"
    sys.path.insert(0, str(local))
    from attribute import predict                      # the PhysHLS U-Net wrapper

    s = np.load(run / "sample.npz")
    sample = {"X": s["X"].astype(np.float32), "params": s["params"].astype(np.float32)}
    pred = np.asarray(predict(sample, ckpt)).reshape(256, 256)
    true = s["label"].astype(np.float32)
    pp, tp = patches(pred), patches(true)
    out = {
        "pred_hot_patches": int((pp >= HOT).sum()), "true_hot_patches": int((tp >= HOT).sum()),
        "pred_mean_util": float(pred.mean()), "true_mean_util": float(true.mean()),
        "pred_max_patch": float(pp.max()), "true_max_patch": float(tp.max()),
        "pearson": float(np.corrcoef(pred.ravel(), true.ravel())[0, 1]),
        "pred_patches": np.round(pp, 3).tolist(), "true_patches": np.round(tp, 3).tolist(),
    }

    # trace the predicted hot spots back to C source lines (skipped when there is nothing hot)
    out["attribution"] = []
    if out["pred_hot_patches"]:
        r = subprocess.run([sys.executable, str(local / "attribute.py"), str(run), str(src), "--model", str(ckpt)],
                           capture_output=True, text=True)
        (run / "attribution.log").write_text(r.stdout + r.stderr)
        att = run / "attribution.json"
        if att.exists():
            out["attribution"] = json.loads(att.read_text())
        else:
            out["attribution_error"] = (r.stderr or r.stdout)[-400:]

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(8, 4))
        for a, m, t in ((ax[0], pred, "RouteVision prediction"), (ax[1], true, "global route (truth)")):
            im = a.imshow(m, cmap="inferno", vmin=0, vmax=1.2)
            a.set_title(t)
            a.axis("off")
        fig.colorbar(im, ax=ax, fraction=0.03)
        fig.savefig(run / "congestion.png", dpi=110, bbox_inches="tight")
        plt.close(fig)
    except Exception as e:                              # the picture is optional
        out["plot_error"] = str(e)

    (run / "congestion.json").write_text(json.dumps(out))
    print(json.dumps({k: v for k, v in out.items() if "patches" not in k or "hot" in k})[:600])


if __name__ == "__main__":
    main()
