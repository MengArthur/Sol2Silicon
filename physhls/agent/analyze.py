"""Summarise all finished sessions: information level x agent x objective, seen vs. unseen kernels.

    python physhls/agent/analyze.py            -> physhls/agent/results/summary.md, sessions.csv
Metrics per session (scored with the TRUE routing result of the chosen design):
  success   the design meets the objective's hard constraints (routable, latency cap)
  regret    objective value / best value in the design space - 1 (only for successful sessions)
  evals     configurations evaluated (HLS + synthesis + placement)
  routes    real routings run
  cost      evaluate = 1, real_route = 5 units
  blind     finished with a design it never verified by real routing
"""
import csv
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS, SESSIONS, load_json, save_json   # noqa: E402
from env import db                                            # noqa: E402


def tokens(s):
    """input / output tokens of a Claude Code run (stream-json 'result' line); None for rule-based baselines."""
    t = s.get("transcript")
    out = {"tok_in": None, "tok_out": None}
    if not t or not (SESSIONS / t).exists():
        return out
    import json
    res = None
    for line in open(SESSIONS / t, encoding="utf-8", errors="ignore"):
        if '"type":"result"' in line:
            try:
                res = json.loads(line)
            except ValueError:
                pass
    if res:
        u = res.get("usage", {})
        out["tok_in"] = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
        out["tok_out"] = u.get("output_tokens", 0)
    return out


def rows():
    out = []
    kdb = db()["kernels"]
    for f in sorted(SESSIONS.glob("*.json")):
        s = load_json(f)
        if "steps" not in s:
            continue
        fin = s.get("finished") or {}
        k = kdb.get(s["kernel"], {})
        out.append({"session": s["session"], "agent": s["agent"].replace("/", "-"), "kernel": s["kernel"],
                    "unseen": "unseen" if "never seen" in k.get("model", "") or "-out" in k.get("model", "") else "in-sample",
                    "level": s["level"] + "".join("+" + x for x in s.get("assist") or []),
                    "objective": s["objective"], "finished": bool(fin),
                    "design": fin.get("design"), "success": fin.get("feasible"), "regret": fin.get("regret"),
                    "evals": len(s["evaluated"]), "routes": len(s["routed"]), "cost": s["cost"],
                    "blind": bool(fin) and not fin.get("verified"), "steps": len(s["steps"]),
                    **tokens(s)})
    return out


def agg(rs):
    n = len(rs)
    fin = [r for r in rs if r["finished"]]
    ok = [r for r in fin if r["success"]]
    reg = [r["regret"] for r in ok if r["regret"] is not None]
    mean = lambda v: round(st.mean(v), 2) if v else None
    med = lambda v: int(st.median(v)) if v else None
    return {"n": n, "finished": len(fin), "success": f"{len(ok)}/{n}", "success_rate": round(len(ok) / n, 2) if n else None,
            "regret_mean": round(st.mean(reg), 3) if reg else None, "optimal": sum(1 for v in reg if v == 0),
            "evals": mean([r["evals"] for r in rs]), "routes": mean([r["routes"] for r in rs]),
            "cost": mean([r["cost"] for r in rs]), "blind": sum(r["blind"] for r in fin),
            "tok_in": med([r["tok_in"] for r in rs if r["tok_in"] is not None]),
            "tok_out": med([r["tok_out"] for r in rs if r["tok_out"] is not None])}


def table(rs, keys):
    g = defaultdict(list)
    for r in rs:
        g[tuple(r[k] for k in keys)].append(r)
    cols = ["n", "success", "regret_mean", "optimal", "evals", "routes", "cost", "blind", "tok_in", "tok_out"]
    lines = ["| " + " | ".join(keys + cols) + " |", "|" + "---|" * (len(keys) + len(cols))]
    for key in sorted(g):
        a = agg(g[key])
        lines.append("| " + " | ".join([str(v) for v in key] + [str(a[c]) for c in cols]) + " |")
    return "\n".join(lines), {" / ".join(map(str, k)): agg(v) for k, v in g.items()}


def main():
    rs = rows()
    if not rs:
        print("no sessions yet")
        return
    RESULTS.mkdir(parents=True, exist_ok=True)
    with open(RESULTS / "sessions.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rs[0]))
        w.writeheader()
        w.writerows(rs)
    md, js = [], {}
    for title, keys in [("Agent × information level", ["agent", "level"]),
                        ("Agent × information level × objective", ["agent", "level", "objective"]),
                        ("Seen vs. unseen kernels (RouteVision)", ["agent", "level", "unseen"]),
                        ("Per kernel", ["agent", "level", "kernel"])]:
        t, j = table(rs, keys)
        md.append(f"## {title}\n\n{t}\n")
        js[title] = j
    (RESULTS / "summary.md").write_text("\n".join(md), encoding="utf-8")
    save_json(js, RESULTS / "summary.json", indent=1)
    print("\n".join(md))
    print(f"{len(rs)} sessions -> {RESULTS / 'summary.md'}")


if __name__ == "__main__":
    main()
