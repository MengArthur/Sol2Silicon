"""Anomaly scorer = hand-made relative features (+ the CNN probability), judged by leave-one-scene-out.

  python fuse.py --mod IR --eval-only    # report only
  python fuse.py --mod IR                # report + write cls_IR_val.json / cls_IR_test.json + IR threshold
  python fuse.py --mod EO                # same for EO (features from features_eo.py)

Candidates, compared on exactly the same modules (the crops the CNN was trained on, weighted so that they
stand for all modules); every module is scored by a model that never saw its scene (leave one group out):
  cnn        the existing ConvNeXt/DINOv2 ensemble (out-of-fold probability)
  cnn_lr     the CNN probability recalibrated (sanity check)
  features   gradient boosting on the hand-made features only
  fusion     gradient boosting on features + CNN probability
  fusion_lr  logistic regression on the scene-relative features + CNN probability (smoother scores)
The best POOLED average precision wins (one threshold is used for all scenes).
If a CNN variant wins nothing is written. Outputs keep the predict_cls.py format; the CNN versions of
overwritten files are kept once as *_cnn.json.
"""
import argparse
import shutil

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from common import ANOMALY, TRAIN_ROOT, WORK, load_json, save_json
from train_cls import w_ap, w_best_f1

ANOM_GROUPS = {"IR": ["G01", "G02", "G03", "G04"], "EO": ["G01", "G04", "G07"]}
SCENE_DESCRIPTORS = {"is_colour", "log_area", "aspect", "log_n_mod", "img_std"}   # not used by fusion_lr


def gbm():
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
                                          min_samples_leaf=40, l2_regularization=1.0, random_state=0)


class ScaledLR:
    """Logistic regression on standardized, signed-log features (smoother, more scene-stable scores than trees)."""

    def __init__(self, C=0.1):
        self.lr = LogisticRegression(C=C, max_iter=3000)

    @staticmethod
    def _t(F):
        return np.sign(F) * np.log1p(np.abs(F))

    def _z(self, F):
        Z = self._t(F)
        Z = np.where(np.isnan(Z), self.med, Z)
        return (Z - self.mu) / self.sd

    def fit(self, F, y, sample_weight=None):
        Z = self._t(F)
        self.med = np.nanmedian(Z, 0)
        self.med = np.where(np.isnan(self.med), 0, self.med)
        Z = np.where(np.isnan(Z), self.med, Z)
        self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-6
        self.lr.fit((Z - self.mu) / self.sd, y, sample_weight=sample_weight)
        return self

    def predict_proba(self, F):
        return self.lr.predict_proba(self._z(F))


