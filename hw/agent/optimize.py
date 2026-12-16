"""Closed-loop accelerator optimisation: propose HLS directives -> run the flow -> RouteVision -> propose again.

  python hw/agent/optimize.py --target-us 2000 --strategy llm --iters 8
  python hw/agent/optimize.py --target-us 2000 --strategy rule --dry-run      # analytic model, no EDA tools
Goal: meet the latency target with no predicted routing hot spot, at the smallest cell area.
Strategies: rule (hand-written heuristics), random, llm (Claude reads the history + traced C lines).
Output: $HW_ROOT/opt/<session>.json with every evaluated configuration.
"""
import argparse
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import space                                                          # noqa: E402

FLOW = HERE.parent / "flow"
HW_ROOT = Path(os.environ.get("HW_ROOT", Path(os.environ.get("SOLAR_ROOT", Path.home() / "solar")) / "hw_out"))
CLOCK_NS = 10.0
LLM_MODEL = "claude-opus-5-5"


def evaluate(cfg, dry_run=False, model=None):
    """One configuration -> metrics. Real flow on the server, analytic model when dry_run."""
    cfg = space.validate(cfg)
    nm = space.name(cfg)
    if dry_run:
        r = space.simulate(cfg, model)
    else:
        run = HW_ROOT / "runs" / nm
        tcl = HW_ROOT / "directives" / f"{nm}.tcl"
        tcl.parent.mkdir(parents=True, exist_ok=True)
        tcl.write_text(space.directives(cfg), newline="\n")
        kdir = HW_ROOT / "edge" / "kernel"
        params = ",".join(str(v) for v in space.rv_params(cfg))
        subprocess.run(["bash", str(FLOW / "run_accel.sh"), nm, str(kdir), str(tcl), str(cfg["util"]), params],
                       env=dict(os.environ, HW_ROOT=str(HW_ROOT)))
        s = json.loads((run / "summary.json").read_text()) if (run / "summary.json").exists() else {"status": "no_summary"}
        r = {"status": s.get("status", "unknown"), "latency_cycles": s.get("latency_best"), "cells": s.get("cells"),
             "area_um2": s.get("design_area_um2") or s.get("cell_area_um2"), "gr_overflow": s.get("gr_overflow"),
             "seconds": s.get("seconds")}
        if r["status"] == "ok":
            # RouteVision runs in its own conda env (torch); env.sh knows which python that is
            cg = subprocess.run(["bash", "-c", f"source '{FLOW / 'env.sh'}' && \"$RV_PY\" '{FLOW / 'congestion.py'}' '{run}' '{kdir / 'edgecls.cpp'}'"],
                                env=dict(os.environ, HW_ROOT=str(HW_ROOT)), capture_output=True, text=True)
            (run / "congestion.log").write_text(cg.stdout + cg.stderr)
            if (run / "congestion.json").exists():
                c = json.loads((run / "congestion.json").read_text())
                r.update({k: c.get(k) for k in ("pred_hot_patches", "true_hot_patches", "pred_max_patch",
                                                "true_max_patch", "pearson", "attribution")})
            else:
                r["status"] = "congestion_failed"
    cyc = r.get("latency_cycles")
    r["latency_us"] = round(cyc * CLOCK_NS / 1000, 2) if cyc else None
    return {"name": nm, "config": cfg, **r}


def feasible(r, target_us):
    return (r.get("latency_us") is not None and r["latency_us"] <= target_us
            and (r.get("pred_hot_patches") or 0) == 0 and r["status"] in ("ok", "simulated"))


def score(r, target_us):
    """Lower is better: feasible designs by area, infeasible ones by how far they are from feasible."""
    if r.get("latency_us") is None:
        return 1e12
    if feasible(r, target_us):
        return float(r.get("area_um2") or r.get("cells") or 0)
    return 1e9 + 1e3 * max(0.0, r["latency_us"] / target_us - 1) + 1e2 * (r.get("pred_hot_patches") or 0)


# ---------------------------------------------------------------- strategies
def propose_random(history, target_us, rng):
    for _ in range(50):
        c = {"unroll": {k: rng.choice(v) for k, v in space.UNROLL.items()}, "pipeline": rng.choice(space.PIPELINE),
             "partition": rng.choice(space.PARTITION), "util": rng.choice(space.UTIL)}
        if space.name(space.validate(c)) not in {h["name"] for h in history}:
            return c
    return None


