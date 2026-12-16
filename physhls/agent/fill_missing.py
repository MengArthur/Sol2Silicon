"""Fill an experiment grid: run only the (kernel, objective, repeat) cells that have no finished session yet.

Used after runs were rejected by the Claude usage limit (those sessions were moved to sessions_ratelimited/).
Default grid = the standard one of the report: 6 kernels x (min_latency x 2 + route_budget x 1).

  python physhls/agent/fill_missing.py --level rv_trace --assist skill4 compact --model haiku --effort medium
  python physhls/agent/fill_missing.py --level rv_trace --assist skill4 compact          (default model = Sonnet)
  python physhls/agent/fill_missing.py ... --dry                                          (list what is missing)
Stops at the first run that hits the usage limit again, so nothing is wasted.
"""
import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SESSIONS, load_json   # noqa: E402
from env import db                        # noqa: E402
from run_claude import one                # noqa: E402

GRID = {"min_latency": 2, "route_budget": 1}


def agent_label(model, effort):
    return f"claude-code{'/' + model if model else ''}{'/' + effort if effort else ''}"


def done_counts(agent, level, assist):
    c = Counter()
    for f in SESSIONS.glob("*.json"):
        try:
            s = load_json(f)
        except ValueError:
            continue
        if ("steps" in s and s.get("finished") and s["agent"] == agent and s["level"] == level
                and sorted(s.get("assist") or []) == sorted(assist)):
            c[(s["kernel"], s["objective"])] += 1
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", required=True)
    ap.add_argument("--assist", nargs="*", default=[])
    ap.add_argument("--model", default=None)
    ap.add_argument("--effort", default=None)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    agent = agent_label(a.model, a.effort)
    have = done_counts(agent, a.level, a.assist)
    todo = [(k, o, r) for k in sorted(db()["kernels"]) for o, n in GRID.items() for r in range(have[(k, o)], n)]
    print(f"{agent} / {a.level} / {'+'.join(sorted(a.assist)) or '-'}: {len(todo)} runs missing", flush=True)
    for k, o, r in todo:
        if a.dry:
            print(f"  {k} {o} rep{r}")
            continue
        st = one(k, a.level, o, r, a.model, effort=a.effort, assist=a.assist)
        tx = (SESSIONS / f"{st['session']}.transcript.jsonl").read_text(encoding="utf-8", errors="ignore") if st else ""
        if '"status":"rejected"' in tx and "hit your" in tx:
            for f in SESSIONS.glob(f"{st['session']}*"):
                f.replace(SESSIONS.parent / "sessions_ratelimited" / f.name)
            raise SystemExit("usage limit hit again: stopped (that run was moved to sessions_ratelimited/)")


if __name__ == "__main__":
    main()
