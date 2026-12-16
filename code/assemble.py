"""Combine detector boxes, classifier probabilities and cross-modal evidence into final objects."""
import numpy as np

from common import ANOMALY, WORK, load_json

EVIDENCE = 3.0      # how strongly the other modality shifts the root-cause probabilities


def choose_reason(tab, p):
    """Sentence with the highest expected BERTScore under root-cause probabilities p."""
    S = np.asarray(tab["S"])
    return tab["sentences"][int((S * np.asarray(p)[None]).sum(1).argmax())]


def poly_area(points):
    p = np.asarray(points, np.float64)
    if len(p) == 2:
        return float(abs((p[1, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])))
    x, y = p[:, 0], p[:, 1]
    return float(abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2)


def build(split, thr, table=None, image_anom=None):
    """-> {mod: {image: [ {label, points, (reason), (cause_p)} ]}} for split 'val' or 'test'.
    thr = {mod: {"box": detector confidence threshold, "anom": classifier threshold,
                 optional "min_area": smallest module area (px) that may be called anomalous}}
    image_anom = {mod: {image: anomaly threshold}} overrides "anom" for single images."""
    out = {}
    for mod in ("EO", "IR"):
        raw = load_json(WORK / f"raw_{mod}_{split}.json")
        cls = load_json(WORK / f"cls_{mod}_{split}.json")
        min_area = thr[mod].get("min_area", 0)
        cap = thr[mod].get("cap", 0)
        res = {}
        for name, dets in raw.items():
            objs = []
            t_anom = (image_anom or {}).get(mod, {}).get(name, thr[mod]["anom"])
            for d, pr in zip(dets, cls[name]):
                if d["conf"] < thr[mod]["box"]:
                    continue
                if pr[0] >= t_anom and (not min_area or poly_area(d["points"]) >= min_area):
                    objs.append({"label": ANOMALY[mod], "points": d["points"], "cause_p": pr[1:], "p": pr[0]})
                else:
                    objs.append({"label": "solar_panel", "points": d["points"]})
            if cap:
                # in the training set no image has more than 2 defective modules: keep the `cap` most likely
                # anomalies of an image, the rest become normal modules
                an = sorted((o for o in objs if "p" in o), key=lambda o: -o["p"])
                for o in an[cap:]:
                    o["label"] = "solar_panel"
                    del o["cause_p"]
            for o in objs:
                o.pop("p", None)
            res[name] = objs
        out[mod] = res

    # cross-modal evidence: the EO / IR image taken at the same moment
    for mod, other in (("EO", "IR"), ("IR", "EO")):
        for name, objs in out[mod].items():
            seen = any(o["label"] == ANOMALY[other] for o in out[other].get(name, []))
            for o in objs:
                if "cause_p" not in o:
                    continue
                p = np.asarray(o["cause_p"], float) + 1e-4
                # index 0 = "breakage reaches the conductive layer" (EO) / "heating caused by a broken panel" (IR):
                # in the training data these two almost always occur together in one frame
                p[0] *= EVIDENCE if seen else 1 / EVIDENCE
                o["cause_p"] = (p / p.sum()).round(4).tolist()
                if table is not None:
                    o["reason"] = choose_reason(table[o["label"]], o["cause_p"])
    return out


def strip(objs):
    return [{k: v for k, v in o.items() if k in ("label", "points", "reason")} for o in objs]