def propose_rule(history, target_us, rng):
    if not history:
        return dict(space.BASE)
    seen = {h["name"] for h in history}
    best = min(history, key=lambda h: score(h, target_us))
    c = json.loads(json.dumps(best["config"]))
    moves = []
    if best.get("latency_us") is None or best["latency_us"] > target_us:        # too slow: add parallelism
        for k in ("conv2_k", "conv2_ic", "conv1_k", "fc_col"):
            vals = space.UNROLL[k]
            i = vals.index(c["unroll"][k])
            if i + 1 < len(vals):
                moves.append(("unroll", k, vals[i + 1]))
        if c["pipeline"] == "none":
            moves.append(("pipeline", None, "inner"))
        elif c["pipeline"] == "inner":
            moves.append(("pipeline", None, "pixel"))
        if c["partition"] < space.PARTITION[-1]:
            moves.append(("partition", None, space.PARTITION[space.PARTITION.index(c["partition"]) + 1]))
    elif (best.get("pred_hot_patches") or 0) > 0:                                # congested: spread out / simplify
        if c["util"] > space.UTIL[0]:
            moves.append(("util", None, space.UTIL[space.UTIL.index(c["util"]) - 1]))
        if c["partition"] > 1:
            moves.append(("partition", None, space.PARTITION[space.PARTITION.index(c["partition"]) - 1]))
        for k in ("fc_col", "conv1_k", "conv2_ic", "conv2_k"):
            vals = space.UNROLL[k]
            i = vals.index(c["unroll"][k])
            if i > 0:
                moves.append(("unroll", k, vals[i - 1]))
    else:                                                                        # feasible: try to shrink it
        if c["util"] < space.UTIL[-1]:
            moves.append(("util", None, space.UTIL[space.UTIL.index(c["util"]) + 1]))
        for k in ("fc_col", "conv1_k", "conv2_ic", "conv2_k"):
            vals = space.UNROLL[k]
            i = vals.index(c["unroll"][k])
            if i > 0:
                moves.append(("unroll", k, vals[i - 1]))
    for kind, k, v in moves:
        n = json.loads(json.dumps(c))
        if kind == "unroll":
            n["unroll"][k] = v
        else:
            n[kind] = v
        if space.name(space.validate(n)) not in seen:
            return n
    return propose_random(history, target_us, rng)


SCHEMA = {
    "type": "object",
    "properties": {
        "reasoning": {"type": "string"},
        "conv1_k": {"type": "integer", "enum": space.UNROLL["conv1_k"]},
        "conv2_k": {"type": "integer", "enum": space.UNROLL["conv2_k"]},
        "conv2_ic": {"type": "integer", "enum": space.UNROLL["conv2_ic"]},
        "fc_col": {"type": "integer", "enum": space.UNROLL["fc_col"]},
        "pipeline": {"type": "string", "enum": space.PIPELINE},
        "partition": {"type": "integer", "enum": space.PARTITION},
        "util": {"type": "number", "enum": space.UTIL},
    },
    "required": ["reasoning", "conv1_k", "conv2_k", "conv2_ic", "fc_col", "pipeline", "partition", "util"],
    "additionalProperties": False,
}


def history_table(history):
    rows = []
    for h in history:
        att = h.get("attribution") or []
        top = att[:3] if isinstance(att, list) else att
        rows.append({"config": h["config"], "status": h["status"], "latency_us": h.get("latency_us"),
                     "cells": h.get("cells"), "area_um2": h.get("area_um2"),
                     "predicted_hot_patches": h.get("pred_hot_patches"), "predicted_max_patch_util": h.get("pred_max_patch"),
                     "hot_spot_c_sources": top})
    return rows


