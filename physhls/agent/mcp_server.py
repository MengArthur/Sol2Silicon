"""MCP server: the HLS optimisation tools the agent (Claude Code) calls.

Experiment mode (used by run_claude.py): RV_SESSION=<config.json> fixes kernel, information level and
objective; the agent cannot change them. Interactive mode (no RV_SESSION, e.g. in a Claude Code chat):
call start_session first, with any objective in natural language.

    python physhls/agent/mcp_server.py        (stdio; Claude Code starts it from .mcp.json or --mcp-config)
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mcp.server.fastmcp import FastMCP     # noqa: E402

from common import OBJECTIVES, load_json   # noqa: E402
from env import Session, db                 # noqa: E402

mcp = FastMCP("routevision-hls")
S = {"s": None}
CFG = os.environ.get("RV_SESSION")
if CFG:
    c = load_json(CFG)
    S["s"] = Session(c["kernel"], c["level"], c["objective"], c.get("objective_text"), c.get("max_evaluations", 8),
                     agent=c.get("agent", "claude-code"), tag=c.get("tag", ""), sid=c.get("session"),
                     assist=c.get("assist", ()))


def need():
    if S["s"] is None:
        raise ValueError("no session yet: call start_session first")
    return S["s"]


@mcp.tool()
def start_session(kernel: str, objective: str, information_level: str = "rv_trace", max_evaluations: int = 8) -> dict:
    """Start an optimisation session (interactive mode only). kernel: one of list_kernels();
    objective: the optimisation goal in natural language (Chinese or English);
    information_level: hls | rv | rv_trace."""
    if CFG:
        return {"error": "this session was fixed by the experimenter; call get_task"}
    obj = next((k for k, v in OBJECTIVES.items() if v["text"] == objective or k == objective), None)
    S["s"] = Session(kernel, information_level, obj or "custom", None if obj else objective, max_evaluations,
                     agent="claude-code (interactive)")
    return {"session": S["s"].sid, "next": "call get_task"}


@mcp.tool()
def list_kernels() -> dict:
    """Kernels available in the design-space database and whether RouteVision saw them in training."""
    return {k: {"designs": len(v["designs"]), "seen_in_training": v["seen_in_training"]} for k, v in db()["kernels"].items()}


@mcp.tool()
def get_task() -> dict:
    """The task: kernel C source (with line numbers), the pragma sets and placement utilisations you can choose,
    the objective, the rules and budget, and what information evaluate returns at this information level."""
    return need().task()


@mcp.tool()
def evaluate(pragma: str, util: float, rationale: str) -> dict:
    """Run HLS + synthesis + placement for one pragma set at one placement utilisation. Returns the HLS report
    (latency in cycles, II, DSP/FF/LUT/BRAM), cell count and area, and, depending on the information level,
    RouteVision's predicted congestion and the C lines behind predicted hotspots.
    rationale: why you chose this configuration now (it is logged and shown to the user)."""
    return need().evaluate(pragma, util, rationale)


@mcp.tool()
def real_route(pragma: str, util: float, rationale: str) -> dict:
    """Run the real (slow, expensive) routing of an evaluated configuration and get its TRUE congestion:
    overflow, true hotspot count and 8x8 utilisation map. rationale: why verification is worth the cost here."""
    return need().real_route(pragma, util, rationale)


@mcp.tool()
def finish(pragma: str, util: float, reason: str) -> dict:
    """Submit the final configuration (must have been evaluated) and stop. reason: why this one, and why you
    stop now instead of trying more configurations."""
    return need().finish(pragma, util, reason)


if __name__ == "__main__":
    mcp.run()
