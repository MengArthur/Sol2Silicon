"""Run the real closed loop (live.py) with Claude Code headless, on the EDA server where the flow is installed.

Each session: a fresh `claude -p` that can only call the live MCP tools (no shell, no files); the agent writes its
own directives, and every evaluate / real_route really runs Vitis HLS / Yosys / OpenROAD.

  python physhls/agent/run_live.py --kernels gemm hist fft stencil fir edgecls --levels hls rv_trace --repeats 1 --parallel 3
  python physhls/agent/run_live.py --kernels gemm --levels rv_trace --dry
Sessions: physhls/agent/sessions_live/<id>.json (+ .transcript.jsonl).
"""
import argparse
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import AGENT, LEVELS, load_json, save_json   # noqa: E402
from live import LIVE_RUNS, LIVE_SESSIONS, LiveSession    # noqa: E402
from live_assist import GROUPS, explore_rules, skill_text  # noqa: E402

TOOLS = ["get_task", "evaluate", "real_route", "finish"]
PROMPT = """你是一個自主的 HLS 硬體優化 Agent。你只能使用 rv 這組工具（mcp__rv__*）。

1. 先呼叫 get_task，讀懂 kernel 的 C 程式、迴圈 label、陣列、directive 語法、優化目標與規則。
2. 你要自己寫 Vitis HLS directive（pipeline、unroll、array_partition 等），用 evaluate 真的跑 HLS、合成與擺放；
   依回傳的延遲、每個迴圈的 II、資源、以及（若有）RouteVision 預測熱點和溯源到的 C 行，決定下一輪要怎麼改。
3. 自己決定什麼時候值得花成本用 real_route 跑真實繞線確認、什麼時候停止。
4. 每次呼叫工具都要在 rationale / reason 寫清楚你為什麼這樣做（會顯示給使用者）。
5. 最後一定要呼叫 finish 交出一個設計，並說明為什麼選它、為什麼現在停止。

不需要詢問使用者，全部自己決定。"""

def claude_bin():
    if os.environ.get("CLAUDE_BIN"):
        return os.environ["CLAUDE_BIN"]
    for c in (shutil.which("claude"), str(Path.home() / ".local" / "bin" / "claude")):
        if c and Path(c).exists():
            return c
    raise SystemExit("Claude Code CLI not found: install it and run `claude` once to log in, or set CLAUDE_BIN")


def kill_sessions(match):
    """SIGKILL every process of the sessions for which match(sid) is true. Claude's MCP server gets RV_SESSION and the
    EDA tools inherit it; they must be found this way because `timeout` puts them in process groups of their own."""
    n, me = 0, os.getpid()
    for e in Path("/proc").glob("[0-9]*/environ"):
        try:
            m = re.search(rb"(?:^|\0)RV_SESSION=[^\0]*/_cfg/(\w+)\.json", e.read_bytes())
            if m and int(e.parent.name) != me and match(m[1].decode()):
                os.kill(int(e.parent.name), signal.SIGKILL)
                n += 1
        except (OSError, ValueError):
            pass
    return n


