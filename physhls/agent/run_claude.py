"""Run the Claude Code agent headless (your own Claude Code login, no API key) on a grid of experiments.

Each run starts a fresh `claude -p` with ONLY this project's MCP tools (no shell, no file access), with the
kernel, information level and objective fixed by the experimenter (the agent cannot see or change them).
The tool log goes to physhls/agent/sessions/<id>.json, the full transcript to sessions/<id>.transcript.jsonl.

  python physhls/agent/run_claude.py --levels hls rv rv_trace --kernels gemm hist --objectives min_latency --repeats 2
  python physhls/agent/run_claude.py --dry                   (print the commands only)
One-time setup: log the CLI in with your Claude account (see README_agent.md); set CLAUDE_BIN if it is elsewhere.
"""
import argparse
import itertools
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import AGENT, LEVELS, OBJECTIVES, SESSIONS, load_json, save_json   # noqa: E402
from env import db                                                               # noqa: E402
from assist import ASSISTS, SKILL, SKILL2, SKILL3, skill4_text                                              # noqa: E402

TOOLS = ["get_task", "evaluate", "real_route", "finish"]
PROMPT = """你是一個自主的 HLS 硬體優化 Agent。你只能使用 routevision-hls 這組工具（mcp__rv__*）。

1. 先呼叫 get_task，讀懂 kernel 的 C 程式、可選的 pragma 組合與擺放使用率、優化目標、規則與預算。
2. 自己決定要 evaluate 哪些設定、什麼時候值得花成本跑 real_route 確認真實壅塞、什麼時候停止。
3. 每次呼叫工具都要在 rationale / reason 寫清楚你為什麼這樣做（會顯示給使用者）。
4. 最後一定要呼叫 finish 交出一個設定，並說明為什麼選它、為什麼現在停止。

不需要詢問使用者，全部自己決定。"""


class NotLoggedIn(SystemExit):
    def __init__(self, path):
        super().__init__(f"\nClaude Code CLI is not logged in. Run it once in a terminal and type /login:\n  \"{path}\"\n"
                         "then /exit and start this script again (see README_agent.md).")


def claude_bin():
    if os.environ.get("CLAUDE_BIN"):
        return os.environ["CLAUDE_BIN"]
    found = shutil.which("claude")
    if found:
        return found
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Claude-Data"
    cands = sorted(base.glob("*/claude-code/*/*/claude.exe"), key=lambda p: p.stat().st_mtime) if base.exists() else []
    if cands:
        return str(cands[-1])
    raise SystemExit("Claude Code CLI not found: set CLAUDE_BIN to claude(.exe)")


