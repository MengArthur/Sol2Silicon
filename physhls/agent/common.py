"""Shared definitions of the RouteVision HLS agent: paths, congestion rule, objectives and their scoring."""
import json
from pathlib import Path

import numpy as np

AGENT = Path(__file__).resolve().parent
PHYSHLS = AGENT.parent
PROJECT = PHYSHLS.parent
RUNS = PHYSHLS / "runs"
KERNELS = PHYSHLS / "kernels"
DIRECTIVES = PHYSHLS / "configs" / "directives"
DB = AGENT / "db"
SESSIONS = AGENT / "sessions"
RESULTS = AGENT / "results"

HOT = 0.6            # a 32x32 patch (one of 8x8) whose mean routing utilisation is >= 0.6 is a hotspot
MAX_HOT = 4          # "routable" = no global-route overflow and at most 4 of the 64 patches hot
NEAR = 0.5           # predicted patches in [0.5, 0.6) are reported as "close to the threshold"

TRAIN_KERNELS = ["gemm", "hist", "fft", "stencil"]        # RouteVision was trained on these
LEVELS = {
    "hls": "只有 HLS 報告（延遲、資源、cell 數）；看不到任何壅塞資訊，只能靠真實繞線確認",
    "rv": "HLS 報告 + RouteVision 壅塞預測（擺放後幾秒的預測熱點圖）",
    "rv_trace": "HLS 報告 + RouteVision 壅塞預測 + 熱點溯源（熱點對應到哪幾行 C 程式、哪個迴圈或陣列）",
}
COST = {"evaluate": 1, "real_route": 5}   # nominal cost units: HLS + synthesis + placement vs. detailed routing


def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(obj, p, indent=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    tmp.replace(p)


def patches(m):
    """256x256 utilisation map -> 8x8 patch means."""
    return np.asarray(m, np.float32).reshape(8, 32, 8, 32).mean(axis=(1, 3))


def routable(true):
    return true["overflow"] == 0 and true["hot"] <= MAX_HOT


# ---------------------------------------------------------------- objectives
# Every objective has the natural-language text the agent receives and a structured form used only for
# scoring. The agent never sees the structured form.
OBJECTIVES = {
    "min_latency": {
        "text": "目標：在「真實繞線可行」（沒有 overflow，且 64 個區塊中熱點不超過 {max_hot} 個）的前提下，延遲越低越好。",
        "kind": "min_latency"},
    "min_area": {
        "text": "目標：延遲不能超過 {lat_cap} 個 cycle，且真實繞線可行（沒有 overflow，熱點不超過 {max_hot} 個）；在這些條件下 cell 數越少越好。",
        "kind": "min_cells_under_latency"},
    "min_congestion": {
        "text": "目標：壅塞越低越好（真實熱點區塊越少越好，且不能 overflow）；熱點一樣少時，延遲越低越好。",
        "kind": "min_congestion"},
    "route_budget": {
        "text": "目標：在真實繞線可行（沒有 overflow，熱點不超過 {max_hot} 個）的前提下延遲越低越好，但真實繞線最多只能跑 1 次。",
        "kind": "min_latency", "max_routes": 1},
}


def objective_params(kernel_designs):
    """Kernel-specific numbers that appear in the objective text."""
    lat = sorted(d["hls"]["latency"] for d in kernel_designs if d["hls"]["latency"])
    return {"max_hot": MAX_HOT, "lat_cap": int(np.percentile(lat, 50)) if lat else 0}


def objective_text(obj_id, kernel_designs):
    return OBJECTIVES[obj_id]["text"].format(**objective_params(kernel_designs))


def score(obj_id, design, kernel_designs):
    """-> (feasible, value, rank_key): lower rank_key is better. Uses the TRUE routing result."""
    o = OBJECTIVES[obj_id]
    par = objective_params(kernel_designs)
    t, lat, cells = design["true"], design["hls"]["latency"] or 10 ** 9, design["cells"] or 10 ** 9
    if o["kind"] == "min_latency":
        ok = routable(t)
        return ok, lat, (0 if ok else 1, lat)
    if o["kind"] == "min_cells_under_latency":
        ok = routable(t) and lat <= par["lat_cap"]
        return ok, cells, (0 if ok else 1, cells)
    if o["kind"] == "min_congestion":
        ok = t["overflow"] == 0
        return ok, t["hot"], (0 if ok else 1, t["hot"], lat)
    raise ValueError(o["kind"])


def regret(obj_id, value, best):
    """How much worse than the best design of the space: relative for latency / cells, absolute hotspot
    patches for the congestion objective (its best value is often 0)."""
    if OBJECTIVES[obj_id]["kind"] == "min_congestion":
        return float(value - best)
    return round(value / best - 1, 4) if best else None


def oracle(obj_id, kernel_designs):
    """Best design of the whole design space for this objective (needs every true routing result)."""
    return min(kernel_designs, key=lambda d: score(obj_id, d, kernel_designs)[2])
