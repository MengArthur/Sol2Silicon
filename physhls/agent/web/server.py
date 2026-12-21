"""Web page of the RouteVision HLS agent.

  /      the product page: pick a kernel (six built in, or one the user uploads / types), then
           - quick demo: replay a real closed-loop run that already went through the flow (cached), or
           - real run: start the final workflow on this machine (only where Vitis HLS / OpenROAD are installed,
             i.e. the EDA server; the page says so elsewhere)
  /api/p/design/<session>.zip   download the design package of a finished session (source, directives, scripts, reports)
  /lab   the old experiment page (choose-from-36 runs, comparisons, every real closed-loop session); not linked

    python physhls/agent/web/server.py            # http://127.0.0.1:5050
"""
import argparse
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
from flask import Flask, Response, jsonify, request, send_from_directory

AGENT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AGENT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DB, LEVELS, OBJECTIVES, RESULTS, SESSIONS, load_json, objective_text, oracle, routable, score  # noqa: E402

app = Flask(__name__, static_folder=str(Path(__file__).parent / "static"), static_url_path="/static")


@app.after_request
def small_writes(resp):
    """Send the body in 8 KB pieces. On the user's Windows PC a single local send above ~40 KB stalls ~19 s in 10-30 %
    of the requests (measured 2026-12-11); 8 KB pieces never did."""
    if not resp.direct_passthrough and resp.is_sequence:
        data = resp.get_data()
        if len(data) > 8192:
            resp.response = [data[i:i + 8192] for i in range(0, len(data), 8192)]
            resp.headers["Content-Length"] = str(len(data))
    return resp
app.json.ensure_ascii = False
app.json.sort_keys = False
_db = {"designs": None, "maps": None}
RUNNING = {}


def designs():
    if _db["designs"] is None:
        _db["designs"] = load_json(DB / "designs.json")
        _db["maps"] = np.load(DB / "maps.npz")
    return _db["designs"]


def heat(kernel, did, which):
    designs()
    key = f"{kernel}/{did}/{which}"
    if key not in _db["maps"].files:
        return None
    return np.round(_db["maps"][key].astype(np.float32), 2).tolist()


def transcript_notes(path):
    """Assistant text between tool calls (what the agent said while working), in order."""
    notes = []
    if not path.exists():
        return notes
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            for b in ev.get("message", {}).get("content", []):
                if b.get("type") == "text" and b.get("text", "").strip():
                    notes.append({"kind": "text", "text": b["text"].strip()})
                elif b.get("type") == "tool_use":
                    notes.append({"kind": "tool", "name": b.get("name", "").replace("mcp__rv__", "")})
        elif ev.get("type") == "result":
            notes.append({"kind": "result", "text": f"{ev.get('subtype')} · {ev.get('num_turns')} turns"
                                                    f"{' · ' + str(ev.get('result'))[:200] if ev.get('is_error') else ''}"})
    return notes


def summary_row(s):
    f = s.get("finished") or {}
    return {"session": s["session"], "kernel": s["kernel"], "level": s["level"], "objective": s["objective"],
            "agent": s["agent"], "assist": s.get("assist") or [], "tag": s.get("tag", ""), "started": s.get("started"), "design": f.get("design"),
            "success": f.get("feasible"), "regret": f.get("regret"), "evals": len(s["evaluated"]),
            "routes": len(s["routed"]), "cost": s["cost"], "running": s["session"] in RUNNING}


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/lab")
def lab():
    return send_from_directory(app.static_folder, "lab.html")


@app.get("/api/meta")
def meta():
    db = designs()
    return jsonify(levels=LEVELS, objectives={k: v["text"] for k, v in OBJECTIVES.items()},
                   kernels={k: {"designs": len(v["designs"]), "seen_in_training": v["seen_in_training"], "model": v["model"],
                                "quality": v["prediction_quality"]} for k, v in db["kernels"].items()},
                   rule=db["rule"])


