"""Design package: everything a user needs to take one accelerator design away and rebuild it.

build(session_dict, design_id=None) -> (file name, zip bytes)

The zip holds the C source, the directives the agent chose, portable scripts for the same flow (Vitis HLS -> Yosys ->
OpenROAD placement / global route, Nangate45), the reports of the real run, the predicted and real congestion maps and
the agent's step-by-step decisions. RTL, netlist and placement are included when the run folder still has them (the
flow deletes the HLS project after placement to save disk; newer runs keep rtl/ and netlist.v.gz).
"""
import io
import json
import re
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE.parent
PHYSHLS = AGENT.parent

REPORTS = ["csynth.xml", "hls.log", "yosys_stat.txt", "openroad_place.log", "openroad_route.log", "mem_peak.txt"]
LAYOUT = ["placed.def", "route.guide", "netlist.v.gz"]
_TEXT = (".tcl", ".log", ".txt", ".xml", ".v", ".sv", ".def", ".guide", ".json", ".md", ".cpp", ".h", ".sh", ".ys")


def _clean(text):
    """No home folders, user or host names of the machine that ran the flow."""
    text = re.sub(r"/home/[^/\s'\"]+/rv_final/work", "<work>", text)
    text = re.sub(r"/home/[^/\s'\"]+", "~", text)
    text = re.sub(r"(?<![\w.])/[^\s'\"<>]*?/(Vitis_HLS|Vivado|Vitis)/", r"<xilinx>/\1/", text)     # tool install folder
    text = re.sub(r"For user '[^']*' on host '[^']*'", "For user '<user>' on host '<host>'", text)
    return text


def _run_dir(run):
    """The run folder of a design on this machine (the session stores the path on the machine that ran it)."""
    import live                                   # imported here: server.py already put physhls/agent on sys.path
    if not run:
        return None
    p = Path(run)
    if p.is_dir():
        return p
    name = Path(str(run).replace("\\", "/")).name
    for base in (live.LIVE_RUNS, live.DATASET_RUNS, PHYSHLS / "live_runs", PHYSHLS / "runs"):
        if (Path(base) / name).is_dir():
            return Path(base) / name
    return None


def _grid_csv(m):
    return "\n".join(",".join(f"{v:.3f}" for v in row) for row in m) + "\n" if m else ""


def _util_map(text):
    try:
        return [[float(v) for v in row.split()] for row in str(text).strip().splitlines()]
    except ValueError:
        return None


def _maps(s, did):
    """Last predicted and real 8x8 routing-utilisation maps of this design, from the session steps."""
    pred = true = None
    for st in s.get("steps", []):
        r = st.get("result") or {}
        if r.get("design") != did or "error" in r:
            continue
        if st["tool"] == "evaluate" and r.get("routevision"):
            rv = r["routevision"]
            pred = rv.get("patches") or _util_map(rv.get("util_map_8x8"))
        elif st["tool"] == "real_route":
            true = _util_map(r.get("util_map_8x8")) or true
    f = s.get("finished") or {}
    if f.get("design") == did and (f.get("true") or {}).get("patches"):
        true = f["true"]["patches"]
    return pred, true


def _design_facts(s, did):
    """Latency / resources / cells of design did, from its last successful evaluate."""
    for st in reversed(s.get("steps", [])):
        r = st.get("result") or {}
        if st["tool"] == "evaluate" and r.get("design") == did and "error" not in r and r.get("hls"):
            return r
    return {}


