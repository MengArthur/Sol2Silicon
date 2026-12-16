"""Turn raw detections into final objects: per-class confidence threshold + one label per module."""
from metric import to_poly

ANOMALY_LABELS = ("crack", "hotspot")


def iou(a, b):
    i = a.intersection(b).area
    u = a.area + b.area - i
    return i / u if u > 0 else 0.0


def postprocess(dets, thr, conflict_iou=0.5):
    """dets: [{label, conf, points}] sorted by conf; thr: {label: threshold}.
    A module gets one label only: a kept anomaly removes solar_panel boxes that overlap it (IoU > conflict_iou)."""
    kept = [d for d in dets if d["conf"] >= thr.get(d["label"], 1.01)]
    anomalies = [to_poly(d["points"]) for d in kept if d["label"] in ANOMALY_LABELS]
    out = []
    for d in kept:
        if d["label"] == "solar_panel" and anomalies:
            p = to_poly(d["points"])
            if any(iou(p, a) > conflict_iou for a in anomalies):
                continue
        out.append({"label": d["label"], "points": d["points"]})
    return out