@app.get("/api/sessions")
def sessions():
    out = []
    for f in sorted(SESSIONS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            s = load_json(f)
        except ValueError:
            continue
        if "steps" in s:
            out.append(summary_row(s))
    return jsonify(out)


@app.get("/api/session/<sid>")
def session(sid):
    f = SESSIONS / f"{Path(sid).name}.json"
    if not f.exists():
        return jsonify(error="no such session"), 404
    s = load_json(f)
    k = designs()["kernels"][s["kernel"]]
    by_id = {d["id"]: d for d in k["designs"]}
    prev = None
    for st in s["steps"]:
        did = (st.get("result") or {}).get("design")
        if st["tool"] in ("evaluate", "real_route") and did in by_id and "error" not in st["result"]:
            d = by_id[did]
            st["directives"] = d["directives"]
            if st["tool"] == "evaluate":
                st["pred_map"] = heat(s["kernel"], did, "pred") if s["level"] != "hls" else None
                if prev is not None:
                    a, b = set(by_id[prev]["directives"]), set(d["directives"])
                    st["diff"] = {"from": prev, "removed": sorted(a - b), "added": sorted(b - a),
                                  "util": [by_id[prev]["util"], d["util"]]}
                prev = did
            else:
                st["true_map"] = heat(s["kernel"], did, "true")
    out = dict(s)
    out["notes"] = transcript_notes(SESSIONS / (s.get("transcript") or f"{s['session']}.transcript.jsonl"))
    out["running"] = s["session"] in RUNNING
    if s.get("finished") and s["objective"] in OBJECTIVES:
        # the design space with the TRUE results, shown only after the session ended
        out["space"] = [{"id": d["id"], "latency": d["hls"]["latency"], "cells": d["cells"], "true_hot": d["true"]["hot"],
                         "routable": routable(d["true"]), "feasible": score(s["objective"], d, k["designs"])[0],
                         "evaluated": d["id"] in s["evaluated"]} for d in k["designs"]]
        out["oracle"] = oracle(s["objective"], k["designs"])["id"]
    return jsonify(out)


@app.get("/api/summary")
def summary():
    p = RESULTS / "summary.json"
    return jsonify(load_json(p) if p.exists() else {})


# ---- real closed loop (live.py): the agent wrote its own directives and every evaluate ran the real flow on the
#      EDA server. These sessions are replayed here; they cannot be started from this page (no Vitis HLS / OpenROAD).
LIVE = AGENT / "sessions_live"


def util_map(text):
    """'0.06 0.41 ...\\n...' (8x8 text the tools return) -> list of lists."""
    try:
        return [[float(v) for v in row.split()] for row in str(text).strip().splitlines()]
    except ValueError:
        return None


def live_row(s):
    f, ref = s.get("finished") or {}, (s.get("reference") or {})
    return {"session": s["session"], "kernel": s["kernel"], "level": s["level"], "agent": s["agent"], "started": s.get("started"),
            "latency": f.get("latency"), "feasible": f.get("feasible"), "vs_best36": f.get("vs_best_of_36"),
            "best36": (ref.get("best_of_36") or {}).get("latency"), "base": (ref.get("base@65") or {}).get("latency"),
            "cells": f.get("cells"), "best36_cells": (ref.get("best_of_36") or {}).get("cells"),
            "base_cells": (ref.get("base@65") or {}).get("cells"), "best36_id": (ref.get("best_of_36") or {}).get("id"),
            "true_hot": (f.get("true") or {}).get("hot"), "util": f.get("util"), "evals": len(s.get("evaluated", [])),
            "routes": len(s.get("routed", [])), "flow_min": round((s.get("flow_seconds") or 0) / 60, 1)}


_PARSED = {}                     # file -> (mtime, session): the product page asks for the list often


def live_sessions_all():
    out = []
    for f in sorted(LIVE.glob("*.json")):
        try:
            mt = f.stat().st_mtime_ns
            if _PARSED.get(f, (None,))[0] != mt:
                _PARSED[f] = (mt, load_json(f))
            s = _PARSED[f][1]
        except (ValueError, OSError):
            continue
        if "steps" in s and s.get("finished") and not s.get("fake"):
            out.append(s)
    return out


@app.get("/api/live/sessions")
def live_sessions():
    order = ["gemm", "hist", "fft", "stencil", "fir", "edgecls"]
    rows = [live_row(s) for s in live_sessions_all()]
    rows.sort(key=lambda r: (r["agent"], order.index(r["kernel"]) if r["kernel"] in order else 99, r["level"]))
    return jsonify(rows)


@app.get("/api/live/session/<sid>")
def live_session(sid):
    f = LIVE / f"{Path(sid).name}.json"
    if not f.exists():
        return jsonify(error="no such session"), 404
    s = load_json(f)
    prev = None
    for st in s["steps"]:
        r = st.get("result") or {}
        if st["tool"] == "evaluate" and "error" not in r and r.get("directives") is not None:
            rv_ = r.get("routevision") or {}
            st["pred_map"] = (rv_.get("patches") or util_map(rv_.get("util_map_8x8"))) if rv_ else None
            if prev is not None:
                a, b = set(prev["directives"]), set(r["directives"])
                st["diff"] = {"from": prev["design"], "removed": sorted(a - b), "added": sorted(b - a), "util": [prev["util"], r["util"]]}
            prev = r
        elif st["tool"] == "real_route" and "error" not in r:
            st["true_map"] = util_map(r.get("util_map_8x8"))
    out = dict(s)
    out["notes"] = transcript_notes(LIVE / (s.get("transcript") or f"{s['session']}.transcript.jsonl"))
    return jsonify(out)


@app.get("/api/live/summary")
def live_summary():
    p = RESULTS / "live_summary.json"
    return jsonify(load_json(p) if p.exists() else {})


@app.post("/api/run")
def run():
    b = request.get_json(silent=True) or {}
    kernel, level = b.get("kernel"), b.get("level", "rv_trace")
    if kernel not in designs()["kernels"] or level not in LEVELS:
        return jsonify(error="bad kernel or level"), 400
    sid = time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
    cmd = [sys.executable, str(AGENT / "run_claude.py"), "--kernels", kernel, "--levels", level, "--sid", sid]
    if b.get("custom"):
        cmd += ["--custom", b["custom"]]
    else:
        obj = b.get("objective", "min_latency")
        if obj not in OBJECTIVES:
            return jsonify(error="bad objective"), 400
        cmd += ["--objectives", obj]
    if b.get("model"):
        cmd += ["--model", b["model"]]
    assist = [x for x in (b.get("assist") or []) if x in ("skill4", "rag2", "compact")]
    if assist:
        cmd += ["--assist", *assist]
    log = open(SESSIONS / f"{sid}.runner.log", "w", encoding="utf-8")
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, cwd=str(AGENT.parents[1]))
    RUNNING[sid] = p
    threading.Thread(target=lambda: (p.wait(), RUNNING.pop(sid, None), log.close()), daemon=True).start()
    return jsonify(session=sid)


