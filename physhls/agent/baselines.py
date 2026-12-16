"""Non-LLM search strategies in the same environment, for comparison with the Claude Code agent.

  random      evaluate random configurations, then verify candidates (best by HLS numbers first) with real routing
  hls_greedy  evaluate every pragma set at the lowest utilisation, verify by real routing in order of the objective
  rv_greedy   like hls_greedy, but skips candidates RouteVision predicts to be congested before verifying

    python physhls/agent/baselines.py --repeats 5        (all kernels x objectives)
"""
import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import MAX_HOT, OBJECTIVES, objective_params   # noqa: E402
from env import Session, db                                  # noqa: E402

LEVEL = {"random": "hls", "hls_greedy": "hls", "rv_greedy": "rv"}


def proxy(obj, r, par):
    """Objective as far as an HLS report tells (lower is better)."""
    lat, cells = r["hls"]["latency"] or 1e9, r["cells"] or 1e9
    kind = OBJECTIVES[obj]["kind"]
    if kind == "min_latency":
        return lat
    if kind == "min_cells_under_latency":
        return cells if lat <= par["lat_cap"] else 1e9 + lat
    return (r.get("routevision", {}).get("predicted_hot_patches", 0), lat)


def run(strategy, kernel, obj, seed, max_eval=8):
    rng = random.Random(seed)
    s = Session(kernel, LEVEL[strategy], obj, max_evaluations=max_eval, agent=strategy, tag=f"seed{seed}")
    designs = s.k["designs"]
    par = objective_params(designs)
    pragmas = sorted({d["pragma"] for d in designs})
    utils = sorted({d["util"] for d in designs})
    if strategy == "random":
        pick = rng.sample(designs, min(max_eval, len(designs)))
        todo = [(d["pragma"], d["util"]) for d in pick]
    else:
        rng.shuffle(pragmas)
        todo = [(p, utils[0]) for p in pragmas][:max_eval]
    res = {}
    for p, u in todo:
        r = s.evaluate(p, u, f"{strategy}: next candidate")
        if "error" not in r:
            res[(p, u)] = r
    cand = sorted(res, key=lambda k: proxy(obj, res[k], par))
    if strategy == "rv_greedy":
        cand = [k for k in cand if res[k]["routevision"]["predicted_hot_patches"] <= MAX_HOT] or cand
    routes_left = OBJECTIVES[obj].get("max_routes", 99)
    chosen = cand[0]
    for k in cand:
        if routes_left <= 0:
            break
        rr = s.real_route(*k, f"{strategy}: verify the best remaining candidate")
        routes_left -= 1
        if rr.get("routable"):
            chosen = k
            break
    s.finish(*chosen, f"{strategy}: best verified candidate")
    return s.state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--kernels", nargs="*", default=None)
    ap.add_argument("--objectives", nargs="*", default=list(OBJECTIVES))
    a = ap.parse_args()
    kernels = a.kernels or sorted(db()["kernels"])
    for strat in LEVEL:
        for k in kernels:
            for o in a.objectives:
                for seed in range(a.repeats if strat == "random" or strat.endswith("greedy") else 1):
                    st = run(strat, k, o, seed)
                    f = st["finished"]
                    print(f"{strat:10s} {k:8s} {o:14s} seed {seed}: {f['design']:16s} feasible {f.get('feasible')} "
                          f"regret {f.get('regret')} routes {len(st['routed'])} cost {st['cost']}", flush=True)


if __name__ == "__main__":
    main()
