"""Shared paths and helpers for the solar-panel defect pipeline."""
import json
import os
from pathlib import Path

ROOT = Path(os.environ.get("SOLAR_ROOT", "~/solar")).expanduser()
DATA = ROOT / "data"
TRAIN_ROOT = DATA / "9_16_train_set" / "train"
TEST_ROOT = DATA / "9_30_test_set" / "test"
KIT = DATA / "author-kit_1012"
GROUPS_CSV = DATA / "SolarDefectDataset_supplement" / "train_groups.csv"
YOLO = ROOT / "yolo"
RUNS = ROOT / "runs"
WORK = ROOT / "work"          # raw predictions, thresholds, reasons
SUBS = ROOT / "submissions"

# per-modality class lists (index = YOLO class id)
CLASSES = {"EO": ["solar_panel", "crack"], "IR": ["solar_panel", "hotspot"]}
ANOMALY = {"EO": "crack", "IR": "hotspot"}


def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(obj, p):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, allow_nan=False)


def load_gt(mod, names):
    """Ground truth for training images: {name: [{'label','points'}, ...]} (train/<mod>/label/*.json)."""
    out = {}
    for n in names:
        d = load_json(TRAIN_ROOT / mod / "label" / (Path(n).stem + ".json"))
        out[n] = [{"label": s["label"], "points": s["points"]} for s in d["shapes"]]
    return out


# ---- root-cause categories (keyword approximation of the hidden ones) -------------------------
CAUSES = {"EO": ["C_through", "C_surface", "C_impact"],
          "IR": ["H_panel_crack", "H_microcrack", "H_bypass"]}
LABEL_MOD = {"crack": "EO", "hotspot": "IR"}


def category(label, reason):
    import re
    if label == "hotspot":
        if "二極體" in reason or "旁路" in reason:
            return "H_bypass"                       # strip-shaped heating: bypass diode / cell string
        if re.search("模組板|破裂|破損|龜裂|碎裂|裂損", reason):
            return "H_panel_crack"                  # visible breakage of the panel
        return "H_microcrack"                       # hidden micro-crack / electrical anomaly
    if re.search("衝擊|撞擊|外力|外物", reason):
        return "C_impact"
    if re.search("導電|電流|電性|導通|不僅止於表面|並非單純表層", reason):
        return "C_through"                          # breakage reaching the conductive layer
    return "C_surface"                              # local surface damage


def load_groups():
    import csv
    with open(GROUPS_CSV, encoding="utf-8") as f:
        return {r["frame_id"]: r["group"] for r in csv.DictReader(f)}


# group-wise folds for the module classifier (every fold's validation part contains anomalies)
FOLDS = {"EO": [["G01", "G03", "G05", "G09"], ["G04", "G06", "G10"], ["G07", "G02", "G08", "G11", "G12"]],
         "IR": [["G02", "G05", "G09", "G12"], ["G03", "G01", "G06", "G10"], ["G04", "G07", "G08", "G11"]]}
