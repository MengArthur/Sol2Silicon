"""MCP server (stdio) for the real closed loop (live.py). No third-party MCP package needed, so it runs in the
server's physhls-train Python as is. RV_SESSION=<config.json> fixes kernel, information level and objective.

Tools: get_task, evaluate(directives, util, rationale), real_route(design, rationale), finish(design, reason)
"""
import json
import os
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import load_json        # noqa: E402
from live import LIVE_SESSIONS, LiveSession   # noqa: E402

TOOLS = [
    {"name": "get_task",
     "description": "The task: kernel C source (with line numbers), loop labels and arrays you can put directives on, the "
                    "directive syntax, the objective, the rules and the evaluation budget.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "evaluate",
     "description": "Write your own Vitis HLS directives and really run Vitis HLS -> Yosys synthesis -> OpenROAD placement "
                    "(0.5-5 minutes). Returns the HLS report (latency, interval, DSP/FF/LUT/BRAM, per-loop trip count / "
                    "latency / achieved II, warnings), cell count and, depending on the information level, RouteVision's "
                    "predicted congestion and the C lines behind the predicted hotspots. Returns a design id (d1, d2, ...).",
     "inputSchema": {"type": "object", "properties": {
         "directives": {"type": "array", "items": {"type": "string"},
                        "description": "Vitis HLS Tcl directives, one per item, e.g. 'set_directive_pipeline -II 1 gemm/col'. Empty list = no directives."},
         "util": {"type": "number", "description": "placement utilisation 0.55-0.85"},
         "rationale": {"type": "string", "description": "why this design now (logged and shown to the user)"}},
         "required": ["directives", "util", "rationale"]}},
    {"name": "real_route",
     "description": "Really run global routing on an evaluated design's placement and get its TRUE congestion: routable, "
                    "overflow, true hotspot count and 8x8 utilisation map. Expensive.",
     "inputSchema": {"type": "object", "properties": {
         "design": {"type": "string", "description": "design id from evaluate, e.g. d3"},
         "rationale": {"type": "string", "description": "why verification is worth the cost here"}},
         "required": ["design", "rationale"]}},
    {"name": "finish",
     "description": "Submit the final design (must have been evaluated successfully) and stop.",
     "inputSchema": {"type": "object", "properties": {
         "design": {"type": "string"},
         "reason": {"type": "string", "description": "why this design, and why you stop now"}},
         "required": ["design", "reason"]}},
]

c = load_json(os.environ["RV_SESSION"])
_saved = LIVE_SESSIONS / f"{c.get('session')}.json"
if c.get("session") and _saved.exists():      # this server died and Claude Code started it again: go on with the same session
    S = LiveSession.load(_saved)
    S.state["reconnects"] = S.state.get("reconnects", 0) + 1
    S._save()
else:
    S = LiveSession(c["kernel"], c["level"], c.get("objective", "min_latency"), c.get("objective_text"),
                    c.get("max_evaluations", 12), agent=c.get("agent", "claude-code"), tag=c.get("tag", ""), sid=c.get("session"),
                    assist=c.get("assist", ()), group=c.get("group", ""), budget_min=c.get("budget_min", 120), soft_min=c.get("soft_min", 100))


def call(name, a):
    if name == "get_task":
        return S.task()
    if name == "evaluate":
        return S.evaluate(a.get("directives", []), a.get("util"), a.get("rationale", ""))
    if name == "real_route":
        return S.real_route(a.get("design", ""), a.get("rationale", ""))
    if name == "finish":
        return S.finish(a.get("design", ""), a.get("reason", ""))
    raise ValueError(f"unknown tool {name}")


def reply(i, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": i}
    if error is not None:
        msg["error"] = {"code": -32601, "message": error}
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            m = json.loads(line)
        except json.JSONDecodeError:
            continue
        method, i = m.get("method"), m.get("id")
        if i is None:                                   # notification
            continue
        if method == "initialize":
            reply(i, {"protocolVersion": m.get("params", {}).get("protocolVersion", "2024-11-05"),
                      "capabilities": {"tools": {}}, "serverInfo": {"name": "routevision-live", "version": "1.0"}})
        elif method == "tools/list":
            reply(i, {"tools": TOOLS})
        elif method == "tools/call":
            p = m.get("params", {})
            try:
                out = call(p.get("name"), p.get("arguments") or {})
                reply(i, {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=1)}],
                          "isError": isinstance(out, dict) and "error" in out and len(out) <= 3})
            except Exception as e:
                (Path(S.path).with_suffix(".error.txt")).write_text(traceback.format_exc())
                reply(i, {"content": [{"type": "text", "text": f"tool error: {type(e).__name__}: {e}"}], "isError": True})
        elif method == "ping":
            reply(i, {})
        else:
            reply(i, error=f"method not found: {method}")


if __name__ == "__main__":
    main()