@app.get("/api/runlog/<sid>")
def runlog(sid):
    f = SESSIONS / f"{Path(sid).name}.runner.log"
    return jsonify(text=f.read_text(encoding="utf-8", errors="ignore")[-3000:] if f.exists() else "",
                   running=sid in RUNNING)


@app.get("/api/objective_text")
def obj_text():
    k = designs()["kernels"].get(request.args.get("kernel", ""))
    o = request.args.get("objective", "min_latency")
    return jsonify(text=objective_text(o, k["designs"]) if k and o in OBJECTIVES else "")


# ==================================================================================================== product API
# The workflow: Haiku + RouteVision prediction with the confidence gate + tracing to C lines.
# The submitted design is always checked with real global routing.
import live                                   # noqa: E402  (imports numpy only; torch is loaded when predicting)

BUILTIN = ["gemm", "hist", "fft", "stencil", "fir", "edgecls"]
TITLES = {"gemm": "GEMM 矩陣乘法", "hist": "Histogram 直方圖", "fft": "FFT", "stencil": "Stencil 3×3 卷積",
          "fir": "FIR 濾波器", "edgecls": "CNN 加速器（太陽能板 IR 分類器 edgecls）"}
CUSTOM = Path(__file__).parent / "custom_kernels.json"     # kernels the user added: {name: {"title", "added"}}
DEMOS = Path(__file__).parent / "demos.json"               # optional hand-picked demo sessions: {kernel: [session id]}
FINAL = {"group": "B", "level": "rv_trace", "model": "haiku", "effort": "medium"}
WEB_RUNS = {}                                             # session id -> thread


