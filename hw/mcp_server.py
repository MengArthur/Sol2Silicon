"""MCP server of the hardware-acceleration subsystem.

Any MCP client (the inspection system's web app, Claude Code, Claude Desktop) can:
  - accelerate a kernel with the RouteVision HLS Agent (final workflow): accelerate_kernel / accelerator_status
    mode "cached" = a real closed-loop run that already went through the flow (instant),
    mode "live"   = start a real run (only where the agent service runs on the EDA server; 30-120 min)
    The agent service is physhls/agent/web/server.py, reached at RV_AGENT_URL (default http://127.0.0.1:5050).
The midterm tools below (analytic model of the old edgecls flow) are kept for reference:
  - read the design space of the accelerator
  - evaluate one HLS configuration through HLS -> Yosys -> OpenROAD -> RouteVision
  - run the whole closed-loop optimisation
  - read earlier runs

  python hw/mcp_server.py                 # stdio transport (default; a client starts it as a subprocess)
  python hw/mcp_server.py --http 8765     # streamable HTTP on port 8765
Set SOLAR_DRY_RUN=1 to answer with the analytic model when the EDA tools are not available.
"""
import json
import os
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "agent"))
import optimize as opt          # noqa: E402
import space                    # noqa: E402

port = int(sys.argv[sys.argv.index("--http") + 1]) if "--http" in sys.argv else None
mcp = FastMCP("solar-accelerator", **({"port": port, "host": "0.0.0.0"} if port else {}))
DRY = os.environ.get("SOLAR_DRY_RUN") == "1"


def _model():
    p = opt.HW_ROOT / "edge" / "edge_model.json"
    if not p.exists():
        return None
    m = json.loads(p.read_text())
    return {k: m[k] for k in ("H", "W", "C1", "C2", "K", "params", "threshold", "report") if k in m}


RV_URL = os.environ.get("RV_AGENT_URL", "http://127.0.0.1:5050")
PUBLIC_URL = os.environ.get("RV_PUBLIC_URL", RV_URL)      # the address the user's browser uses (e.g. an SSH tunnel)


def _rv(path, body=None):
    # http.client without "Connection: close": urllib always sends it, and on Windows a large waitress reply
    # then sometimes ends in a connection reset after ~19 s.
    import http.client
    from urllib.parse import urlsplit
    u = urlsplit(RV_URL)
    conn = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=60)
    try:
        conn.request("POST" if body is not None else "GET", (u.path.rstrip("/") + path),
                     body=json.dumps(body).encode() if body is not None else None,
                     headers={"Content-Type": "application/json", "User-Agent": "solar-mcp/1"})
        r = conn.getresponse()
        raw = r.read().decode("utf-8")
    except Exception as e:
        return {"error": f"RouteVision HLS Agent 服務沒有回應（{RV_URL}）：{e}"}
    finally:
        conn.close()
    try:
        return json.loads(raw)
    except ValueError:
        return {"error": f"RouteVision HLS Agent 服務錯誤 {r.status}"}


@mcp.tool()
def accelerate_kernel(kernel: str = "edgecls", mode: str = "cached") -> dict:
    """Generate an HLS accelerator for a kernel with the RouteVision HLS Agent (Haiku + RouteVision prediction with a
    confidence gate + tracing to C lines; the submitted design is always checked with real global routing).
    mode: "cached" returns a real run that already went through the flow (instant);
          "live" starts a real run on the EDA server (30-120 minutes) and returns its session id.
    Returns the session id, the page to watch it, and the result summary when it is finished."""
    if mode not in ("cached", "live"):
        return {"error": 'mode must be "cached" or "live"'}
    if mode == "cached":
        k = _rv(f"/api/p/kernel/{kernel}")
        if k.get("error"):
            return k
        if not k.get("demos"):
            return {"error": f"{kernel} 還沒有快取紀錄，請用 mode=live"}
        d = k["demos"][0]
        return {"mode": mode, "kernel": kernel, "session": d["session"], "summary": d, "url": f"{PUBLIC_URL}/?k={kernel}&s={d['session']}"}
    r = _rv("/api/p/run", {"kernel": kernel})
    if r.get("error"):
        return r
    return {"mode": mode, "kernel": kernel, "session": r["session"], "url": f"{PUBLIC_URL}/?k={kernel}&s={r['session']}"}