def _agent_log(s):
    out = [f"# Agent 決策紀錄 / agent decisions — {s.get('kernel')} · session {s.get('session')}", ""]
    for st in s.get("steps", []):
        if st["tool"] == "get_task":
            continue
        r, a = st.get("result") or {}, st.get("args") or {}
        out.append(f"## 第 {st.get('step')} 步 · {st['tool']}" + (f" · {r['design']}" if r.get("design") else ""))
        if st.get("rationale"):
            out += ["", "> " + str(st["rationale"]).replace("\n", "\n> ")]
        if st["tool"] == "evaluate":
            out += ["", f"- util {a.get('util')}", "- directives:"]
            out += [f"  - `{d}`" for d in (r.get("directives") or a.get("directives") or ["（無：Vitis 預設）"])]
            if r.get("error"):
                out.append(f"- 錯誤：{r['error']}")
            else:
                h = r.get("hls") or {}
                out.append(f"- 延遲 {h.get('latency')} cycles · DSP {h.get('DSP')} · FF {h.get('FF')} · LUT {h.get('LUT')} · cells {r.get('cells')}")
                rv = r.get("routevision") or {}
                if rv:
                    out.append(f"- RouteVision 預測熱點 {rv.get('predicted_hot_patches')} · 接近門檻 {rv.get('patches_near_threshold_0.5_0.6')}"
                               f" · 模型分歧 {rv.get('models_disagree_patches')}")
        elif st["tool"] == "real_route":
            if r.get("error"):
                out.append(f"\n- 錯誤：{r['error']}")
            elif r:
                out.append(f"\n- 真實熱點 {r.get('true_hot_patches')} · overflow {r.get('overflow')} · {'可繞' if r.get('routable') else '不可繞'}")
        elif st["tool"] == "finish":
            out.append(f"\n- 交出 {a.get('design') or r.get('accepted')}")
        out.append("")
    return "\n".join(out)


HLS_TCL = """# Vitis HLS: C -> RTL.   vitis_hls -f scripts/hls.tcl   (run from the package folder)
open_project -reset build/hls
set_top {top}
add_files src/{top}.cpp
open_solution -reset sol -flow_target vivado
set_part xc7z020clg400-1
create_clock -period 10
config_compile -pipeline_loops 0
source directives.tcl
csynth_design
exit
"""

RUN_SH = r"""#!/usr/bin/env bash
# Rebuild this design with the same flow the agent used: Vitis HLS -> Yosys -> OpenROAD placement -> global route.
#   VITIS_SETTINGS=/path/to/Vitis_HLS/2024.1/settings64.sh  PLAT=/path/to/OpenROAD-flow-scripts/flow/platforms/nangate45 \
#   bash scripts/run_flow.sh
# Needs vitis_hls, yosys and openroad. Results go to build/ (RTL in build/hls/sol/syn/verilog, layout in build/).
set -eu
cd "$(dirname "$0")/.."
TOP={top}; UTIL={util}
: "${{PLAT:?set PLAT to the nangate45 platform folder of OpenROAD-flow-scripts}}"
YOSYS=${{YOSYS:-yosys}}; OPENROAD=${{OPENROAD:-openroad}}; MAX_LAYER=${{MAX_LAYER:-metal6}}
LIB=$PLAT/lib/NangateOpenCellLibrary_typical.lib
mkdir -p build
[ -n "${{VITIS_SETTINGS:-}}" ] && source "$VITIS_SETTINGS"
vitis_hls -f scripts/hls.tcl
cp build/hls/sol/syn/report/csynth.xml build/
cat > build/synth.ys <<EOF
read_verilog -sv $(ls build/hls/sol/syn/verilog/*.v | tr '\n' ' ')
hierarchy -check -top $TOP
synth -top $TOP -flatten
dfflibmap -liberty $LIB
abc -liberty $LIB
opt_clean -purge
hilomap -singleton -hicell LOGIC1_X1 Z -locell LOGIC0_X1 Z
setundef -zero
splitnets -ports -format _
insbuf -buf BUF_X1 A Z
opt_clean -purge
tee -o build/yosys_stat.txt stat -liberty $LIB
write_verilog -noattr -noexpr -nohex -nodec build/netlist.v
EOF
$YOSYS -q -s build/synth.ys -l build/yosys.log
cd build
export TOP UTIL PLAT MAX_LAYER
$OPENROAD -no_init -exit ../scripts/place.tcl | tee openroad_place.log
$OPENROAD -no_init -exit ../scripts/route.tcl | tee openroad_route.log
echo "done: build/placed.def, build/route.guide"
"""