def kill_group(p, sid):
    """Kill claude and everything it started (MCP server, a flow that is still running): otherwise a flow that
    finishes after the kill would save the session again and overwrite what run_live.py wrote."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (AttributeError, ProcessLookupError, PermissionError, OSError):
        try:
            p.kill()
        except OSError:
            pass
    kill_sessions(lambda x: x == sid)


def one(kernel, level, rep, model=None, effort=None, dry=False, timeout=5400, max_eval=12, objective_text=None,
        explore=True, group="", assist=(), budget_min=120, soft_min=100, sid=None, tag=None):
    """tag 'web…' = started from the web page: kept out of --resume and of analyze_live.py."""
    sid = sid or time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
    cfg_dir = LIVE_SESSIONS / "_cfg"
    label = f"claude-code{'/' + model if model else ''}{'/' + effort if effort else ''}" + (f"/grp{group}" if group else ("/explore" if explore else ""))
    cfg = {"kernel": kernel, "level": level, "objective": "min_latency", "objective_text": objective_text,
           "max_evaluations": max_eval, "session": sid, "tag": tag or f"rep{rep}", "agent": label,
           "group": group, "assist": list(assist), "budget_min": budget_min, "soft_min": soft_min}
    save_json(cfg, cfg_dir / f"{sid}.json")
    mcp = {"mcpServers": {"rv": {"command": sys.executable, "args": [str(AGENT / "live_mcp.py")],
                                 "timeout": 4 * 3600 * 1000,      # ms: a long route is limited by live.py, not by the client
                                 "env": {"RV_SESSION": str(cfg_dir / f"{sid}.json"), "PYTHONUTF8": "1",
                                         **{k: os.environ[k] for k in ("LIVE_FAKE", "PLAT", "PHYSHLS_WORK", "ENVS", "LIVE_FLOW_TIMEOUT", "MEM_LIMIT_GB", "MEM_FREE_GB") if k in os.environ}}}}}
    save_json(mcp, cfg_dir / f"{sid}.mcp.json")
    prompt = PROMPT + (explore_rules(level) if explore else "") + (skill_text(level) if "skill" in assist else "")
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
    env = dict(os.environ, PYTHONUTF8="1", MCP_TOOL_TIMEOUT="14400000", MCP_TIMEOUT="120000",
               CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT="0")     # default 30 min without output: cut two long routes on 2026-12-10
    tpath = LIVE_SESSIONS / f"{sid}.transcript.jsonl"
    why = None
    with open(tpath, "w", encoding="utf-8") as out:
        p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                             cwd=str(cfg_dir), env=env, start_new_session=True)
        try:
            _, err = p.communicate(timeout=timeout)
            err = (err or "")[-800:]
        except subprocess.TimeoutExpired:
            kill_group(p, sid)
            p.communicate()
            err, why = "timeout", f"超過 {timeout // 60} 分鐘上限"
    if p.returncode is not None:
        kill_group(p, sid)                      # whatever is left of the group (e.g. a flow started by the MCP server)
    tail = tpath.read_text(encoding="utf-8", errors="ignore")[-3000:]
    spath = LIVE_SESSIONS / f"{sid}.json"
    if '"no_credential"' in tail or "Not logged in" in tail or "/login" in tail:
        raise SystemExit("Claude Code is not logged in on this machine: run `claude`, type /login, then /exit")
    if '"status":"rejected"' in tail and "hit your" in tail:
        if spath.exists():                 # not the agent's fault: keep it out of the results, re-run the cell later
            st = load_json(spath)
            st["aborted"] = "usage_limit"
            save_json(st, spath, indent=1)
        raise SystemExit("Claude usage limit reached; re-run the same command later (finished sessions are kept, --resume skips them)")
    if why is None and (p.returncode or 0) < 0 and spath.exists():      # claude itself was killed from outside
        st = load_json(spath)
        if not st.get("finished"):
            st["aborted"] = "killed"
            save_json(st, spath, indent=1)
            print(f"{time.strftime('%H:%M:%S')} {group or '-':2s} {kernel:8s} {level:9s} rep {rep}: claude was killed (signal {-p.returncode}), not counted", flush=True)
            return st
    st = None
    if spath.exists():
        s = LiveSession.load(spath)
        if not s.state.get("finished"):
            s.auto_finish(why or "Agent 沒有呼叫 finish 就結束")
        s.state["transcript"] = tpath.name
        s.state["wall_seconds"] = round(time.time() - t0)
        s._save()
        st = s.state
    f = (st or {}).get("finished") or {}
    print(f"{time.strftime('%H:%M:%S')} {group or '-':2s} {kernel:8s} {level:9s} rep {rep}: "
          + ("no session (MCP server did not start?) " + err if st is None else
             f"{'AUTO ' if f.get('auto_finished') else ''}finished {f.get('design')} lat {f.get('latency')} routable {f.get('feasible')} "
             f"vs best-of-36 {f.get('vs_best_of_36')} evals {f.get('evaluations')} routes {f.get('routes')} (iter {f.get('iter_routes')}) "
             f"vtime {f.get('vtime_min')} min")
          + f"  ({time.time() - t0:.0f}s)", flush=True)
    return st


def reps_spec(spec, kernels):
    """'fft=2,hist=2,*=5' -> {kernel: repeats}"""
    d = dict(x.split("=") for x in spec.split(","))
    return {k: int(d.get(k, d.get("*", 1))) for k in kernels}


def is_web(st):
    return str(st.get("tag", "")).startswith("web")


def finished_cells(model, effort):
    """{(group, kernel, rep)} that already have a valid finished session."""
    out = set()
    for f in LIVE_SESSIONS.glob("*.json"):
        st = load_json(f)
        if (st.get("group") and st.get("finished") and not st.get("aborted") and not st.get("fake") and not is_web(st)
                and st["agent"] == f"claude-code{'/' + model if model else ''}{'/' + effort if effort else ''}/grp{st['group']}"
                and re.fullmatch(r"rep\d+", str(st.get("tag", "")))):
            out.add((st["group"], st["kernel"], int(st["tag"][3:])))
    return out


def batch_lock():
    """Only one batch at a time (two would abort each other's sessions in recover())."""
    (LIVE_SESSIONS / "_cfg").mkdir(parents=True, exist_ok=True)
    f = open(LIVE_SESSIONS / "_cfg" / "batch.lock", "w")
    try:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except ImportError:
        pass
    except OSError:
        raise SystemExit("another run_live.py batch is still running: not starting a second one")
    return f


def recover():
    """Clean up after a batch that was killed. Its Claude sessions live on in their own process groups: stop them, and
    mark every session that run_live.py did not close itself (no wall_seconds) as aborted, so its cell runs again.
    Designs whose tool was killed from outside must not stay in the cache as 'failed'."""
    web, n = set(), 0
    for f in (LIVE_SESSIONS / "_cfg").glob("*.json"):
        if not f.name.endswith(".mcp.json") and is_web(load_json(f)):
            web.add(f.stem)
    mark = str(LIVE_SESSIONS / "_cfg") + os.sep
    for c in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            m = re.search(re.escape(mark) + r"(\w+)\.mcp\.json", c.read_bytes().decode("utf-8", "ignore"))
            if m and m[1] not in web:
                os.killpg(os.getpgid(int(c.parent.name)), signal.SIGKILL)
                n += 1
        except (OSError, AttributeError):
            pass
    n += kill_sessions(lambda x: x not in web)
    if n:
        print(f"recover: stopped {n} left-over process(es) of the interrupted batch", flush=True)
        time.sleep(3)
    for f in sorted(LIVE_SESSIONS.glob("*.json")):
        st = load_json(f)
        if st.get("group") and "steps" in st and not st.get("aborted") and not is_web(st) and "wall_seconds" not in st:
            st["aborted"] = "interrupted"
            save_json(st, f, indent=1)
            print(f"recover: {st['session']} ({st['group']} {st['kernel']} {st['tag']}) was interrupted, will run again", flush=True)
    for run in LIVE_RUNS.glob("*/"):              # runs of the old flow script, which did not know 'killed'
        s = run / "stage.txt"
        st = s.read_text().strip() if s.exists() else ""
        if st not in ("hls_failed", "yosys_failed", "placement_failed") or (run / "mem_peak.txt").exists():
            continue
        sec = run / "seconds_place.txt"
        if sec.exists() and float(sec.read_text().strip() or 0) >= 1790:      # reached our own 30 min limit: a real failure
            continue
        log = run / {"hls_failed": "hls.log", "yosys_failed": "yosys.log", "placement_failed": "openroad_place.log"}[st]
        t = log.read_text(errors="ignore")[-3000:] if log.exists() else ""
        if re.search(r"\n\s*(Terminated|Killed)\s*$", t) or not re.search(r"ERROR|Error", t):
            s.replace(run / "stage_killed.txt")
            print(f"recover: {run.name} ({st}) was killed, not a failed design: will run again when needed", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernels", nargs="*", default=["gemm", "hist", "fft", "stencil", "fir", "edgecls"])
    ap.add_argument("--groups", nargs="*", default=None, choices=sorted(GROUPS),
                    help="experiment groups (live_assist.GROUPS); without it the old --levels runs")
    ap.add_argument("--reps", default="1", help="repeats per kernel, e.g. 'fft=2,hist=2,*=5' or '3'")
    ap.add_argument("--levels", nargs="*", default=["hls", "rv_trace"])
    ap.add_argument("--repeats", type=int, default=1, help="(old --levels runs)")
    ap.add_argument("--parallel", type=int, default=3)
    ap.add_argument("--model", default=None)
    ap.add_argument("--effort", default=None)
    ap.add_argument("--max-eval", type=int, default=12)
    ap.add_argument("--budget-min", type=int, default=120, help="session time budget (virtual minutes)")
    ap.add_argument("--soft-min", type=int, default=100, help="no new designs after this many virtual minutes")
    ap.add_argument("--hard-min", type=int, default=150, help="kill the session after this many real minutes")
    ap.add_argument("--no-explore", action="store_true", help="old prompt without the 'use the whole budget' rules")
    ap.add_argument("--seed", type=int, default=0, help="order of the sessions (shuffled)")
    ap.add_argument("--resume", action="store_true", help="run only the missing cells, after cleaning up an interrupted batch")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    LIVE_SESSIONS.mkdir(parents=True, exist_ok=True)
    explore = not a.no_explore
    if a.groups:
        reps = reps_spec(a.reps if "=" in a.reps else f"*={a.reps}", a.kernels)
        grid = [(g, k, r) for g in a.groups for k in a.kernels for r in range(reps[k])]
    else:
        for lv in a.levels:
            if lv not in LEVELS:
                raise SystemExit(f"unknown level {lv}")
        grid = [(None, k, (lv, r)) for r in range(a.repeats) for k in a.kernels for lv in a.levels]
    if a.resume and a.groups:
        if not a.dry:
            lock = batch_lock()                   # noqa: F841  (held until this process ends)
            recover()
        want = len(grid)
        done = finished_cells(a.model, a.effort)
        grid = [x for x in grid if x not in done]
        print(f"{want - len(grid)} of {want} cells already finished", flush=True)
    cells = list(grid)
    random.Random(a.seed).shuffle(grid)
    print(f"{len(grid)} live sessions, {a.parallel} at a time, CLI {claude_bin()}", flush=True)

    def job(g, k, r, dry=False):
        if g is None:
            lv, rep = r
            return one(k, lv, rep, a.model, a.effort, dry, a.hard_min * 60, a.max_eval, None, explore,
                       budget_min=a.budget_min, soft_min=a.soft_min)
        lv, assist = GROUPS[g]
        return one(k, lv, r, a.model, a.effort, dry, a.hard_min * 60, a.max_eval, None, explore, g, assist, a.budget_min, a.soft_min)

    if a.dry:
        for g, k, r in grid[:1] if not a.groups else [next(x for x in grid if x[0] == g) for g in a.groups if any(x[0] == g for x in grid)]:
            job(g, k, r, dry=True)
        return
    with ThreadPoolExecutor(a.parallel) as ex:
        futs = [ex.submit(job, g, k, r) for g, k, r in grid]
        for f in futs:
            try:
                f.result()
            except SystemExit as e:
                print("STOP:", e, flush=True)
                os._exit(1)
    if a.groups:
        left = [x for x in cells if x not in finished_cells(a.model, a.effort)]
        if left:
            print(f"NOT COMPLETE: {len(left)} of {len(cells)} cells have no finished session: {left[:10]}", flush=True)
            sys.exit(3)


if __name__ == "__main__":
    main()
