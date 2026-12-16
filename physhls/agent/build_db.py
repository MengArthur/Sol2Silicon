"""Build the agent's design-space database from finished flow runs.

For every (kernel, pragma set, utilisation) that went through Vitis HLS -> Yosys -> OpenROAD:
  HLS report (latency, interval, DSP/FF/LUT/BRAM), Yosys cell count/area, true global-route congestion,
  RouteVision's predicted congestion and, when the run has trace_index.json, the traced C locations.

Which RouteVision model predicts a layout (so that the agent never sees an in-sample prediction when possible):
  kernel in the training set + fold model exists  -> the leave-one-kernel-out model that never saw this kernel
  kernel in the training set, no fold model       -> final model (IN-SAMPLE; marked, only for development)
  new kernel                                      -> final model (it never saw this kernel)

    python physhls/agent/build_db.py            (run from the repository root, CPU is fine: ~0.4 s per layout)
Output: physhls/agent/db/designs.json, db/maps.npz (64x64 predicted / true maps for the web viewer)
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (DB, DIRECTIVES, HOT, KERNELS, MAX_HOT, NEAR, PHYSHLS, PROJECT, RUNS, TRAIN_KERNELS,  # noqa: E402
                    load_json, patches, save_json)
from trace import trace                                                                          # noqa: E402

LISTS = [PHYSHLS / "configs" / "dataset.txt", PHYSHLS / "configs" / "unseen.txt"]


class Predictor:
    def __init__(self, out_dir):
        import torch
        sys.path.insert(0, str(PROJECT))
        from routevision.dataset import Normalizer
        from routevision.models import UNet
        self.torch, self.Normalizer, self.UNet = torch, Normalizer, UNet
        self.out = Path(out_dir)
        self.cache = {}
        fp = PHYSHLS / "train" / "out_folds" / "fold_preds.npz"          # from train/folds.py (server)
        self.fold = np.load(fp) if fp.exists() else None

    def held_out(self, kernel, name):
        """Seed-ensemble prediction from train/folds.py: (mean map, tag, std map) or None."""
        if self.fold is None or name not in self.fold.files:
            return None
        std = self.fold[name + "__std"].astype(np.float32) if name + "__std" in self.fold.files else None
        tag = f"leave-{kernel}-out ensemble" if kernel in TRAIN_KERNELS else "all-kernel ensemble (kernel never seen)"
        return np.clip(self.fold[name].astype(np.float32), 0, None), tag, std

    def model_for(self, kernel):
        fold = self.out / "folds" / kernel
        if kernel in TRAIN_KERNELS and (fold / "physhls_unet.pt").exists():
            return fold, f"leave-{kernel}-out"
        if kernel in TRAIN_KERNELS:
            return self.out, "final (in-sample)"
        return self.out, "final (kernel never seen)"

    def __call__(self, kernel, X, params):
        d, tag = self.model_for(kernel)
        if d not in self.cache:
            m = self.UNet(use_params=True, pretrained=False)
            m.load_state_dict(self.torch.load(d / "physhls_unet.pt", map_location="cpu"))
            self.cache[d] = (m.eval(), self.Normalizer.from_json(d / "physhls_norm.json"))
        m, norm = self.cache[d]
        x = self.torch.from_numpy(norm.x(X[None].astype(np.float32)))
        p = self.torch.from_numpy(norm.p(params[None].astype(np.float32)))
        with self.torch.no_grad():
            return np.clip(m(x, p)[0].numpy(), 0, None), tag, None


def read_list():
    rows = []
    for f in LISTS:
        if not f.exists():
            continue
        for line in f.read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                name, kernel, directives, util, *_ = line.split()
                rows.append((name, kernel, directives, float(util)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(PHYSHLS / "train" / "out"))
    a = ap.parse_args()
    pred = Predictor(a.model)
    kernels, maps = {}, {}
    missing = []
    for name, kernel, dfile, util in read_list():
        run = RUNS / name
        if not (run / "summary.json").exists() or not (run / "sample.npz").exists():
            missing.append(name)
            continue
        s = load_json(run / "summary.json")
        if s.get("status") != "ok":
            missing.append(name)
            continue
        z = np.load(run / "sample.npz")
        true_map = z["label"].astype(np.float32)
        pmap, model_tag, pstd = pred.held_out(kernel, name) or pred(kernel, z["X"], z["params"])
        tp, pp = patches(true_map), patches(pmap)
        # confidence gate: a patch is "uncertain" when the seeds disagree enough that it could fall on either
        # side of the hotspot threshold
        unc = None
        if pstd is not None:
            ps = patches(pstd)
            unc = {"uncertain_patches": int((np.abs(pp - HOT) < np.maximum(0.03, 1.5 * ps)).sum()),
                   "max_patch_std": round(float(ps.max()), 3), "mean_patch_std": round(float(ps.mean()), 3)}
        tag = dfile.replace(f"ds_{kernel}_", "").replace(".tcl", "")
        directives = [l for l in (DIRECTIVES / dfile).read_text().splitlines() if l.strip()]
        res = s.get("hls_res", {})
        d = {
            "id": f"{tag}@{round(util * 100)}", "run": name, "pragma": tag, "util": util,
            "directives": directives,
            "hls": {"latency": s.get("latency_best"), "interval": s.get("interval_min"),
                    "DSP": res.get("DSP"), "FF": res.get("FF"), "LUT": res.get("LUT"), "BRAM": res.get("BRAM_18K")},
            "cells": s.get("cells"), "area_um2": s.get("design_area_um2") or s.get("cell_area_um2"),
            "flow_seconds": s.get("seconds"),
            "true": {"hot": int((tp >= HOT).sum()), "max": round(float(tp.max()), 3), "overflow": int(s.get("gr_overflow") or 0),
                     "usage_pct": s.get("gr_usage_pct"), "patches": np.round(tp, 3).tolist()},
            "pred": {"hot": int((pp >= HOT).sum()), "near": int(((pp >= NEAR) & (pp < HOT)).sum()),
                     "max": round(float(pp.max()), 3), "patches": np.round(pp, 3).tolist(), "model": model_tag,
                     "pearson": round(float(np.corrcoef(pmap.ravel(), true_map.ravel())[0, 1]), 3),
                     **({"uncertainty": unc} if unc else {})},
        }
        if (run / "trace_index.json").exists():
            idx = load_json(run / "trace_index.json")
            d["trace"] = {"pred": trace(idx, pp), "true": trace(idx, tp)}
        kernels.setdefault(kernel, []).append(d)
        maps[f"{kernel}/{d['id']}/pred"] = pmap.reshape(64, 4, 64, 4).mean(axis=(1, 3)).astype(np.float16)
        maps[f"{kernel}/{d['id']}/true"] = true_map.reshape(64, 4, 64, 4).mean(axis=(1, 3)).astype(np.float16)
        print(f"{kernel:8s} {d['id']:18s} lat {d['hls']['latency']:>6} cells {d['cells']:>6}  "
              f"true hot {d['true']['hot']:2d} ovf {d['true']['overflow']:>5}  pred hot {d['pred']['hot']:2d}  "
              f"r {d['pred']['pearson']:.2f}  [{model_tag}]{'  traced' if 'trace' in d else ''}", flush=True)

    db = {"rule": {"hot_threshold": HOT, "max_hot": MAX_HOT}, "kernels": {}}
    for k, ds in kernels.items():
        src = (KERNELS / f"{k}.cpp").read_text()
        th, ph = np.array([d["true"]["hot"] for d in ds]), np.array([d["pred"]["hot"] for d in ds])
        tr, pr = [d["true"]["hot"] <= MAX_HOT for d in ds], [d["pred"]["hot"] <= MAX_HOT for d in ds]
        db["kernels"][k] = {
            "source": src, "seen_in_training": k in TRAIN_KERNELS, "model": ds[0]["pred"]["model"],
            "designs": sorted(ds, key=lambda d: (d["pragma"], d["util"])),
            "prediction_quality": {
                "layouts": len(ds), "mean_pixel_pearson": round(float(np.mean([d["pred"]["pearson"] for d in ds])), 3),
                "hot_count_corr": round(float(np.corrcoef(th, ph)[0, 1]), 3) if th.std() and ph.std() else None,
                "routable_agreement": round(float(np.mean(np.array(tr) == np.array(pr))), 3),
                "traced": sum("trace" in d for d in ds)},
        }
    save_json(db, DB / "designs.json")
    np.savez_compressed(DB / "maps.npz", **maps)
    print(f"\n{sum(len(v) for v in kernels.values())} designs in {len(kernels)} kernels -> {DB / 'designs.json'}")
    for k, v in db["kernels"].items():
        print(f"  {k:8s} {v['model']:28s} {v['prediction_quality']}")
    if missing:
        print(f"skipped {len(missing)} list entries without a finished run: {missing[:8]}{' ...' if len(missing) > 8 else ''}")


if __name__ == "__main__":
    main()