def customs():
    return load_json(CUSTOM) if CUSTOM.exists() else {}


def live_available():
    """Real runs need the flow (Vitis HLS, Yosys, OpenROAD) and the claude CLI: the EDA server."""
    if os.environ.get("RV_LIVE") == "0":
        return False, "已用 RV_LIVE=0 關閉"
    if not (live.FLOW_ROOT / "server" / "live_flow.sh").exists() or not Path(os.environ.get("VITIS_SETTINGS", "/tools/Xilinx/Vitis_HLS/2024.1/settings64.sh")).exists():
        return False, "這台電腦沒有 Vitis HLS／OpenROAD：真的跑要在 EDA 伺服器上開這個網頁"
    try:
        import run_live
        run_live.claude_bin()
    except SystemExit:
        return False, "伺服器上找不到 claude CLI（要先安裝並登入）"
    return True, ""


def workflow_of(s):
    a, lv = s.get("agent", ""), s.get("level")
    g = s.get("group") or ""
    if g == FINAL["group"]:
        return 0, "Haiku＋RouteVision 預測＋溯源"
    if g:                                     # the other experiment groups are not shown on the product page
        return None, None
    if "haiku" in a and a.endswith("/explore") and lv == "rv_trace":
        return 1, "Haiku＋預測＋溯源（較早的設定）"
    if lv == "rv_trace" and "haiku" in a:
        return 2, "Haiku＋預測＋溯源（舊提示）"
    if lv == "rv_trace" and a.startswith("claude-code"):
        return 3, "Sonnet＋預測＋溯源"
    return None, None


def base_latency(s):
    ref = (s.get("reference") or {}).get("base@65") or {}
    if ref.get("latency"):
        return ref["latency"]
    for st in s.get("steps", []):
        r = st.get("result") or {}
        if st["tool"] == "evaluate" and "error" not in r and r.get("hls") and (st.get("args") or {}).get("directives") == []:
            return r["hls"].get("latency")
    return None


def product_row(s):
    f = s.get("finished") or {}
    base = base_latency(s)
    rank, wf = workflow_of(s)
    return {"session": s["session"], "kernel": s["kernel"], "workflow": wf, "started": s.get("started"),
            "latency": f.get("latency"), "base": base, "speedup": round(base / f["latency"], 1) if base and f.get("latency") else None,
            "cells": f.get("cells"), "routable": f.get("feasible"), "true_hot": (f.get("true") or {}).get("hot"),
            "evals": f.get("evaluations", len(s.get("evaluated", []))), "routes": f.get("routes", len(s.get("routed", []))),
            "auto": f.get("auto_finished"), "finished": bool(f), "primary": rank == 0, "running": s["session"] in WEB_RUNS and WEB_RUNS[s["session"]].is_alive()}


def demo_sessions(kernel):
    picked = (load_json(DEMOS) if DEMOS.exists() else {}).get(kernel)
    rows = []
    for s in live_sessions_all():
        if s["kernel"] != kernel or s.get("aborted") or str(s.get("tag", "")).startswith("web"):
            continue
        rank, wf = workflow_of(s)
        if picked is not None:
            if s["session"] in picked:
                rows.append((picked.index(s["session"]), s))
        elif rank is not None:
            f = s["finished"]
            rows.append(((rank, not f.get("feasible"), f.get("latency") or 1e12), s))
    rows.sort(key=lambda x: x[0])
    if picked is None and rows:                # only the best workflow that has records (all repeats of it, up to 5)
        rows = [r for r in rows if r[0][0] == rows[0][0][0]]
    return [product_row(s) for _, s in rows[:5]]


@app.get("/api/p/info")
def p_info():
    ok, why = live_available()
    ks = [{"name": k, "title": TITLES[k], "builtin": True} for k in BUILTIN] + \
         [{"name": k, "title": v.get("title") or k, "builtin": False} for k, v in customs().items()]
    for k in ks:
        k["demos"] = len(demo_sessions(k["name"]))
    return jsonify(kernels=ks, live=ok, live_note=why, workflow=FINAL)