def logit(p):
    p = np.clip(np.asarray(p, np.float64), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def crop_rows(mod, normals=12):
    """Rebuild which (image, shape index) each training crop came from (same RNG walk as make_crops.py)."""
    rng = np.random.RandomState(0)
    out = []
    for lab in sorted((TRAIN_ROOT / mod / "label").glob("*.json")):
        if not (TRAIN_ROOT / mod / "image" / (lab.stem + ".jpg")).exists():
            continue
        sh = load_json(lab)["shapes"]
        an = [i for i, s in enumerate(sh) if s["label"] == ANOMALY[mod]]
        no = [i for i, s in enumerate(sh) if s["label"] == "solar_panel"]
        keep = [no[i] for i in rng.permutation(len(no))[:normals]]
        out += [(lab.stem, i) for i in an + keep]
    return out


def cnn_oof(mod):
    ps = [np.array([np.nan if v is None else v for v in load_json(f)["p"]], np.float64)
          for f in sorted((WORK / "cls").glob(f"oof_{mod}_*.json"))]
    return np.nanmean(np.stack(ps), 0) if ps else None


def bypass_model(X, y, cz, names):
    """IR: P(bypass | hotspot) from the strip features only (the shape of a bypass-diode fault)."""
    cols = [names.index(c) for c in ("strip_own", "strip_sib", "strip_own_min")]
    m = y == 1
    lr = LogisticRegression(C=0.3, max_iter=1000).fit(X[m][:, cols], (cz[m] == 2).astype(int))
    return lambda Z: lr.predict_proba(Z[:, cols])[:, 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["EO", "IR"], required=True)
    ap.add_argument("--eval-only", action="store_true")
    ap.add_argument("--use", choices=["auto", "cnn", "cnn_lr", "features", "fusion", "fusion_lr"], default="auto")
    ap.add_argument("--recall-bias", type=float, default=1.0, help="multiply the chosen threshold by this")
    args = ap.parse_args()
    mod = args.mod

    d = np.load(WORK / f"feat_{mod}_train.npz", allow_pickle=True)
    Xall, yall, czall, gall = d["X"], d["y"].astype(int), d["cause"], d["group"]
    names = list(d["names"])
    key = {(str(a), int(b)): i for i, (a, b) in enumerate(zip(d["image"], d["sidx"]))}

    meta = load_json(WORK / f"crops_{mod}.json")
    rows = crop_rows(mod)
    pc = cnn_oof(mod)
    aligned = len(rows) == len(meta) and all(r[0] == m["image"] for r, m in zip(rows, meta)) and \
        all((r[0], r[1]) in key for r in rows)
    if not aligned or pc is None:
        print("!! CNN out-of-fold predictions not usable here (missing or crops do not line up) - features only")
        rows = [(str(a), int(b)) for a, b in zip(d["image"], d["sidx"])]
        w, pc = np.ones(len(rows)), None
    else:
        w = np.array([m["w"] for m in meta])
    ii = np.array([key[r] for r in rows])
    X, y, grp = Xall[ii], yall[ii], gall[ii]
    have = ~np.isnan(pc) if pc is not None else np.ones(len(y), bool)
    print(f"[{mod}] evaluation modules: {len(y)} ({int(y.sum())} anomalies), standing for {w.sum():.0f} modules")

    rel = [i for i, c in enumerate(names) if c not in SCENE_DESCRIPTORS]
    cands = {"features": (X, gbm)}
    if pc is not None:
        cands["fusion"] = (np.column_stack([X, logit(pc)]), gbm)
        cands["fusion_lr"] = (np.column_stack([X[:, rel], logit(pc)]), ScaledLR)
        cands["cnn_lr"] = (logit(pc)[:, None], ScaledLR)

    def fit(nm, tr):
        F, make = cands[nm]
        return make().fit(F[tr], y[tr], sample_weight=w[tr])

    oof = {}
    for nm, (F, _) in cands.items():
        o = np.zeros(len(y))
        for g in np.unique(grp):
            te = grp == g
            if (~te & have).sum() and y[~te & have].sum():
                o[te] = fit(nm, ~te & have).predict_proba(F[te])[:, 1]
        oof[nm] = o
    if pc is not None:
        oof["cnn"] = pc

    print("\nAP per scene (each scene scored by a model that never saw it), weighted")
    print("   " + " " * 9 + "".join(f"{nm:>11s}" for nm in oof))
    for g in ANOM_GROUPS[mod]:
        m = (grp == g) & have
        if y[m].sum():
            print(f"   {g} ({int(y[m].sum()):3d})" + "".join(f"{w_ap(o[m], y[m], w[m]):11.3f}" for o in oof.values()))
    res = {}
    for nm, o in oof.items():
        f, t, pr, rc = w_best_f1(o[have], y[have], w[have])
        res[nm] = (w_ap(o[have], y[have], w[have]), f, t, pr, rc)
        print(f"   pooled {nm:9s}: AP {res[nm][0]:.3f}  best F1 {f:.3f} (P {pr:.2f} R {rc:.2f}) at {t:.4f}")
    use = max(res, key=lambda k: res[k][0]) if args.use == "auto" else args.use
    print(f"-> using: {use}")
    if args.eval_only:
        return
    if use in ("cnn", "cnn_lr"):
        print("The CNN alone is best: keep the existing cls_%s_*.json, nothing written." % mod)
        return
    t = res[use][2] * args.recall_bias

    pb_fn = bypass_model(Xall, yall, czall, names) if mod == "IR" else None
    vg = load_json(WORK / "splits.json")["val_groups"]
    models = {"test": fit(use, have), "val": fit(use, have & ~np.isin(grp, vg))}
    for split in ("val", "test"):
        fp = WORK / f"feat_{mod}_{split}.npz"
        if not fp.exists():
            print(f"skip {split}: {fp} missing (run features_{mod.lower()}.py --split {split})")
            continue
        e = np.load(fp, allow_pickle=True)
        Z, img, idx = e["X"], e["image"], e["idx"]
        src = WORK / f"cls_{mod}_{split}_cnn.json"
        if not src.exists():
            shutil.copy(WORK / f"cls_{mod}_{split}.json", src)
        cnn = load_json(src)
        cnn_rows = [cnn[str(n)][int(j)] for n, j in zip(img, idx)]
        if use.startswith("fusion"):
            Z = np.column_stack([Z if use == "fusion" else Z[:, rel], logit([r[0] for r in cnn_rows])])
        p = models[split].predict_proba(Z)[:, 1] if len(Z) else np.zeros(0)
        if mod == "IR":                    # bypass from the strip shape; panel-crack vs micro-crack decided by EO later
            pb = pb_fn(e["X"]) if len(Z) else np.zeros(0)
            causes = [[(1 - b) / 2, (1 - b) / 2, b] for b in pb]
        else:                              # EO: keep the CNN's root-cause probabilities
            causes = [r[1:] for r in cnn_rows]
        raw = load_json(WORK / f"raw_{mod}_{split}.json")
        cls = {n: [None] * len(v) for n, v in raw.items()}
        for n, j, a, c in zip(img, idx, p, causes):
            cls[str(n)][int(j)] = [round(float(a), 5)] + [round(float(v), 4) for v in c]
        save_json(cls, WORK / f"cls_{mod}_{split}.json")
        print(f"{split}: {len(p)} modules, {int((p >= t).sum())} above threshold {t:.4f} -> cls_{mod}_{split}.json")

    thr_p = WORK / "thresholds2.json"
    if not (WORK / "thresholds2_cnn.json").exists():
        shutil.copy(thr_p, WORK / "thresholds2_cnn.json")
    thr = load_json(thr_p)
    thr[mod]["anom"] = round(float(t), 4)
    save_json(thr, thr_p)
    print("wrote", thr_p, thr)

    try:                                                        # end-to-end, official metric, validation scenes
        from assemble import build, strip
        from common import load_gt
        from metric import evaluate, format_report
        r = build("val", thr)[mod]
        print(f"\n== {mod} validation scenes {vg}, official localization metric")
        print(format_report(evaluate(load_gt(mod, list(r)), {k: strip(v) for k, v in r.items()})))
    except FileNotFoundError as ex:
        print("(end-to-end check skipped:", ex, ")")


if __name__ == "__main__":
    main()