def propose_llm(history, target_us, rng):
    """Ask Claude for the next configuration. Any API problem falls back to the rule strategy."""
    try:
        import anthropic
    except ImportError:
        print("  (anthropic package not installed - using the rule strategy)")
        return propose_rule(history, target_us, rng)
    prompt = (
        "You are tuning Vitis HLS directives for a small CNN accelerator that is placed and routed as an ASIC "
        "(Nangate45). After every placement a congestion model (RouteVision) predicts routing hot spots and traces "
        "them back to loops and arrays in the C source.\n\n"
        f"Design space:\n{json.dumps(space.DESCRIPTION, indent=1)}\n\n"
        f"Goal: latency <= {target_us} microseconds (clock {CLOCK_NS} ns) with 0 predicted hot patches, "
        "then the smallest area.\n\n"
        f"Configurations evaluated so far:\n{json.dumps(history_table(history), indent=1)}\n\n"
        "Choose the next configuration to evaluate. It must differ from every configuration above. "
        "Use the traced C sources to decide which loop or array to change. Explain your choice briefly in `reasoning`."
    )
    try:
        client = anthropic.Anthropic()
        resp = client.beta.messages.create(
            model=LLM_MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        )
        if resp.stop_reason == "refusal":
            raise RuntimeError("the model declined the request")
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("the response was cut off")
        d = json.loads(next(b.text for b in resp.content if b.type == "text"))
    except anthropic.RateLimitError as e:
        print(f"  (rate limited: {e.message} - using the rule strategy for this step)")
        return propose_rule(history, target_us, rng)
    except anthropic.APIStatusError as e:
        print(f"  (API error {e.status_code}: {e.message} - using the rule strategy for this step)")
        return propose_rule(history, target_us, rng)
    except anthropic.APIConnectionError:
        print("  (network error - using the rule strategy for this step)")
        return propose_rule(history, target_us, rng)
    except Exception as e:
        print(f"  (LLM step failed: {e} - using the rule strategy for this step)")
        return propose_rule(history, target_us, rng)
    cfg = {"unroll": {k: d[k] for k in space.UNROLL}, "pipeline": d["pipeline"], "partition": d["partition"],
           "util": d["util"], "_reasoning": d["reasoning"]}
    if space.name(space.validate(cfg)) in {h["name"] for h in history}:
        return propose_rule(history, target_us, rng)
    return cfg


STRATEGIES = {"rule": propose_rule, "random": propose_random, "llm": propose_llm}


def optimize(target_us, iters=8, strategy="rule", dry_run=False, seed=0, session=None, log=print, model=None):
    rng = random.Random(seed)
    history = []
    session = session or time.strftime(f"{strategy}_%m%d_%H%M%S")
    out = HW_ROOT / "opt" / f"{session}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    for i in range(iters):
        cfg = dict(space.BASE) if i == 0 else STRATEGIES[strategy](history, target_us, rng)
        if cfg is None:
            break
        why = cfg.pop("_reasoning", None)
        r = evaluate(cfg, dry_run, model)
        r.update(iteration=i, feasible=feasible(r, target_us), reasoning=why)
        history.append(r)
        log(f"[{i}] {r['name']}: {r['status']}, {r.get('latency_us')} us, {r.get('cells')} cells, "
            f"hot {r.get('pred_hot_patches')}{' (true ' + str(r['true_hot_patches']) + ')' if r.get('true_hot_patches') is not None else ''}"
            f"{'  <- feasible' if r['feasible'] else ''}")
        best = min(history, key=lambda h: score(h, target_us))
        out.write_text(json.dumps({"session": session, "strategy": strategy, "target_us": target_us, "dry_run": dry_run,
                                   "best": best, "history": history}, indent=1))
    best = min(history, key=lambda h: score(h, target_us)) if history else None
    return {"session": session, "strategy": strategy, "target_us": target_us, "dry_run": dry_run,
            "best": best, "history": history, "file": str(out)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target-us", type=float, default=2000.0, help="latency target per module, microseconds")
    ap.add_argument("--iters", type=int, default=8)
    ap.add_argument("--strategy", choices=list(STRATEGIES), default="rule")
    ap.add_argument("--dry-run", action="store_true", help="analytic model instead of the EDA flow")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    res = optimize(args.target_us, args.iters, args.strategy, args.dry_run, args.seed)
    b = res["best"]
    print(f"\nbest: {b['name']} feasible={b['feasible']} latency {b.get('latency_us')} us, cells {b.get('cells')}, "
          f"predicted hot patches {b.get('pred_hot_patches')}\nlog: {res['file']}")


if __name__ == "__main__":
    main()