@app.get("/api/p/kernel/<name>")
def p_kernel(name):
    name = Path(name).name
    if not (live.KERNELS / f"{name}.cpp").exists():
        return jsonify(error="沒有這個 kernel"), 404
    f = live.source_facts(name)
    return jsonify(name=name, title=TITLES.get(name) or customs().get(name, {}).get("title") or name,
                   source="\n".join(f"{i:3d}| {l}" for i, l in enumerate(f["lines"], 1)),
                   loops={k: v for k, v in f["labels"].items()}, arrays={k: v["decl"] for k, v in f["arrays"].items()},
                   demos=demo_sessions(name))


@app.post("/api/p/kernel")
def p_add_kernel():
    """A new kernel typed or uploaded by the user. It must be ONE synthesizable C/C++ file whose top function has the
    kernel's name; loops that should get directives need a label on its own line; arrays need fixed sizes."""
    b = request.get_json(silent=True) or {}
    name, src, title = str(b.get("name", "")).strip(), str(b.get("source", "")), str(b.get("title", "")).strip()[:60]
    if not re.fullmatch(r"[a-z][a-z0-9]{1,23}", name):
        return jsonify(error="名稱只能用小寫英文字母和數字（2–24 個字，英文字母開頭，不能有底線）"), 400
    if name in BUILTIN:
        return jsonify(error=f"{name} 是內建 kernel，請換個名稱"), 400
    if not src.strip() or len(src) > 60000:
        return jsonify(error="程式是空的或太長（上限 60,000 字元）"), 400
    if re.search(r'#\s*include\s*"', src):
        return jsonify(error="只支援單一檔案：不能 #include 自己的標頭檔（可以用 <ap_int.h> 等標準標頭）"), 400
    if not re.search(rf"^[^\n;{{}}]*\b{name}\s*\(", src, re.M):
        return jsonify(error=f"找不到頂層函式 {name}(...)：頂層函式名稱要和 kernel 名稱一樣"), 400
    paths = [live.KERNELS / f"{name}.cpp"] + ([live.FLOW_ROOT / "kernels" / f"{name}.cpp"] if live.FLOW_ROOT != live.PHYSHLS else [])
    old = paths[0].read_text(encoding="utf-8") if paths[0].exists() else None
    paths[0].write_text(src.replace("\r\n", "\n"), encoding="utf-8")
    try:
        f = live.source_facts(name)
    except Exception as e:
        f = {"labels": {}, "error": str(e)}
    if not f["labels"]:
        if old is None:
            paths[0].unlink()
        else:
            paths[0].write_text(old, encoding="utf-8")
        if f.get("error"):
            return jsonify(error=f"讀不懂這個程式：{f['error']}"), 400
        same = re.findall(r"^\s*(\w+)\s*:\s*(?:for|while)\b", src, re.M)
        return jsonify(error="找不到迴圈 label：要加 pragma 的迴圈前面要有單獨一行的 label，例如\n  row:\n  for (int i = 0; i < N; i++) {"
                             + (f"\n（{', '.join(same)} 這些 label 和 for 寫在同一行，請把 label 移到上一行）" if same else "")), 400
    for p in paths[1:]:
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(paths[0], p)
    c = customs()
    c[name] = {"title": title or name, "added": time.strftime("%Y-%m-%d %H:%M")}
    CUSTOM.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    return jsonify(name=name, loops=f["labels"], arrays={k: v["decl"] for k, v in f["arrays"].items()})


