"""Real closed loop: the agent WRITES its own Vitis HLS directives and every evaluate really runs the flow.

Unlike env.py (choose one of 36 configurations that were run beforehand), here
  evaluate(directives, util)  validates the directives against the C source, then runs
                              Vitis HLS -> Yosys -> OpenROAD placement (server/live_flow.sh place), extracts the
                              placement features, predicts congestion with RouteVision models that never saw this
                              kernel (train/live_models.py), and traces the predicted hotspots to C lines;
  real_route(design)          runs OpenROAD global route on that same placement (live_flow.sh route);
  finish(design)              submits; if the design was never routed, it is routed afterwards for scoring only
                              (the agent does not see that result).
A design that was already run (by any session, or one of the 204 dataset layouts) is reused, not run again.

Must run where the flow is installed (the EDA server). LIVE_FAKE=1 replaces the flow with the closest dataset
layout of the same kernel and utilisation, only to test the plumbing on a PC without Vitis / OpenROAD.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (AGENT, HOT, KERNELS, LEVELS, MAX_HOT, NEAR, PHYSHLS, PROJECT, TRAIN_KERNELS, load_json,  # noqa: E402
                    patches, save_json)
from trace import trace                                                                                  # noqa: E402

sys.path.insert(0, str(PHYSHLS / "server"))
sys.path.insert(0, str(PHYSHLS / "local"))

FAKE = os.environ.get("LIVE_FAKE") == "1"
WORK = Path(os.environ.get("PHYSHLS_WORK", PROJECT / "work"))          # server: ~/rv_final/work
FLOW_ROOT = WORK if (WORK / "server" / "live_flow.sh").exists() else PHYSHLS
DATASET_RUNS = WORK / "runs" if (WORK / "runs").exists() else PHYSHLS / "runs"
LIVE_RUNS = Path(os.environ.get("LIVE_RUNS", (WORK if WORK.exists() else PHYSHLS) / "live_runs"))
LIVE_SESSIONS = AGENT / "sessions_live"
PLAT = Path(os.environ.get("PLAT", PROJECT / "orfs" / "flow" / "platforms" / "nangate45"))
MAX_LAYER = "metal6"
UTIL_RANGE = (0.55, 0.85)
MAX_LINES = 16
FLOW_TIMEOUT = int(os.environ.get("LIVE_FLOW_TIMEOUT", "2400"))
MEM_LIMIT_GB = int(os.environ.get("MEM_LIMIT_GB", "24"))             # one run's tools together (live_flow.sh)
MEM_FREE_GB = int(os.environ.get("MEM_FREE_GB", "30"))               # wait for this much free memory before a run
FAILED = {"out_of_memory": f"工具用了超過 {MEM_LIMIT_GB} GB 記憶體被中止，這個設計太大（partition／unroll 太多）",
          "killed": "工具被伺服器中斷，不是設計的問題；可以再 evaluate 一次"}
COST = {"evaluate": 1, "real_route": 5}

ALLOWED = """可用的 directive（Vitis HLS Tcl 語法，一行一個，F 是頂層函式名稱，L 是 C 程式裡的迴圈 label，A 是陣列名稱）：
  set_directive_pipeline [-II n] [-off] F/L
  set_directive_unroll [-factor n] [-off] F/L            （不給 -factor = 完全展開）
  set_directive_array_partition -type cyclic|block|complete [-factor n] [-dim d] F A
  set_directive_array_reshape   -type cyclic|block|complete [-factor n] [-dim d] F A
  set_directive_loop_flatten [-off] F/L
  set_directive_loop_merge F/L
  set_directive_inline [-off] F
  set_directive_dataflow F
