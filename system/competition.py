"""Competition-result mode: show the final AI CUP submission (public 0.8611104) frame by frame.

The final submission was produced by the batch pipeline of the team (not part of this repository), including
multi-view post-processing that needs the whole test set, so it cannot be recomputed for a single uploaded
frame. This module only reads that file and converts it to the Inspector output format.
"""
import json
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "code"))
from common import CAUSES, LABEL_MOD, category   # noqa: E402
from align import link_modules                   # noqa: E402

FINAL = Path(os.environ.get("SOLAR_FINAL_JSON", HERE.parent / "final" / "sub_v27rf_sr_col_crack1b_grey1b_c163_no173.json"))
SCORE = {"file": FINAL.name, "md5": "9325957c22a1dcde2714ea8b153752a2", "public_score": 0.8611104,
         "F1_TIoU": 0.80158, "F1_TEXT": 1.0, "crack": 0.88488, "hotspot": 0.58123, "solar_panel": 0.93863,
         "baseline": 0.6523, "public_rank": "103/363 (12/04)"}
CAUSE_TEXT = {"C_through": "破裂深及導電層", "C_surface": "表面局部破損", "C_impact": "外力衝擊",
              "H_panel_crack": "模組板破裂導致發熱", "H_microcrack": "內部隱裂或電性異常", "H_bypass": "旁路二極體或電池串異常"}
_SUB = {"data": None}


def submission():
    if _SUB["data"] is None:
        with open(FINAL, encoding="utf-8") as f:
            _SUB["data"] = json.load(f)
    return _SUB["data"]


def available():
    return FINAL.exists()


def frame(name):
    """Final-submission objects of one test frame in Inspector format (no probabilities: it is a submission)."""
    sub = submission()
    res = {"frame": name, "source": "competition", "modules": [], "summary": {}, "timing_ms": {},
           "note": "AI CUP 最終提交結果（批次流程，含多視角後處理）"}
    for mod in ("EO", "IR"):
        objs = sub.get(f"test/{mod}/image/{name}.jpg")
        if objs is None:
            continue
        n = Counter()
        for j, o in enumerate(objs):
            item = {"id": f"{mod}-{j}", "modality": mod, "polygon": o["points"], "label": o["label"]}
            n[o["label"]] += 1
            if o["label"] != "solar_panel" and o.get("reason"):
                c = category(o["label"], o["reason"])
                item.update(reason=o["reason"], cause=c, cause_text=CAUSE_TEXT.get(c, c))
            res["modules"].append(item)
        anomaly = "crack" if mod == "EO" else "hotspot"
        res["summary"][mod] = {"panels": len(objs), anomaly: n[anomaly]}
    link_modules(res)                              # which EO panel and IR panel are the same physical panel
    return res


def overview():
    sub = submission()
    labels, causes, frames = Counter(), Counter(), set()
    for key, objs in sub.items():
        frames.add(Path(key).stem)
        for o in objs:
            labels[o["label"]] += 1
            if o["label"] != "solar_panel" and o.get("reason"):
                causes[CAUSE_TEXT.get(category(o["label"], o["reason"]), "?")] += 1
    with_anomaly = sorted({Path(k).stem for k, objs in sub.items() if any(o["label"] != "solar_panel" for o in objs)})
    counts = {}                                   # frame -> [cracks, hotspots]
    for key, objs in sub.items():
        c = counts.setdefault(Path(key).stem, [0, 0])
        c[0] += sum(o["label"] == "crack" for o in objs)
        c[1] += sum(o["label"] == "hotspot" for o in objs)
    return {"score": SCORE, "frames": len(frames), "objects": dict(labels), "causes": dict(causes.most_common()),
            "frames_with_anomaly": with_anomaly, "counts": counts}


def anomalies():
    """Every crack / hotspot of the final submission: (frame, modality, index in that image, label, cause text, reason)."""
    out = []
    for key, objs in sorted(submission().items()):
        mod = "EO" if "/EO/" in key else "IR"
        for j, o in enumerate(objs):
            if o["label"] != "solar_panel":
                c = category(o["label"], o["reason"]) if o.get("reason") else None
                out.append((Path(key).stem, mod, j, o["label"], CAUSE_TEXT.get(c, c or ""), o.get("reason", "")))
    return out
