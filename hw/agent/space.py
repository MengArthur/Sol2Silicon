"""The accelerator's design space: which HLS knobs exist, how a configuration becomes a directive file,
and a quick analytic model used for dry runs (no EDA tools needed)."""
import hashlib
import json
import math

UNROLL = {"conv1_k": [1, 3, 9], "conv2_k": [1, 3, 9], "conv2_ic": [1, 2, 4], "fc_col": [1, 2]}
PIPELINE = ["none", "inner", "pixel"]      # inner: pipeline the multiply-accumulate loops; pixel: one output pixel per stage
PARTITION = [1, 2, 4]                       # cyclic partition factor of the feature maps along the channel axis
UTIL = [0.6, 0.7, 0.8]
BASE = {"unroll": {k: 1 for k in UNROLL}, "pipeline": "none", "partition": 1, "util": 0.7}

DESCRIPTION = {
    "kernel": "edgecls: conv3x3+ReLU+maxpool2 (1->C1), conv3x3+ReLU+maxpool2 (C1->C2), fully connected -> 4 scores; 8-bit integers",
    "knobs": {
        "unroll.conv1_k": {"values": UNROLL["conv1_k"], "meaning": "parallel multipliers in the 3x3 window of conv1"},
        "unroll.conv2_k": {"values": UNROLL["conv2_k"], "meaning": "parallel multipliers in the 3x3 window of conv2"},
        "unroll.conv2_ic": {"values": UNROLL["conv2_ic"], "meaning": "input channels of conv2 processed in parallel"},
        "unroll.fc_col": {"values": UNROLL["fc_col"], "meaning": "parallel multipliers in the fully connected layer"},
        "pipeline": {"values": PIPELINE, "meaning": "none | inner (pipeline MAC loops) | pixel (pipeline a whole output pixel; inner loops fully unrolled)"},
        "partition": {"values": PARTITION, "meaning": "feature-map memories split by channel so parallel readers do not share one port"},
        "util": {"values": UTIL, "meaning": "placement utilisation; lower = larger die, less routing congestion"},
    },
    "trade_off": "more unrolling / pipelining = fewer clock cycles but more cells and wires (routing congestion)",
}


def validate(cfg):
    c = json.loads(json.dumps(BASE))
    for k, v in (cfg.get("unroll") or {}).items():
        if k not in UNROLL or int(v) not in UNROLL[k]:
            raise ValueError(f"unroll.{k}={v} not in {UNROLL.get(k)}")
        c["unroll"][k] = int(v)
    for k, allowed in (("pipeline", PIPELINE), ("partition", PARTITION), ("util", UTIL)):
        if k in cfg:
            v = cfg[k] if k == "pipeline" else (int(cfg[k]) if k == "partition" else float(cfg[k]))
            if v not in allowed:
                raise ValueError(f"{k}={cfg[k]} not in {allowed}")
            c[k] = v
    return c


def name(cfg):
    u = cfg["unroll"]
    tag = f"k{u['conv1_k']}_{u['conv2_k']}_ic{u['conv2_ic']}_fc{u['fc_col']}_{cfg['pipeline']}_p{cfg['partition']}_u{int(cfg['util'] * 100)}"
    return "edge_" + tag + "_" + hashlib.md5(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:4]


def directives(cfg, top="edgecls"):
    """Vitis HLS directive file for this configuration."""
    lines = [f"# {json.dumps(cfg, sort_keys=True)}"]
    for loop, f in cfg["unroll"].items():
        if f > 1 and cfg["pipeline"] != "pixel":
            lines.append(f"set_directive_unroll -factor {f} {top}/{loop}")
    if cfg["pipeline"] == "inner":
        lines += [f"set_directive_pipeline {top}/{l}" for l in ("conv1_k", "conv2_k", "fc_col")]
    elif cfg["pipeline"] == "pixel":
        lines += [f"set_directive_pipeline {top}/{l}" for l in ("pool1", "pool2", "fc_row")]
    if cfg["partition"] > 1:
        for a in ("f1", "f2"):
            lines.append(f"set_directive_array_partition -type cyclic -factor {cfg['partition']} -dim 1 {top} {a}")
    return "\n".join(lines) + "\n"


def rv_params(cfg):
    """RouteVision's 6 design parameters: util, max layer, log2(unroll), log2(partition), pipelined, partition type."""
    u = 36 if cfg["pipeline"] == "pixel" else max(cfg["unroll"].values())
    return [cfg["util"], 6, round(math.log2(u), 3), round(math.log2(cfg["partition"]), 3),
            int(cfg["pipeline"] != "none"), int(cfg["partition"] > 1)]


def simulate(cfg, model=None):
    """Analytic stand-in for the EDA flow (dry runs, demos without tools). NOT a measurement."""
    m = model or {"H": 32, "W": 20, "C1": 4, "C2": 8, "K": 4}
    p1 = ((m["H"] - 2) // 2, (m["W"] - 2) // 2)
    p2 = ((p1[0] - 2) // 2, (p1[1] - 2) // 2)
    u, pipe = cfg["unroll"], cfg["pipeline"]
    if pipe == "pixel":
        c1, c2, fc = 1.2, 1.5, m["K"] * m["C2"] * p2[0] * 1.2
        par = 9 + 9 * m["C1"] + p2[1]
    else:
        ii = 1.0 if pipe == "inner" else 2.0
        c1 = 9 / u["conv1_k"] * ii + 2
        c2 = m["C1"] / u["conv2_ic"] * (9 / u["conv2_k"] * ii + 1) + 2
        fc = m["K"] * m["C2"] * p2[0] * (p2[1] / u["fc_col"] * ii + 1)
        par = u["conv1_k"] + u["conv2_k"] * u["conv2_ic"] + u["fc_col"]
    cycles = m["C1"] * p1[0] * p1[1] * 4 * c1 + m["C2"] * p2[0] * p2[1] * 4 * c2 + fc
    ffs = 8 * (m["C1"] * p1[0] * p1[1] + m["C2"] * p2[0] * p2[1])
    cells = int(ffs * 2.2 + 900 * par * (1.3 if pipe != "none" else 1.0) + 350 * cfg["partition"] * (m["C1"] + m["C2"]) / 4 + 3000)
    demand = 0.22 + 0.035 * par * (1 + 0.15 * (cfg["partition"] - 1)) + 0.9 * (cfg["util"] - 0.6)
    hot = int(max(0, round((demand - 0.62) * 40)))
    return {"status": "simulated", "latency_cycles": int(cycles), "cells": cells,
            "area_um2": round(cells * 1.3 / cfg["util"], 1), "pred_hot_patches": min(hot, 64),
            "true_hot_patches": None, "pred_max_patch": round(min(demand, 1.5), 3), "attribution": []}