def build(s, did=None):
    import live
    kernel = s["kernel"]
    f = s.get("finished") or {}
    did = did or f.get("design")
    d = (s.get("designs") or {}).get(did)
    if not d:
        raise KeyError(f"no design {did} in session {s.get('session')}")
    facts = _design_facts(s, did)
    hls = facts.get("hls") or {}
    directives = [x for x in (d.get("directives") or []) if not x.startswith("（")]
    util = d.get("util")
    run = _run_dir(d.get("run"))
    pred, true = _maps(s, did)
    submitted = did == f.get("design")
    routed = [(st.get("result") or {}) for st in s.get("steps", []) if st["tool"] == "real_route"
              and (st.get("result") or {}).get("design") == did and "error" not in (st.get("result") or {})]
    if submitted and f.get("true"):
        true_hot, routable = f["true"].get("hot"), f.get("feasible")
    elif routed:
        true_hot, routable = routed[-1].get("true_hot_patches"), routed[-1].get("routable")
    else:
        true_hot = routable = None
    root = f"{kernel}_{did}_design/"
    buf = io.BytesIO()
    have, missing = [], []
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def put(name, data):
            if isinstance(data, str):
                data = _clean(data).encode("utf-8")
            z.writestr(root + name, data)
            have.append(name)

        src = live.KERNELS / f"{kernel}.cpp"
        text = src.read_text(encoding="utf-8", errors="replace")
        put(f"src/{kernel}.cpp", text)
        for h in re.findall(r'#include\s+"([^"]+)"', text):
            if (live.KERNELS / h).exists():
                put(f"src/{h}", (live.KERNELS / h).read_text(encoding="utf-8", errors="replace"))
        put("directives.tcl", "\n".join(directives) + "\n")
        put("scripts/hls.tcl", HLS_TCL.format(top=kernel))
        put("scripts/run_flow.sh", RUN_SH.format(top=kernel, util=util if util is not None else 0.65))
        for t in ("place.tcl", "route.tcl"):
            p = PHYSHLS / "server" / t
            if p.exists():
                put(f"scripts/{t}", p.read_text(encoding="utf-8"))
        for name in REPORTS:
            p = run / name if run else None
            if p and p.exists():
                put(f"reports/{name}", p.read_text(encoding="utf-8", errors="replace"))
            elif name != "mem_peak.txt":
                missing.append(f"reports/{name}")
        if run and (run / "rtl").is_dir():
            for v in sorted((run / "rtl").glob("*.v")):
                put(f"rtl/{v.name}", v.read_text(encoding="utf-8", errors="replace"))
        else:
            missing.append("rtl/*.v")
        for name in LAYOUT:
            p = run / name if run else None
            if p and p.exists():
                put(f"layout/{name}", p.read_bytes() if name.endswith(".gz") else p.read_text(encoding="utf-8", errors="replace"))
            else:
                missing.append(f"layout/{name}")
        if pred:
            put("congestion/predicted_8x8.csv", _grid_csv(pred))
        if true:
            put("congestion/real_8x8.csv", _grid_csv(true))
        put("agent_log.md", _agent_log(s))
        summary = {"kernel": kernel, "session": s.get("session"), "design": did, "submitted_design": submitted,
                   "workflow": s.get("agent"), "level": s.get("level"), "objective": s.get("objective_text") or s.get("objective"),
                   "util": util, "directives": directives, "latency_cycles": hls.get("latency"), "interval": hls.get("interval"),
                   "DSP": hls.get("DSP"), "FF": hls.get("FF"), "LUT": hls.get("LUT"), "BRAM": hls.get("BRAM"),
                   "cells": facts.get("cells") or d.get("cells"), "area_um2": facts.get("area_um2"),
                   "real_route": {"routable": routable, "hot_patches": true_hot, "rule": "routable = no overflow and <= 4 of 64 patches with utilisation >= 0.6"}
                   if routable is not None else None,
                   "flow": "Vitis HLS 2024.1 (xc7z020, 10 ns) -> Yosys -> OpenROAD placement + global route, Nangate45",
                   "packaged": time.strftime("%Y-%m-%d %H:%M")}
        put("summary.json", json.dumps(summary, ensure_ascii=False, indent=1))
        put("README.md", _readme(summary, have + ["README.md"], missing))
    return f"{kernel}_{did}_design.zip", buf.getvalue()