@mcp.tool()
def accelerator_status(session: str) -> dict:
    """Progress or result of an accelerate_kernel session: running, steps so far, the last step, and (when finished)
    the submitted design's latency, speed-up over no pragma, cells and whether real routing confirmed it."""
    s = _rv(f"/api/p/session/{session}")
    if s.get("error") or s.get("starting"):
        return s
    steps = [x for x in s.get("steps", []) if x["tool"] != "get_task"]
    last = steps[-1] if steps else None
    return {"session": session, "kernel": s["kernel"], "running": bool(s.get("running") or not s.get("finished")),
            "steps": len(steps), "last_step": {"tool": last["tool"], "rationale": last.get("rationale", "")[:300]} if last else None,
            "result": s.get("summary") if s.get("finished") else None, "workflow": s.get("workflow")}


@mcp.tool()
def accelerator_package(session: str) -> dict:
    """Where to download the design package (zip) of a finished accelerate_kernel session: C source, the chosen HLS
    directives, scripts to rebuild the RTL and the layout, HLS / synthesis / routing reports, congestion maps and the
    agent's decisions."""
    s = _rv(f"/api/p/session/{session}")
    if s.get("error") or s.get("starting"):
        return s
    if not s.get("finished"):
        return {"error": "這個 session 還沒交出設計", "session": session}
    return {"session": session, "kernel": s["kernel"], "url": f"{PUBLIC_URL}/api/p/design/{session}.zip",
            "result": s.get("summary")}


@mcp.tool()
def describe_design_space() -> dict:
    """The accelerator kernel, its tunable HLS knobs with allowed values, and the model it implements."""
    return {**space.DESCRIPTION, "base_config": space.BASE, "model": _model(), "clock_ns": opt.CLOCK_NS,
            "dry_run": DRY}


@mcp.tool()
def evaluate_config(conv1_k: int = 1, conv2_k: int = 1, conv2_ic: int = 1, fc_col: int = 1,
                    pipeline: str = "none", partition: int = 1, util: float = 0.7, dry_run: bool = False) -> dict:
    """Run one configuration through HLS, synthesis, placement and RouteVision.
    Returns latency, cell count, area, predicted (and true) routing hot patches, and the C lines behind hot spots.
    Takes minutes with the real flow; dry_run answers instantly from an analytic model (not a measurement)."""
    cfg = {"unroll": {"conv1_k": conv1_k, "conv2_k": conv2_k, "conv2_ic": conv2_ic, "fc_col": fc_col},
           "pipeline": pipeline, "partition": partition, "util": util}
    return opt.evaluate(cfg, dry_run or DRY, _model())


@mcp.tool()
def optimize_accelerator(target_latency_us: float = 2000.0, max_iterations: int = 8, strategy: str = "rule",
                         dry_run: bool = False) -> dict:
    """Closed-loop optimisation: find directives that meet the latency target with no predicted routing hot spot
    at the smallest area. strategy: rule | random | llm. Returns the best configuration and the full history."""
    if strategy not in opt.STRATEGIES:
        return {"error": f"strategy must be one of {list(opt.STRATEGIES)}"}
    lines = []
    res = opt.optimize(target_latency_us, max_iterations, strategy, dry_run or DRY, log=lines.append, model=_model())
    res["log"] = lines
    return res


@mcp.tool()
def list_sessions() -> list:
    """Earlier optimisation sessions (name, strategy, target, whether a feasible design was found)."""
    out = []
    for f in sorted((opt.HW_ROOT / "opt").glob("*.json")):
        d = json.loads(f.read_text())
        b = d.get("best") or {}
        out.append({"session": d["session"], "strategy": d["strategy"], "target_us": d["target_us"],
                    "dry_run": d.get("dry_run"), "evaluated": len(d["history"]), "feasible": b.get("feasible"),
                    "best": b.get("name"), "best_latency_us": b.get("latency_us"), "best_cells": b.get("cells")})
    return out


@mcp.tool()
def get_session(session: str) -> dict:
    """Full history of one optimisation session."""
    f = opt.HW_ROOT / "opt" / f"{Path(session).name}.json"
    return json.loads(f.read_text()) if f.exists() else {"error": f"no session {session}"}


if __name__ == "__main__":
    mcp.run(transport="streamable-http" if port else "stdio")