空清單 = 不加任何 pragma（Vitis 預設）。"""


# ---------------------------------------------------------------------------------------------- C source facts
def source_facts(kernel):
    """Loop labels (with their line), arrays (with their line and number of dimensions), top function."""
    src = KERNELS / f"{kernel}.cpp"
    text = src.read_text(encoding="utf-8")
    files = [text] + [(KERNELS / h).read_text(encoding="utf-8") for h in re.findall(r'#include\s+"([^"]+)"', text) if (KERNELS / h).exists()]
    labels, arrays = {}, {}
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        m = re.match(r'\s*(\w+)\s*:\s*$', line)
        if m and m.group(1) not in ("default", "public", "private"):
            labels[m.group(1)] = i + 1
    for k, body in enumerate(files):
        for i, line in enumerate(body.splitlines(), 1):
            for m in re.finditer(r'\b(?:dt|acc_t|short|int|char|float|double|long|ap_\w+<[^>]*>|\w+_t)\s+(\w+)\s*((?:\[[^\]]+\])+)', line):
                arrays.setdefault(m.group(1), {"line": i if k == 0 else None, "dims": m.group(2).count("["),
                                               "decl": m.group(0).strip(), "file": "kernel" if k == 0 else "header"})
    return {"top": kernel, "labels": labels, "arrays": arrays, "lines": lines}


def validate(kernel, directives):
    """-> (clean list of directive lines, error message or None)"""
    f = source_facts(kernel)
    top, labels, arrays = f["top"], f["labels"], f["arrays"]
    if isinstance(directives, str):
        directives = [l for l in re.split(r"[\n;]", directives)]
    out = []
    for raw in directives:
        line = " ".join(str(raw).replace("#", " ").split())
        if not line:
            continue
        if len(out) >= MAX_LINES:
            return None, f"最多 {MAX_LINES} 行 directive"
        t = line.split()
        cmd = t[0]
        opts, pos, i = {}, [], 1
        while i < len(t):
            if t[i].startswith("-"):
                key = t[i]
                if key in ("-off",):
                    opts[key] = True
                    i += 1
                    continue
                if i + 1 >= len(t):
                    return None, f"「{line}」：{key} 後面缺值"
                opts[key] = t[i + 1]
                i += 2
            else:
                pos.append(t[i])
                i += 1

        def loop_ok(p):
            if "/" not in p:
                return f"「{line}」：迴圈要寫成 {top}/<label>，可用的 label：{sorted(labels)}"
            fn, lab = p.split("/", 1)
            if fn != top:
                return f"「{line}」：函式名稱應為 {top}"
            if lab not in labels:
                return f"「{line}」：沒有迴圈 label「{lab}」，可用的 label：{sorted(labels)}"
            return None

        def int_opt(key, lo, hi):
            if key not in opts:
                return None
            if not re.fullmatch(r"\d+", str(opts[key])) or not lo <= int(opts[key]) <= hi:
                return f"「{line}」：{key} 要是 {lo}–{hi} 的整數"
            return None

        allowed_opts = {"set_directive_pipeline": {"-II", "-off"}, "set_directive_unroll": {"-factor", "-off"},
                        "set_directive_array_partition": {"-type", "-factor", "-dim"},
                        "set_directive_array_reshape": {"-type", "-factor", "-dim"},
                        "set_directive_loop_flatten": {"-off"}, "set_directive_loop_merge": set(),
                        "set_directive_inline": {"-off"}, "set_directive_dataflow": set()}
        if cmd not in allowed_opts:
            return None, f"「{line}」：不支援的指令。{ALLOWED}"
        bad = set(opts) - allowed_opts[cmd]
        if bad:
            return None, f"「{line}」：{cmd} 不支援 {sorted(bad)}"
        if cmd in ("set_directive_pipeline", "set_directive_unroll", "set_directive_loop_flatten", "set_directive_loop_merge"):
            if len(pos) != 1:
                return None, f"「{line}」：要指定一個迴圈 {top}/<label>"
            err = loop_ok(pos[0]) or int_opt("-II", 1, 64) or int_opt("-factor", 2, 256)
            if err:
                return None, err
        elif cmd in ("set_directive_array_partition", "set_directive_array_reshape"):
            if len(pos) != 2 or pos[0] != top:
                return None, f"「{line}」：格式為 {cmd} -type ... {top} <陣列>"
            if pos[1] not in arrays:
                return None, f"「{line}」：沒有陣列「{pos[1]}」，可用的陣列：{sorted(arrays)}"
            if opts.get("-type") not in ("cyclic", "block", "complete"):
                return None, f"「{line}」：-type 要是 cyclic、block 或 complete"
            if opts["-type"] != "complete" and "-factor" not in opts:
                return None, f"「{line}」：cyclic／block 要給 -factor"
            err = int_opt("-factor", 2, 256) or int_opt("-dim", 0, arrays[pos[1]]["dims"])
            if err:
                return None, err + f"（{pos[1]} 有 {arrays[pos[1]]['dims']} 維）"
        else:
            if pos != [top]:
                return None, f"「{line}」：函式名稱應為 {top}"
        out.append(line)
    return out, None


def key_of(kernel, lines, util):
    norm = "\n".join(sorted(lines))
    return f"{kernel}_{hashlib.sha1(norm.encode()).hexdigest()[:10]}_u{round(util * 100)}"


# ---------------------------------------------------------------------------------------------- dataset reuse
_DATASET = None


def dataset_index():
    """(kernel, normalised directives, util) -> dataset run dir, for the layouts that already went through the flow."""
    global _DATASET
    if _DATASET is None:
        idx = {}
        for lst in ("dataset.txt", "unseen.txt"):
            f = PHYSHLS / "configs" / lst
            if not f.exists():
                continue
            for line in f.read_text().splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                name, kernel, dfile, util, *_ = line.split()
                run = DATASET_RUNS / name
                dpath = PHYSHLS / "configs" / "directives" / dfile
                if not (run / "summary.json").exists() or not (run / "sample.npz").exists() or not dpath.exists():
                    continue
                if load_json(run / "summary.json").get("status") != "ok":
                    continue
                lines = [" ".join(l.split()) for l in dpath.read_text().splitlines() if l.strip()]
                idx[key_of(kernel, lines, float(util))] = run
        _DATASET = idx                  # assigned only when complete (parallel sessions read it)
    return _DATASET


# ---------------------------------------------------------------------------------------------- RouteVision
class Predictor:
    """Seed ensemble that never saw the kernel: train/live/<kernel> (training kernels) or train/live/all."""

    def __init__(self):
        self.cache = {}

    def models(self, kernel):
        import torch
        sys.path.insert(0, str(PROJECT))
        from routevision.dataset import Normalizer
        from routevision.models import UNet
        fold = kernel if kernel in TRAIN_KERNELS else "all"
        if fold in self.cache:
            return self.cache[fold]
        d = PHYSHLS / "train" / "live" / fold
        files = sorted(d.glob("seed*.pt"))
        if files:
            norm, tag = Normalizer.from_json(d / "norm.json"), (f"leave-{kernel}-out ensemble of {len(files)}"
                                                                 if fold != "all" else f"all-kernel ensemble of {len(files)} (kernel never seen)")
        elif FAKE:      # local plumbing test only
            d = PHYSHLS / "train" / "out"
            files, norm, tag = [d / "physhls_unet.pt"], Normalizer.from_json(d / "physhls_norm.json"), "final model (FAKE test, in-sample)"
        else:
            raise RuntimeError(f"no live RouteVision models in {d}: run physhls/train/live_models.py first")
        ms = []
        for f in files:
            m = UNet(use_params=True, pretrained=False)
            m.load_state_dict(torch.load(f, map_location="cpu"))
            ms.append(m.eval())
        self.cache[fold] = (ms, norm, tag)
        return self.cache[fold]

    def __call__(self, kernel, X, params):
        import torch
        ms, norm, tag = self.models(kernel)
        x = torch.from_numpy(norm.x(X[None].astype(np.float32)))
        p = torch.from_numpy(norm.p(params[None].astype(np.float32)))
        with torch.no_grad():
            outs = np.stack([np.clip(m(x, p)[0].numpy(), 0, None) for m in ms])
        return outs.mean(0), (outs.std(0) if len(ms) > 1 else None), tag


PRED = Predictor()


# ---------------------------------------------------------------------------------------------- flow
def _lock(run):
    run.mkdir(parents=True, exist_ok=True)
    f = open(run / ".lock", "w")
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX)
    except ImportError:
        pass
    return f


def _fake_flow(run, kernel, lines, util, stage):
    """LIVE_FAKE: copy the dataset layout of the same kernel/util whose directive count is closest."""
    if stage == "route":
        return
    best = None
    for k, src in dataset_index().items():
        if k.startswith(kernel + "_"):
            s = load_json(src / "summary.json")
            n = len([l for l in (PHYSHLS / "configs" / "directives" / s["directives"]).read_text().splitlines() if l.strip()])
            score = (abs(s["util"] - util), abs(n - len(lines)))
            if best is None or score < best[0]:
                best = (score, src)
    if best is None:
        (run / "stage.txt").write_text("hls_failed")
        return
    src = best[1]
    for f in ("csynth.xml", "yosys_stat.txt", "sample.npz", "trace_index.json", "summary.json"):
        if (src / f).exists():
            shutil.copy(src / f, run / f)
    (run / "stage.txt").write_text("placed")
    (run / "seconds_place.txt").write_text(str(load_json(src / "summary.json").get("seconds", 0)))
    (run / "fake_source.txt").write_text(src.name)


def _wait_memory(limit_s=1200):
    """The server is shared: do not start another tool while memory is short."""
    t0 = time.time()
    while time.time() - t0 < limit_s:
        try:
            kb = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
        except (OSError, AttributeError):
            return
        if kb >= MEM_FREE_GB * 1048576:
            return
        time.sleep(15)


def kill_tree(pid):
    """SIGKILL a process and everything below it."""
    import signal
    out = subprocess.run(["ps", "-e", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
    kids = {}
    for line in out.splitlines():
        c, p = map(int, line.split())
        kids.setdefault(p, []).append(c)
    todo, tree = [pid], []
    while todo:
        p = todo.pop()
        tree.append(p)
        todo += kids.get(p, [])
    for p in tree:
        try:
            os.kill(p, signal.SIGKILL)
        except OSError:
            pass


def run_flow(run, kernel, lines, util, stage, lock=None):
    """lock: the design's lock file. The flow inherits it, so if this process dies while the flow is still running, the
    next one that wants the design waits for that flow instead of starting a second one in the same folder."""
    (run / "directives.tcl").write_text("\n".join(lines) + "\n")
    if FAKE:
        return _fake_flow(run, kernel, lines, util, stage)
    cmd = ["bash", str(FLOW_ROOT / "server" / "live_flow.sh"), str(run), kernel, str(run / "directives.tcl"), f"{util:.2f}", stage]
    env = dict(os.environ, PLAT=str(PLAT), MAX_LAYER=MAX_LAYER, MEM_LIMIT_GB=str(MEM_LIMIT_GB))
    fds = (lock.fileno(),) if lock and os.name == "posix" else ()
    if fds:
        env["LOCK_FD"] = str(fds[0])
    for attempt in range(2):                      # once more if the tool was killed from outside (earlyoom)
        _wait_memory()
        with open(run / f"flow_{stage}.log", "w") as log:
            p = subprocess.Popen(["nice", "-n", "10"] + cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env, pass_fds=fds)
            try:
                p.wait(timeout=FLOW_TIMEOUT)
            except subprocess.TimeoutExpired:
                kill_tree(p.pid)
                p.wait()
                (run / "stage.txt").write_text(f"{stage}_timeout")
                return
        if not (run / "killed.txt").exists():
            return
        if attempt == 0:
            time.sleep(int(os.environ.get("LIVE_RETRY_WAIT", "60")))


def _num(s):
    try:
        return float(s) if "." in str(s) else int(s)
    except (TypeError, ValueError):
        return None


def hls_report(run, limit=12):
    """Latency, interval, resources and the loop table (trip count, latency, achieved II) from csynth.xml."""
    out = {"latency": None, "interval": None}
    if not (run / "csynth.xml").exists():
        return out, []
    root = ET.parse(run / "csynth.xml").getroot()
    lat = root.find("PerformanceEstimates/SummaryOfOverallLatency")
    if lat is not None:
        out["latency"] = _num(lat.findtext("Best-caseLatency"))
        out["interval"] = _num(lat.findtext("Interval-min"))
    res = root.find("AreaEstimates/Resources")
    if res is not None:
        r = {c.tag: _num(c.text) for c in res}
        out.update({"DSP": r.get("DSP"), "FF": r.get("FF"), "LUT": r.get("LUT"), "BRAM": r.get("BRAM_18K")})
    loops = {}
    for summ in root.iter("SummaryOfLoopLatency"):
        for el in summ.iter():
            if el is summ or el.find("TripCount") is None:
                continue
            name = el.tag
            row = loops.setdefault(name, {"loop": name})
            row["trip"] = row.get("trip") or _num(el.findtext("TripCount"))
            row["latency"] = row.get("latency") or _num(el.findtext("Latency"))
            if el.findtext("PipelineII"):
                row["II"] = _num(el.findtext("PipelineII"))
    return out, list(loops.values())[:limit]


def hls_warnings(run):
    if not (run / "hls.log").exists():
        return []
    out = []
    for line in (run / "hls.log").read_text(errors="ignore").splitlines():
        if ("II Violation" in line or "ERROR" in line or "cannot" in line.lower() or "ignor" in line.lower()) and len(out) < 4:
            line = re.sub(r"\s+", " ", line)
            out.append(line[:220])
    return out


def cells_area(run):
    if (run / "summary.json").exists():           # dataset layout
        s = load_json(run / "summary.json")
        return s.get("cells"), s.get("design_area_um2") or s.get("cell_area_um2")
    cells = area = None
    if (run / "yosys_stat.txt").exists():
        t = (run / "yosys_stat.txt").read_text()
        m = re.findall(r"Chip area for (?:top )?module.*?:\s*([\d.]+)", t)
        area = float(m[-1]) if m else None
        m = re.findall(r"^\s*(\d+)\s+[\d.E+-]*\s*cells\s*$|Number of cells:\s*(\d+)", t, re.M)
        c = [int(a or b) for a, b in m]
        cells = max(c) if c else None
    if (run / "openroad_place.log").exists():
        m = re.search(r"Design area ([\d.]+) u\^2", (run / "openroad_place.log").read_text(errors="ignore"))
        area = float(m.group(1)) if m else area
    return cells, area


def save_npz(path, **arrays):
    """Write sample.npz atomically: parallel sessions may read the same design while it is being updated."""
    tmp = path.with_name(f"{path.stem}.{os.getpid()}.{uuid.uuid4().hex[:6]}.tmp")
    with open(tmp, "wb") as f:
        np.savez_compressed(f, **arrays)
    os.replace(tmp, path)


def place_features(run, util):
    """sample.npz with the placement features (no label yet) and trace_index.json, from placed.def."""
    if (run / "sample.npz").exists() and (run / "trace_index.json").exists():
        return
    import extract
    units, die, comps, pins, nets, _ = extract.read_def(run / "placed.def")
    X = extract.features(units, die, comps, pins, nets, extract.read_lef_sizes(PLAT / "lef" / "NangateOpenCellLibrary.macro.mod.lef"))
    params = np.array([util, int(MAX_LAYER.replace("metal", "")), 0, 0, 0, 0], np.float32)
    save_npz(run / "sample.npz", X=X.astype(np.float16), params=params)
    try:
        import trace_index
        trace_index.index_run(run, KERNELS / f"{run.name.split('_')[0]}.cpp")
    except Exception as e:                      # tracing is extra information; a failure must not stop the loop
        (run / "trace_error.txt").write_text(f"{type(e).__name__}: {e}")


def route_truth(run):
    """True congestion of a routed layout: hot patches, overflow, 8x8 patches."""
    if (run / "summary.json").exists() and "gr_overflow" in load_json(run / "summary.json"):   # dataset layout
        s = load_json(run / "summary.json")
        label = np.load(run / "sample.npz")["label"].astype(np.float32)
        ovf = int(s.get("gr_overflow") or 0)
    else:
        import extract
        log = run / "openroad_route.log"
        units, die, *_ = extract.read_def(run / "placed.def")
        label, _ = extract.label_map(run / "route.guide", die, units,
                                     extract.read_lef_layers(PLAT / "lef" / "NangateOpenCellLibrary.tech.lef"),
                                     MAX_LAYER, extract.read_grt_table(log))
        text = log.read_text(errors="ignore")
        block = text.split("Final congestion report")[-1]
        m = re.search(r"^\s*Total\s+\d+\s+\d+\s+[\d.]+%\s+\d+\s*/\s*\d+\s*/\s*(\d+)", block, re.M)
        ovf = int(m.group(1)) if m else None
        with np.load(run / "sample.npz") as zf:
            z = dict(zf)
        z["label"] = label.astype(np.float16)
        save_npz(run / "sample.npz", **z)
    tp = patches(label)
    return {"hot": int((tp >= HOT).sum()), "overflow": ovf, "max": round(float(tp.max()), 3),
            "patches": np.round(tp.astype(float), 3).tolist(), "routable": ovf == 0 and int((tp >= HOT).sum()) <= MAX_HOT}


# ---------------------------------------------------------------------------------------------- session
def reference(kernel):
    """Best routable latency among the 36 fixed configurations (env.py's design space), for comparison only."""
    try:
        d = load_json(AGENT / "db" / "designs.json")["kernels"][kernel]["designs"]
    except (OSError, KeyError):
        return None
    ok = [x for x in d if x["true"]["overflow"] == 0 and x["true"]["hot"] <= MAX_HOT and x["hls"]["latency"]]
    base = next((x for x in d if x["pragma"] == "base" and abs(x["util"] - 0.65) < 1e-6), None)
    best = min(ok, key=lambda x: x["hls"]["latency"]) if ok else None
    return {"best_of_36": {"id": best["id"], "latency": best["hls"]["latency"], "cells": best["cells"]} if best else None,
            "base@65": {"latency": base["hls"]["latency"], "cells": base["cells"]} if base else None}


def stage_seconds(d, stage):
    """What running this design's flow stage cost the first time (seconds), whoever ran it."""
    run = Path(d["run"])
    if d.get("source") == "dataset":
        return float(load_json(run / "summary.json").get("seconds", 0)) if stage == "place" and (run / "summary.json").exists() else 0.0
    f = run / f"seconds_{stage}.txt"
    if f.exists():
        try:
            return float(f.read_text().strip())
        except ValueError:
            pass
    st = (run / "stage.txt").read_text().strip() if (run / "stage.txt").exists() else ""
    return float(FLOW_TIMEOUT) if st.endswith("_timeout") else 0.0


OBJECTIVE_TEXT = {
    "min_latency": "目標：在「真實繞線可行」（沒有 overflow，且 8×8 共 64 個區塊中熱點不超過 4 個）的前提下，延遲（cycles）越低越好。",
}


class LiveSession:
    def __init__(self, kernel, level="rv_trace", objective="min_latency", objective_text=None, max_evaluations=12,
                 agent="unknown", tag="", sid=None, out_dir=LIVE_SESSIONS, assist=(), group="", budget_min=120, soft_min=100):
        if not (KERNELS / f"{kernel}.cpp").exists():
            raise ValueError(f"unknown kernel {kernel}")
        if level not in LEVELS:
            raise ValueError(f"level must be one of {list(LEVELS)}")
        self.kernel, self.level, self.objective = kernel, level, objective
        self.text = objective_text or OBJECTIVE_TEXT.get(objective, objective)
        self.max_evaluations = max_evaluations
        self.assist = sorted(set(assist or ()))
        self.budget_min, self.soft_min = budget_min, soft_min
        self.sid = sid or time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
        self.path = Path(out_dir) / f"{self.sid}.json"
        self.facts = source_facts(kernel)
        self.state = {"session": self.sid, "mode": "live", "kernel": kernel, "level": level, "level_text": LEVELS[level],
                      "objective": objective, "objective_text": self.text, "agent": agent, "tag": tag, "fake": FAKE,
                      "max_evaluations": max_evaluations, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                      "designs": {}, "steps": [], "evaluated": [], "routed": [], "cost": 0, "flow_seconds": 0,
                      "finished": None, "reference": reference(kernel),
                      "group": group, "assist": self.assist, "budget_min": budget_min, "soft_min": soft_min,
                      # virtual time: wall time, but a design reused from an earlier session costs what its first
                      # run cost (so the order in which sessions run does not hand out free time)
                      "t0": time.time(), "tool_wall": 0.0, "charged": 0.0}
        self._save()

    @classmethod
    def load(cls, path):
        """Re-open a saved session (run_live.py uses it to submit for a session that was killed)."""
        st = load_json(path)
        self = cls.__new__(cls)
        self.state, self.path, self.sid = st, Path(path), st["session"]
        self.kernel, self.level, self.objective = st["kernel"], st["level"], st["objective"]
        self.text, self.max_evaluations = st["objective_text"], st["max_evaluations"]
        self.assist = st.get("assist", [])
        self.budget_min, self.soft_min = st.get("budget_min", 120), st.get("soft_min", 100)
        self.facts = source_facts(self.kernel)
        return self

    def vtime_min(self):
        st = self.state
        if "t0" not in st:
            return 0.0
        return round((time.time() - st["t0"] - st["tool_wall"] + st["charged"]) / 60, 1)

    def time_left_min(self):
        return round(self.budget_min - self.vtime_min())

    def _timed(self, fn, charge):
        """Run a tool call; replace its real flow time by the design's first-run time (charge(), in seconds)."""
        t = time.time()
        out = fn()
        self.state["tool_wall"] += time.time() - t
        self.state["charged"] += charge()
        if self.state["steps"]:
            self.state["steps"][-1]["vtime_min"] = self.vtime_min()
        self._save()
        return out

    def _save(self):
        save_json(self.state, self.path, indent=1)

    def _log(self, tool, args, rationale, result, cost=0, full=None, seconds=0):
        self.state["cost"] += cost
        self.state["flow_seconds"] += seconds
        self.state["steps"].append({"step": len(self.state["steps"]) + 1, "time": time.strftime("%H:%M:%S"), "tool": tool,
                                    "args": args, "rationale": rationale, "result": full or result, "cost": cost,
                                    "cost_total": self.state["cost"], "flow_seconds": seconds})
        self._save()
        return result

    # -------------------------------------------------------------------- tools
    def task(self):
        f = self.facts
        src = "\n".join(f"{i:3d}| {l}" for i, l in enumerate(f["lines"], 1))
        rules = [f"evaluate 會用你寫的 directive 真的跑 Vitis HLS → Yosys 合成 → OpenROAD 擺放（每次約 0.5–5 分鐘），最多 {self.max_evaluations} 次；"
                 "已經跑過的同一組設定會直接重用、不再計次。",
                 "real_route 會對某個 evaluate 過的設計真的跑 global route（成本較高），回傳真實壅塞。",
                 "完成時呼叫 finish 交出一個 evaluate 過的設計並說明理由；之後不能再呼叫工具。",
                 f"「真實繞線可行」= 沒有 overflow，且 8×8 共 64 個區塊中真實使用率 ≥ 0.6 的熱點區塊不超過 {MAX_HOT} 個。",
                 "計分只看真實結果：交出的設計若實際不可繞線，就算失敗。",
                 f"擺放使用率 util 可選 {UTIL_RANGE[0]}–{UTIL_RANGE[1]}（越高晶片越小、越容易塞）。"]
        if self.level != "hls":
            rules.append("RouteVision 的預測是估計值，可能有誤；models_disagree_patches 是幾個模型意見不一致、可能落在熱點門檻兩側的區塊數。")
        if self.level == "rv_trace":
            rules.append("hotspot_trace 告訴你預測熱點的線網來自哪幾行 C、哪個迴圈或陣列，可以依此決定要改哪個 directive。")
        timing = (f"每次工具回傳附剩餘評估次數與剩餘時間（分鐘）；時間上限約 {self.budget_min} 分，"
                  f"第 {self.soft_min} 分之後不能再評估新設計，只能對已評估的設計 real_route 並 finish。")
        rules.append(timing)
        t = {"kernel": self.kernel, "objective": self.text, "information_level": LEVELS[self.level], "rules": rules,
             "directive_syntax": ALLOWED, "top_function": f["top"],
             "loop_labels": {k: f"第 {v} 行" for k, v in f["labels"].items()},
             "arrays": {k: v["decl"] + (f"（第 {v['line']} 行）" if v["line"] else "（標頭檔）") for k, v in f["arrays"].items()},
             "c_source": src}
        if "compact" in self.assist:
            import live_assist
            t = live_assist.compact_task(t, self.level, self.max_evaluations, self.budget_min)
            t["rules"].append(timing)
        return t

    def _design_view(self, did):
        d = self.state["designs"][did]
        run = Path(d["run"])
        hls, loops = hls_report(run)
        cells, area = cells_area(run)
        r = {"design": did, "directives": d["directives"] or ["（無：Vitis 預設）"], "util": d["util"], "hls": hls, "loops": loops,
             "cells": cells, "area_um2": area}
        w = hls_warnings(run)
        if w:
            r["hls_warnings"] = w
        return r

    def _rank(self):
        import live_assist
        return live_assist.ranking(self.state["designs"], self.state["evaluated"], self.state["routed"], self.level)

    def evaluate(self, directives, util, rationale=""):
        if self.state["finished"]:
            return {"error": "session already finished"}
        vt = self.vtime_min()
        if vt >= self.budget_min:
            return self._log("evaluate", {"directives": directives, "util": util}, rationale,
                             {"error": f"時間用完（{vt:.0f}/{self.budget_min} 分），請呼叫 finish"})
        before = set(self.state["evaluated"])
        r = self._timed(lambda: self._evaluate(directives, util, rationale, allow_new=vt < self.soft_min),
                        lambda: sum(stage_seconds(self.state["designs"][d], "place") for d in self.state["evaluated"] if d not in before))
        if "design" in r:
            r["time_left_min"] = self.time_left_min()
        if "skill" in self.assist and "design" in r and "error" not in r:
            r["rank"] = self._rank()
        if "compact" in self.assist:
            import live_assist
            return live_assist.compact_eval(r, r.pop("rank", None))
        return r

    def _evaluate(self, directives, util, rationale="", allow_new=True):
        try:
            util = round(float(util), 2)
        except (TypeError, ValueError):
            return {"error": "util 要是數字"}
        if not UTIL_RANGE[0] <= util <= UTIL_RANGE[1]:
            return self._log("evaluate", {"directives": directives, "util": util}, rationale,
                             {"error": f"util 要在 {UTIL_RANGE[0]}–{UTIL_RANGE[1]} 之間"})
        lines, err = validate(self.kernel, directives or [])
        if err:
            return self._log("evaluate", {"directives": directives, "util": util}, rationale, {"error": err, "cost": "未計次"})
        key = key_of(self.kernel, lines, util)
        did = next((k for k, v in self.state["designs"].items() if v["key"] == key), None)
        if did is None and not allow_new:
            return self._log("evaluate", {"directives": lines, "util": util}, rationale,
                             {"error": f"剩餘時間不夠評估新設計（已過 {self.soft_min} 分）：請對已評估的設計 real_route 確認後 finish"})
        if did is None and len(self.state["evaluated"]) >= self.max_evaluations:
            return self._log("evaluate", {"directives": lines, "util": util}, rationale,
                             {"error": f"evaluate 次數用完（{self.max_evaluations}），請呼叫 finish"})
        seconds, cached = 0, True
        if did is None:
            did = f"d{len(self.state['designs']) + 1}"
            run = dataset_index().get(key)
            source = "dataset"
            if run is None:
                run = LIVE_RUNS / key
                lk = _lock(run)
                try:
                    st =(run / "stage.txt").read_text().strip() if (run / "stage.txt").exists() else ""
                    if st not in ("placed", "routing", "routed", "route_failed", "hls_failed", "yosys_failed", "placement_failed", "out_of_memory"):
                        t0 = time.time()
                        run_flow(run, self.kernel, lines, util, "place", lk)
                        seconds, cached = round(time.time() - t0), False
                    st = (run / "stage.txt").read_text().strip() if (run / "stage.txt").exists() else "unknown"
                    if st == "placed" or st.startswith("rout"):
                        place_features(run, util)
                finally:
                    lk.close()
                source = "live"
            self.state["designs"][did] = {"key": key, "run": str(run), "directives": lines, "util": util, "source": source}
            self.state["evaluated"].append(did)
        d = self.state["designs"][did]
        run = Path(d["run"])
        st = (run / "stage.txt").read_text().strip() if (run / "stage.txt").exists() else ("placed" if d["source"] == "dataset" else "unknown")
        cost = COST["evaluate"] if not d.get("charged") else 0
        d["charged"] = True
        if d["source"] == "live" and not (st == "placed" or st.startswith("rout")):
            r = {"design": did, "error": f"流程失敗（{st}）" + (f"：{FAILED[st]}" if st in FAILED else ""), "directives": lines, "util": util,
                 "evaluations_left": self.max_evaluations - len(self.state["evaluated"])}
            w = hls_warnings(run)
            if w:
                r["hls_log"] = w
            d["failed"] = st
            return self._log("evaluate", {"directives": lines, "util": util}, rationale, r, cost, seconds=seconds)
        r = self._design_view(did)
        d["latency"] = r["hls"].get("latency")
        r["evaluations_left"] = self.max_evaluations - len(self.state["evaluated"])
        full = dict(r)
        if self.level in ("rv", "rv_trace"):
            with np.load(run / "sample.npz") as z:
                X, params = z["X"], z["params"]
            pmap, pstd, tag = PRED(self.kernel, X, params)
            pp = patches(pmap)
            rv = {"predicted_hot_patches": int((pp >= HOT).sum()), "patches_near_threshold_0.5_0.6": int(((pp >= NEAR) & (pp < HOT)).sum()),
                  "max_patch_util": round(float(pp.max()), 3),
                  "util_map_8x8": "\n".join(" ".join(f"{v:.2f}" for v in row) for row in pp)}
            if pstd is not None:
                ps = patches(pstd)
                rv["models_disagree_patches"] = int((np.abs(pp - HOT) < np.maximum(0.03, 1.5 * ps)).sum())
                rv["max_patch_std_across_models"] = round(float(ps.max()), 3)
            r["routevision"] = rv
            full["routevision"] = dict(rv, model=tag, patches=np.round(pp.astype(float), 3).tolist())
            d["pred"] = {"hot": rv["predicted_hot_patches"], "max": rv["max_patch_util"], "patches": np.round(pp.astype(float), 3).tolist(), "model": tag}
            if self.level == "rv_trace":
                if (run / "trace_index.json").exists():
                    r["hotspot_trace"] = trace(load_json(run / "trace_index.json"), pp)
                else:
                    r["hotspot_trace"] = "（這個設計沒有溯源資料）"
                full["hotspot_trace"] = r["hotspot_trace"]
        full["cached"] = cached
        full["source"] = d["source"]
        return self._log("evaluate", {"directives": lines, "util": util}, rationale, r, cost, full=full, seconds=seconds)

    def _route(self, did):
        """-> (truth dict or None, seconds)"""
        d = self.state["designs"][did]
        if "true" in d:
            return d["true"], 0
        run, seconds = Path(d["run"]), 0
        if d["source"] == "live":
            lk = _lock(run)
            try:
                if not (run / "route.guide").exists() and not FAKE:
                    t0 = time.time()
                    run_flow(run, self.kernel, d["directives"], d["util"], "route", lk)
                    seconds = round(time.time() - t0)
                if FAKE:
                    src = DATASET_RUNS / (run / "fake_source.txt").read_text().strip()
                    d["true"] = route_truth(src)
                    return d["true"], seconds
                st = (run / "stage.txt").read_text().strip()
                if st != "routed":
                    return None, seconds
                d["true"] = route_truth(run)          # inside the lock: it rewrites sample.npz
                return d["true"], seconds
            finally:
                lk.close()
        d["true"] = route_truth(run)
        return d["true"], seconds

    def real_route(self, design, rationale=""):
        if self.state["finished"]:
            return {"error": "session already finished"}
        vt = self.vtime_min()
        if vt >= self.budget_min:
            return self._log("real_route", {"design": design}, rationale, {"error": f"時間用完（{vt:.0f}/{self.budget_min} 分），請呼叫 finish"})
        did = str(design).strip()
        first = did not in self.state["routed"]
        r = self._timed(lambda: self._real_route(did, rationale),
                        lambda: stage_seconds(self.state["designs"][did], "route")
                        if first and did in self.state["designs"] and (did in self.state["routed"] or self.state["designs"][did].get("route_failed")) else 0)
        if "design" in r:
            r["time_left_min"] = self.time_left_min()
            if "skill" in self.assist:
                r["rank"] = self._rank()
        if "compact" in self.assist:
            import live_assist
            return live_assist.compact_route(r, r.pop("rank", None))
        return r

    def _real_route(self, design, rationale=""):
        did = str(design).strip()
        if did not in self.state["designs"]:
            return self._log("real_route", {"design": did}, rationale, {"error": f"沒有設計 {did}；可用：{list(self.state['designs'])}"})
        if self.state["designs"][did].get("failed"):
            return self._log("real_route", {"design": did}, rationale, {"error": "這個設計的流程失敗，不能繞線"})
        first = did not in self.state["routed"]
        tr, seconds = self._route(did)
        if tr is None:
            self.state["designs"][did]["route_failed"] = True
            return self._log("real_route", {"design": did}, rationale, {"error": "繞線流程失敗"}, COST["real_route"], seconds=seconds)
        if first:
            self.state["routed"].append(did)
        r = {"design": did, "routable": tr["routable"], "true_hot_patches": tr["hot"], "overflow": tr["overflow"],
             "max_patch_util": tr["max"], "util_map_8x8": "\n".join(" ".join(f"{v:.2f}" for v in row) for row in tr["patches"])}
        return self._log("real_route", {"design": did}, rationale, r, COST["real_route"] if first else 0, seconds=seconds)

    def auto_finish(self, why):
        """The session ended without finish (killed at the time limit, or the agent stopped): submit like finish
        would — the fastest evaluated design not already known to be unroutable — and score it."""
        if self.state["finished"]:
            return self.state["finished"]
        D = self.state["designs"]
        cands = [i for i in self.state["evaluated"] if not D[i].get("failed") and D[i].get("latency")
                 and not (i in self.state["routed"] and D[i].get("true") and not D[i]["true"]["routable"])]
        if cands:
            self.finish(min(cands, key=lambda i: D[i]["latency"]), f"（系統自動交卷：{why}）", auto=True)
        else:
            self._log("finish", {"design": None}, f"（系統自動交卷：{why}）", {"accepted": None, "auto": True})
            self.state["finished"] = {"design": None, "latency": None, "cells": None, "feasible": False, "true": None,
                                      "verified_before_submit": False, "vs_best_of_36": None, "beats_best_of_36": False,
                                      "evaluations": len(self.state["evaluated"]), "routes": len(self.state["routed"]),
                                      "iter_routes": len(self.state["routed"]), "auto_finished": True, "vtime_min": self.vtime_min(),
                                      "new_designs": sum(1 for v in D.values() if v["source"] == "live")}
            self._save()
        return self.state["finished"]

    def finish(self, design, reason="", auto=False):
        if self.state["finished"]:
            return {"error": "session already finished"}
        did = str(design).strip()
        if did not in self.state["designs"] or self.state["designs"][did].get("failed"):
            return self._log("finish", {"design": did}, reason, {"error": f"只能交出 evaluate 成功的設計：{[k for k, v in self.state['designs'].items() if not v.get('failed')]}"})
        verified = did in self.state["routed"]
        vt = self.vtime_min()
        self._log("finish", {"design": did}, reason, {"accepted": did, "verified_before_submit": verified, "auto": auto})
        tr, seconds = self._route(did)                       # scoring only: the agent never sees this
        d = self.state["designs"][did]
        hls, _ = hls_report(Path(d["run"]))
        cells, _ = cells_area(Path(d["run"]))
        ref = self.state["reference"] or {}
        best = (ref.get("best_of_36") or {}).get("latency")
        lat = hls.get("latency")
        self.state["finished"] = {
            "design": did, "directives": d["directives"], "util": d["util"], "latency": lat, "cells": cells,
            "verified_before_submit": verified, "true": tr, "feasible": bool(tr and tr["routable"]),
            "vs_best_of_36": round(lat / best - 1, 4) if (lat and best) else None,
            "beats_best_of_36": bool(tr and tr["routable"] and lat and best and lat < best),
            "evaluations": len(self.state["evaluated"]), "routes": len(self.state["routed"]),
            "iter_routes": len([x for x in self.state["routed"] if x != did]), "auto_finished": auto, "vtime_min": vt,
            "new_designs": sum(1 for v in self.state["designs"].values() if v["source"] == "live"),
            "scoring_route_seconds": seconds}
        self._save()
        return {"accepted": did, "verified_before_submit": verified}


def selftest():
    """Run one design that is NOT in the dataset through the real flow (place, predict, trace, route)."""
    import tempfile
    global LIVE_RUNS
    LIVE_RUNS = Path(tempfile.mkdtemp(prefix="selftest_", dir=LIVE_RUNS.parent))     # really run it, not the copy of an earlier test
    s = LiveSession("gemm", "rv_trace", out_dir=tempfile.mkdtemp(), agent="selftest")
    r = s.evaluate(["set_directive_pipeline -II 1 gemm/col", "set_directive_array_partition -type cyclic -factor 8 -dim 2 gemm A",
                    "set_directive_array_partition -type cyclic -factor 8 -dim 1 gemm B"], 0.7, "selftest")
    print(json.dumps({k: r.get(k) for k in ("design", "error", "hls", "loops", "cells")}, ensure_ascii=False))
    if "error" in r:
        raise SystemExit("SELFTEST FAILED at evaluate; see " + s.state["designs"].get("d1", {}).get("run", "?"))
    print("prediction:", r.get("routevision", {}).get("predicted_hot_patches"), "hot patches;",
          "trace:", (r.get("hotspot_trace") or {}).get("locations", [])[:2] if isinstance(r.get("hotspot_trace"), dict) else r.get("hotspot_trace"))
    t = s.real_route("d1", "selftest")
    print(json.dumps({k: t.get(k) for k in ("routable", "true_hot_patches", "overflow", "error")}, ensure_ascii=False))
    if "error" in t:
        raise SystemExit("SELFTEST FAILED at real_route; see " + s.state["designs"]["d1"]["run"])
    print("memory:", (Path(s.state["designs"]["d1"]["run"]) / "mem_peak.txt").read_text().strip().replace("\n", ", "), f"(limit {MEM_LIMIT_GB} GB)")
    print("SELFTEST OK (flow", s.state["flow_seconds"], "s)")
    shutil.rmtree(LIVE_RUNS, ignore_errors=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