@app.post("/api/p/run")
def p_run():
    """Start the final workflow on one kernel (real flow). Returns the session id to follow."""
    ok, why = live_available()
    if not ok:
        return jsonify(error=why), 400
    kernel = str((request.get_json(silent=True) or {}).get("kernel", ""))
    if not (live.KERNELS / f"{kernel}.cpp").exists():
        return jsonify(error="沒有這個 kernel"), 400
    for sid, t in list(WEB_RUNS.items()):
        if not t.is_alive():
            WEB_RUNS.pop(sid, None)
    if len(WEB_RUNS) >= 2:
        return jsonify(error="已經有 2 個真實執行在跑，請等其中一個結束"), 429
    import run_live
    from live_assist import GROUPS
    sid = time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
    params = inspect.signature(run_live.one).parameters
    kw = dict(model=FINAL["model"], effort=FINAL["effort"], explore=True, group=FINAL["group"], assist=GROUPS[FINAL["group"]][1])
    if "sid" in params:
        kw["sid"] = sid
    if "tag" in params:
        kw["tag"] = "web"
    t0 = time.time()

    def go():
        try:
            run_live.one(kernel, FINAL["level"], 0, timeout=150 * 60, **kw)
        except SystemExit as e:                    # not logged in / usage limit: keep the message for the page
            (LIVE / f"{sid}.weberror.txt").write_text(str(e), encoding="utf-8")

    th = threading.Thread(target=go, daemon=True)
    th.start()
    if "sid" not in params:                        # older run_live.one: find the session it created
        sid = None
        for _ in range(40):
            time.sleep(0.5)
            new = [p for p in (LIVE / "_cfg").glob("*.json") if not p.name.endswith(".mcp.json") and p.stat().st_mtime >= t0 - 1
                   and load_json(p).get("kernel") == kernel and load_json(p).get("group") == FINAL["group"]]
            if new:
                sid = max(new, key=lambda p: p.stat().st_mtime).stem
                break
        if sid is None:
            return jsonify(error="已啟動，但找不到它的 session（請看伺服器的輸出）"), 500
    WEB_RUNS[sid] = th
    return jsonify(session=sid)


@app.get("/api/p/session/<sid>")
def p_session(sid):
    sid = Path(sid).name
    err = LIVE / f"{sid}.weberror.txt"
    if not (LIVE / f"{sid}.json").exists():
        if err.exists():
            return jsonify(error=err.read_text(encoding="utf-8")), 500
        return jsonify(starting=True, running=sid in WEB_RUNS)
    r = live_session(sid)
    d = r.get_json()
    d["running"] = sid in WEB_RUNS and WEB_RUNS[sid].is_alive()
    d["summary"] = product_row(d)
    d["base"] = base_latency(d)
    d["title"] = TITLES.get(d["kernel"]) or customs().get(d["kernel"], {}).get("title") or d["kernel"]
    d["workflow"] = workflow_of(d)[1]
    for k in ("reference",):
        d.pop(k, None)
    return jsonify(d)


@app.get("/api/p/design/<sid>.zip")
def p_design(sid):
    """Design package (zip) of a finished session: the submitted design, or ?design=dN for another evaluated one.
    C source, directives, scripts to rebuild RTL / layout, reports, congestion maps, the agent's decisions."""
    import design_pack
    f = LIVE / f"{Path(sid).name}.json"
    if not f.exists():
        return jsonify(error="no such session"), 404
    s = load_json(f)
    if not s.get("finished") and not request.args.get("design"):
        return jsonify(error="這個 session 還沒交出設計"), 409
    try:
        name, data = design_pack.build(s, request.args.get("design"))
    except KeyError as e:
        return jsonify(error=e.args[0] if e.args else "no such design"), 404
    return Response(data, mimetype="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5050)
    a = ap.parse_args()
    import socket
    with socket.socket() as c:                     # Windows lets two servers share a port and the OLD one keeps answering
        c.settimeout(1)
        if c.connect_ex(("127.0.0.1", a.port)) == 0:
            raise SystemExit(f"埠 {a.port} 已經有另一個伺服器在跑（可能是舊版）：請先關掉它")
    SESSIONS.mkdir(parents=True, exist_ok=True)
    try:
        designs()
    except FileNotFoundError as e:             # only the old /lab page needs the 36-configuration database
        print(f"note: {e.filename} not found: /lab will not work, the product page does", flush=True)
    print(f"RouteVision agent viewer on http://{a.host}:{a.port}", flush=True)
    try:
        if os.name == "nt":          # waitress joins the small pieces again (see small_writes)
            raise ImportError
        from waitress import serve
        serve(app, host=a.host, port=a.port, threads=6)
    except ImportError:
        app.run(host=a.host, port=a.port, threaded=True)


if __name__ == "__main__":
    main()