def one(kernel, level, objective, rep, model=None, dry=False, timeout=1800, objective_text=None, sid=None, effort=None,
        assist=()):
    sid = sid or time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
    cfg_dir = SESSIONS / "_cfg"
    cfg = {"kernel": kernel, "level": level, "objective": objective, "objective_text": objective_text, "max_evaluations": 8,
           "agent": f"claude-code{'/' + model if model else ''}{'/' + effort if effort else ''}", "tag": f"rep{rep}", "session": sid,
           "assist": sorted(assist or ())}
    save_json(cfg, cfg_dir / f"{sid}.json")
    mcp = {"mcpServers": {"rv": {"command": sys.executable, "args": [str(AGENT / "mcp_server.py")],
                                 "env": {"RV_SESSION": str(cfg_dir / f"{sid}.json"), "PYTHONUTF8": "1"}}}}
    save_json(mcp, cfg_dir / f"{sid}.mcp.json")
    prompt = PROMPT + (SKILL if "skill" in (assist or ()) else "") + (SKILL2 if "skill2" in (assist or ()) else "") + (SKILL3 if "skill3" in (assist or ()) else "") \
        + (skill4_text(level, OBJECTIVES.get(objective, {}).get("max_routes")) if "skill4" in (assist or ()) else "")
    cmd = [claude_bin(), "-p", prompt, "--mcp-config", str(cfg_dir / f"{sid}.mcp.json"), "--strict-mcp-config",
           "--tools", "", "--allowedTools", ",".join(f"mcp__rv__{t}" for t in TOOLS),
           "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    if model:
        cmd += ["--model", model]
    if effort:
        cmd += ["--effort", effort]
    if dry:
        print(" ".join(f'"{c}"' if " " in c or not c else c for c in cmd))
        return None
    t0 = time.time()
    with open(SESSIONS / f"{sid}.transcript.jsonl", "w", encoding="utf-8") as out:
        try:
            p = subprocess.run(cmd, stdout=out, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                               timeout=timeout, cwd=str(cfg_dir), env=dict(os.environ, PYTHONUTF8="1"))
            err = p.stderr[-800:]
        except subprocess.TimeoutExpired:
            err = "timeout"
    tail = (SESSIONS / f"{sid}.transcript.jsonl").read_text(encoding="utf-8", errors="ignore")[-3000:]
    if '"no_credential"' in tail or "Not logged in" in tail:
        for f in (SESSIONS / f"{sid}.json", SESSIONS / f"{sid}.transcript.jsonl"):
            f.unlink(missing_ok=True)                    # nothing happened: do not leave an empty session behind
        raise NotLoggedIn(claude_bin())
    st = load_json(SESSIONS / f"{sid}.json") if (SESSIONS / f"{sid}.json").exists() else None
    status = "no session (MCP server did not start?)" if st is None else \
        f"finished {st['finished']['design']} feasible={st['finished'].get('feasible')} regret={st['finished'].get('regret')}" \
        if st["finished"] else "did NOT call finish"
    print(f"{kernel:8s} {level:9s} {'+'.join(sorted(assist or ())) or '-':18s} {objective:14s} rep {rep}: {status}; evals {len(st['evaluated']) if st else '-'}"
          f" routes {len(st['routed']) if st else '-'}  ({time.time() - t0:.0f}s){'  stderr: ' + err if err and not st else ''}",
          flush=True)
    if st is not None:
        st["transcript"] = f"{sid}.transcript.jsonl"
        st["wall_seconds"] = round(time.time() - t0)
        save_json(st, SESSIONS / f"{sid}.json", indent=1)
    return st


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernels", nargs="*", default=None)
    ap.add_argument("--levels", nargs="*", default=list(LEVELS))
    ap.add_argument("--objectives", nargs="*", default=["min_latency"])
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--model", default=None, help="e.g. sonnet / opus / haiku (default: your Claude Code default)")
    ap.add_argument("--effort", default=None, help="low / medium / high / xhigh / max (default: Claude Code default)")
    ap.add_argument("--assist", nargs="*", default=[], choices=ASSISTS, help="token-level helpers: skill rag compact")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--custom", default=None, help="one run with this natural-language objective (not scored)")
    ap.add_argument("--sid", default=None, help="session id to use (single run only)")
    a = ap.parse_args()
    if a.custom:
        one((a.kernels or ["gemm"])[0], a.levels[0], "custom", 0, a.model, a.dry, objective_text=a.custom, sid=a.sid, effort=a.effort,
            assist=a.assist)
        return
    for o in a.objectives:
        if o not in OBJECTIVES:
            raise SystemExit(f"unknown objective {o}: {list(OBJECTIVES)}")
    kernels = a.kernels or sorted(db()["kernels"])
    grid = list(itertools.product(range(a.repeats), kernels, a.objectives, a.levels))
    print(f"{len(grid)} runs, CLI {claude_bin()}", flush=True)
    for i, (rep, k, o, lv) in enumerate(grid):
        one(k, lv, o, rep, a.model, a.dry, sid=a.sid if len(grid) == 1 else None, effort=a.effort, assist=a.assist)


if __name__ == "__main__":
    main()