def _readme(sm, have, missing):
    rr = sm.get("real_route") or {}
    lines = [
        f"# {sm['kernel']} 加速器設計包 / accelerator design package", "",
        f"由 RouteVision HLS Agent 產生（session `{sm['session']}`，設計 `{sm['design']}`"
        + ("，也就是 Agent 最後交出的設計）。" if sm["submitted_design"] else "）。"), "",
        "| 項目 | 值 |", "| --- | --- |",
        f"| 延遲 latency | {sm.get('latency_cycles')} cycles（10 ns 時脈） |",
        f"| DSP / FF / LUT / BRAM | {sm.get('DSP')} / {sm.get('FF')} / {sm.get('LUT')} / {sm.get('BRAM')} |",
        f"| 標準元件數 cells（Nangate45） | {sm.get('cells')} |",
        f"| 面積 area | {sm.get('area_um2')} µm² |",
        f"| 擺放使用率 util | {sm.get('util')} |",
    ]
    if rr:
        lines.append(f"| 真實繞線 real global route | {'可繞 routable' if rr.get('routable') else '不可繞 NOT routable'}（熱點 {rr.get('hot_patches')} / 上限 4） |")
    got = lambda prefix: any(h.startswith(prefix) for h in have)
    lines += ["", "## 內容 / contents", "",
              "- `src/` C/C++ 原始碼（頂層函式 = kernel 名稱）",
              "- `directives.tcl` Agent 選的 Vitis HLS directive（pragma），一行一個",
              "- `scripts/hls.tcl` 用 Vitis HLS 產生 RTL；`scripts/run_flow.sh` 整條流程（HLS → Yosys → OpenROAD 擺放 → global route）"]
    if got("reports/"):
        lines.append("- `reports/` 這次真實執行的報告：`csynth.xml`（HLS 延遲與資源）、`yosys_stat.txt`（元件數與面積）、OpenROAD 紀錄")
    if got("rtl/"):
        lines.append("- `rtl/` Vitis HLS 產生的 Verilog RTL")
    if got("layout/"):
        lines.append("- `layout/` 合成後的 netlist（gzip）、擺放結果 `placed.def`、繞線 `route.guide`")
    if got("congestion/"):
        lines.append("- `congestion/` RouteVision 預測與真實繞線的 8×8 使用率圖（CSV，≥ 0.6 為熱點）")
    lines += ["- `agent_log.md` Agent 每一步的理由、directive 與結果",
              "- `summary.json` 上面這些數字（機器可讀）", "",
              "## 重新產生 RTL 與版圖 / rebuild", "",
              "```bash", "# 只要 RTL（Verilog）：", "vitis_hls -f scripts/hls.tcl          # -> build/hls/sol/syn/verilog/*.v", "",
              "# 整條流程（需要 Vitis HLS、Yosys、OpenROAD 與 Nangate45 平台檔）：",
              "VITIS_SETTINGS=/path/to/Vitis_HLS/2024.1/settings64.sh \\",
              "PLAT=/path/to/OpenROAD-flow-scripts/flow/platforms/nangate45 \\",
              "bash scripts/run_flow.sh", "```", "",
              "設定與 Agent 執行時相同：xc7z020clg400-1、10 ns、`config_compile -pipeline_loops 0`，擺放用上表的 util。", ""]
    if missing:
        lines += ["## 這份包沒有的檔案 / not in this package", "",
                  "打包的這台電腦上沒有下列檔案（它們留在跑流程的 EDA 伺服器上；較早的執行在擺放後也會刪掉 HLS 專案以節省空間）。"
                  "在 EDA 伺服器上開網頁下載，或用上面的指令重新產生：", ""]
        lines += [f"- `{m}`" for m in missing] + [""]
    lines += ["## 檔案清單 / files", ""] + [f"- `{h}`" for h in sorted(set(have))] + [""]
    return "\n".join(lines)
