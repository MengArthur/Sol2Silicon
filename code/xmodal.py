"""Cross-modal evidence and root-cause protection (no test labels).

EO<->IR rig: the two cameras sit on one mount, so an IR point maps to EO by x' = s*x + tx, y' = s*y + ty.
On the training labels s clusters at ~1.88-1.98 (IR 640x512, EO 1920x1080) and the offset varies between flights, so
the transform is fitted per frame on the detected module centres (scale sweep + nearest-neighbour refinement).
Partner = the EO module that contains the mapped centre of an IR module.

cross(): p' = sigmoid(logit p + beta * max(0, logit p_partner))  - only a confident partner raises a module.
protect(): every training root-cause category keeps at least k predictions (ranked by p_anomaly * p_cause), so a
           category the thresholds left empty still gets matched (an unmatched category sets the text score to 0).
"""
import numpy as np
import cv2

from assemble import choose_reason, poly_area
from common import CAUSES, LABEL_MOD


def _cent(d):
    return np.asarray(d["points"], np.float32).mean(0)


def fit_rig(ci, ce, scales=np.arange(1.75, 2.46, 0.01)):
    """IR centres ci (n,2), EO centres ce (m,2) -> (s, t, median residual px) or None"""
    if len(ci) < 3 or len(ce) < 3:
        return None
    best = None
    for s in scales:
        p = ci * s
        t = np.median(ce, 0) - np.median(p, 0)
        for _ in range(6):
            d = np.linalg.norm((p + t)[:, None] - ce[None], axis=2)
            t = np.median(ce[d.argmin(1)] - p, 0)
        r = float(np.median(np.linalg.norm((p + t)[:, None] - ce[None], axis=2).min(1)))
        if best is None or r < best[2]:
            best = (float(s), t, r)
    return best


def partners(raw_eo, raw_ir, conf=0.5):
    """-> {(name, ir_index): eo_index} and the reverse, for frames where the rig fit is good"""
    ir2eo, eo2ir, n_ok = {}, {}, 0
    for name, di in raw_ir.items():
        de = raw_eo.get(name, [])
        ii = [j for j, d in enumerate(di) if d["conf"] >= conf]
        ee = [j for j, d in enumerate(de) if d["conf"] >= conf]
        if len(ii) < 3 or len(ee) < 3:
            continue
        ce = np.array([_cent(de[j]) for j in ee])
        fit = fit_rig(np.array([_cent(di[j]) for j in ii]), ce)
        if fit is None:
            continue
        s, t, r = fit
        side = np.sqrt(np.median([poly_area(de[j]["points"]) for j in ee]))
        if r > 0.2 * side:                                       # poor fit -> no cross-modal evidence for this frame
            continue
        n_ok += 1
        polys = {j: np.asarray(de[j]["points"], np.float32) for j in ee}
        for j in ii:
            c = _cent(di[j]) * s + t
            for k, q in polys.items():
                if cv2.pointPolygonTest(q, (float(c[0]), float(c[1])), False) >= 0:
                    ir2eo[(name, j)] = k
                    eo2ir[(name, k)] = j
                    break
    return ir2eo, eo2ir, n_ok


def cross(cls_eo, cls_ir, ir2eo, eo2ir, beta_eo, beta_ir):
    """new score dicts (copies) with cross-modal evidence added"""
    lg = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
    sg = lambda z: 1 / (1 + np.exp(-z))
    out_eo = {n: [list(v) if v is not None else None for v in vs] for n, vs in cls_eo.items()}
    out_ir = {n: [list(v) if v is not None else None for v in vs] for n, vs in cls_ir.items()}
    if beta_eo:
        for (n, k), j in eo2ir.items():
            if out_eo[n][k] is not None and cls_ir[n][j] is not None:
                out_eo[n][k][0] = float(sg(lg(cls_eo[n][k][0]) + beta_eo * max(0.0, lg(cls_ir[n][j][0]))))
    if beta_ir:
        for (n, j), k in ir2eo.items():
            if out_ir[n][j] is not None and cls_eo[n][k] is not None:
                out_ir[n][j][0] = float(sg(lg(cls_ir[n][j][0]) + beta_ir * max(0.0, lg(cls_eo[n][k][0]))))
    return out_eo, out_ir


def protect(res, raw, cls, thr, table, k=3):
    """res = assemble.build output (objects still carry cause_p). Adds anomalies until every root-cause category of
    each modality has at least k predicted (argmax) members. Returns number of added objects."""
    added = 0
    for mod, lab in (("EO", "crack"), ("IR", "hotspot")):
        cats = CAUSES[LABEL_MOD[lab]]
        count = np.zeros(len(cats), int)
        for objs in res[mod].values():
            for o in objs:
                if o["label"] == lab and "cause_p" in o:
                    count[int(np.argmax(o["cause_p"]))] += 1
        cand = []
        for name, dets in raw[mod].items():
            for d, pr in zip(dets, cls[mod][name]):
                if pr is None or d["conf"] < thr[mod]["box"]:
                    continue
                if mod == "EO" and thr["EO"].get("min_area") and poly_area(d["points"]) < thr["EO"]["min_area"]:
                    continue
                cand.append((name, d["points"], pr[0], np.asarray(pr[1:], float)))
        for c in range(len(cats)):
            need = k - count[c]
            if need <= 0:
                continue
            ranked = sorted(cand, key=lambda x: -x[2] * x[3][c] / max(x[3].sum(), 1e-9))
            for name, pts, p, cp in ranked:
                if need <= 0:
                    break
                for o in res[mod].get(name, []):
                    if o["label"] == "solar_panel" and o["points"] == pts:
                        q = np.full(len(cats), 0.1)
                        q[c] = 0.8
                        o.update(label=lab, cause_p=q.round(3).tolist(), reason=choose_reason(table[lab], q))
                        need -= 1
                        added += 1
                        break
    return added
