"""EO <-> IR alignment on the panel level, and the "one image vs both images" comparison.

Alignment: both cameras sit on one mount, so an IR point maps to EO by x' = s*x + tx, y' = s*y + ty. s and t are
fitted for every frame on the panel centres (code/xmodal.fit_rig); an IR panel and an EO panel are the same panel when
the mapped IR centre falls inside the EO panel.

Comparison examples: labelled frames, from <SOLAR_ROOT> training data or from demo/images (a synthetic pair, no model
involved). An optional system/align_scores.json (not in this repository, it holds results on private data) adds
out-of-scene model scores: {"stats": {"eo": {...}, "both": {...}, "cause": {...}, "panels", "cracks"},
"frames": {name: {"cracks": [{"eo": {"score", "found"}, "both": {"score", "found"}}]}}}. Without it the page shows the
labels, the alignment and the cause rule only.
"""
import json
from pathlib import Path

import cv2
import numpy as np

from common import TRAIN_ROOT, category
from xmodal import fit_rig

HERE = Path(__file__).resolve().parent
DEMO = HERE.parent / "demo" / "images"
_f = HERE / "align_scores.json"
SCORES = json.loads(_f.read_text(encoding="utf-8")) if _f.exists() and (TRAIN_ROOT / "EO" / "label").is_dir() else None


def _cent(polys):
    return np.array([np.mean(p, axis=0) for p in polys], float).reshape(-1, 2)


def align(eo, ir):
    """eo, ir: lists of panel polygons -> {scale, shift, residual_px, residual_pct, links {ir index: eo index}} or None"""
    if len(eo) < 3 or len(ir) < 3:
        return None
    fit = fit_rig(_cent(ir), _cent(eo))
    if fit is None:
        return None
    s, t, r = fit
    side = float(np.sqrt(np.median([cv2.contourArea(np.float32(p)) for p in eo])))
    if r > 0.2 * side:                                 # poor fit: say nothing rather than guess
        return None
    links = {}
    for i, c in enumerate(_cent(ir) * s + t):
        for k, p in enumerate(eo):
            if cv2.pointPolygonTest(np.float32(p), (float(c[0]), float(c[1])), False) >= 0:
                links[i] = k
                break
    return {"scale": round(float(s), 3), "shift": [round(float(v), 1) for v in t], "residual_px": round(float(r), 1),
            "residual_pct": round(100 * float(r) / side, 1), "links": links}


def link_modules(res):
    """Adds linked_module to the modules of an Inspector-format result (both directions). False = no reliable fit."""
    eo, ir = ([m for m in res["modules"] if m["modality"] == k] for k in ("EO", "IR"))
    a = align([m["polygon"] for m in eo], [m["polygon"] for m in ir])
    if a is None:
        return False
    for m in res["modules"]:
        m.pop("linked_module", None)
    for i, k in a["links"].items():
        ir[i]["linked_module"] = eo[k]["id"]
        eo[k].setdefault("linked_module", ir[i]["id"])
    res["alignment"] = {k: a[k] for k in ("scale", "shift", "residual_px", "residual_pct")} | {"linked": len(a["links"])}
    return True


def root():
    return TRAIN_ROOT if SCORES else DEMO


def names():
    if SCORES:
        return list(SCORES["frames"])
    return sorted(p.stem for p in (DEMO / "EO" / "label").glob("*.json") if (DEMO / "IR" / "label" / p.name).exists())


def image_path(mod, name):
    return root() / mod / "image" / f"{name}.jpg" if name in names() else None


def example(name):
    lab = {m: json.loads((root() / m / "label" / f"{name}.json").read_text(encoding="utf-8"))["shapes"] for m in ("EO", "IR")}
    out = {"frame": name, "EO": [], "IR": [], "stats": SCORES and SCORES["stats"], "decision": SCORES and SCORES["frames"][name]}
    for m, shapes in lab.items():
        for s in shapes:
            o = {"polygon": s["points"], "label": s["label"]}
            if s.get("reason"):
                o.update(reason=s["reason"], cause=category(s["label"], s["reason"]))
            out[m].append(o)
    a = align([o["polygon"] for o in out["EO"]], [o["polygon"] for o in out["IR"]])
    out["alignment"] = a
    # cause of a hotspot from the same panel in the visible image (the rule the system uses as evidence)
    for i, o in enumerate(out["IR"]):
        if o["label"] == "hotspot":
            k = a["links"].get(i) if a else None
            o["same_panel"] = k
            o["both_cause"] = None if k is None else ("H_panel_crack" if out["EO"][k]["label"] == "crack" else "H_microcrack")
    return out
