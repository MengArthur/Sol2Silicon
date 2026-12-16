"""Collect one run's numbers into a JSON line: HLS latency/resources, cell area, global-route congestion."""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

name, kernel, directives, util, max_layer, seconds = sys.argv[1:7]
out = {"name": name, "kernel": kernel, "directives": directives, "util": float(util),
       "max_layer": max_layer, "seconds": int(seconds), "stage": Path("stage.txt").read_text().strip()}


def num(s):
    try:
        return float(s) if "." in s else int(s)
    except (TypeError, ValueError):
        return None


# HLS report
if Path("csynth.xml").exists():
    root = ET.parse("csynth.xml").getroot()
    lat = root.find("PerformanceEstimates/SummaryOfOverallLatency")
    if lat is not None:
        out["latency_best"] = num(lat.findtext("Best-caseLatency"))
        out["latency_worst"] = num(lat.findtext("Worst-caseLatency"))
        out["interval_min"] = num(lat.findtext("Interval-min"))
    res = root.find("AreaEstimates/Resources")
    if res is not None:
        out["hls_res"] = {c.tag: num(c.text) for c in res}

# Yosys
if Path("yosys_stat.txt").exists():
    t = Path("yosys_stat.txt").read_text()
    m = re.findall(r"Chip area for (?:top )?module.*?:\s*([\d.]+)", t)
    out["cell_area_um2"] = float(m[-1]) if m else None
    m = re.findall(r"^\s*(\d+)\s+[\d.E+-]*\s*cells\s*$|Number of cells:\s*(\d+)", t, re.M)
    cells = [int(a or b) for a, b in m]
    out["cells"] = max(cells) if cells else None

# OpenROAD
log = Path("openroad.log").read_text(errors="ignore") if Path("openroad.log").exists() else ""
m = re.search(r"Design area ([\d.]+) u\^2 ([\d.]+)% utilization", log)
if m:
    out["design_area_um2"], out["placed_util_pct"] = float(m.group(1)), float(m.group(2))
m = re.search(r"Total wirelength:\s*([\d.]+)", log)
out["gr_wirelength_um"] = float(m.group(1)) if m else None

layers = {}
block = log.split("Final congestion report")[-1] if "Final congestion report" in log else ""
for line in block.splitlines():
    m = re.match(r"\s*(metal\d+|Total)\s+(\d+)\s+(\d+)\s+([\d.]+)%\s+(\d+)\s*/\s*(\d+)\s*/\s*(\d+)", line)
    if m:
        layers[m.group(1)] = {"resource": int(m.group(2)), "demand": int(m.group(3)),
                              "usage_pct": float(m.group(4)), "max_h": int(m.group(5)),
                              "max_v": int(m.group(6)), "overflow": int(m.group(7))}
    if line.strip().startswith("Total") and m:
        break
out["gr_layers"] = layers
if "Total" in layers:
    out["gr_usage_pct"] = layers["Total"]["usage_pct"]
    out["gr_overflow"] = layers["Total"]["overflow"]
out["status"] = "ok" if "PNR_DONE" in log else out["stage"]
print(json.dumps(out))
