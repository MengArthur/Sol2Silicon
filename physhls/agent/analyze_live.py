"""Summarise the real closed-loop sessions (live.py) -> results/live_summary.md and results/live_summary.json.

    python physhls/agent/analyze_live.py
Per session: final latency, true routability, comparison with the best routable design of the 36 fixed
configurations, evaluations / real routes / new designs run, flow time, tokens. Plus RouteVision's predicted vs
true hotspot count for every design the agents routed.
"""
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import MAX_HOT, RESULTS, load_json, save_json   # noqa: E402
from live import LIVE_SESSIONS                               # noqa: E402

ORDER = ["gemm", "hist", "fft", "stencil", "fir", "edgecls"]
NAMES = {"gemm": "GEMM", "hist": "Histogram", "fft": "FFT", "stencil": "Stencil", "fir": "FIR", "edgecls": "CNN 加速器"}


def tokens(s):
    t = LIVE_SESSIONS / s.get("transcript", "")
    if not t.is_file():
        return None, None
    for line in t.read_text(encoding="utf-8", errors="ignore").splitlines()[::-1]:
        if '"type":"result"' in line:
            u = json.loads(line).get("usage", {})
            return (u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0),
                    u.get("output_tokens"))
    return None, None


def short(agent):
    """claude-code/haiku/medium -> haiku/medium; search/random/s1 -> search/random/s1; plain claude-code -> default."""
    if agent.startswith("search/"):
        return agent
    return agent.split("/", 1)[1] if "/" in agent else "default"


def family(agent):
    """Seeds of one search method are one method: search/random/s1 -> search/random."""
    return re.sub(r"/s\d+$", "", agent)


def effective(r):
    """Latency used in the aggregate: a submission that is not truly routable counts as the no-pragma design
    (what would be shipped when the search fails)."""
    return r["latency"] if r["feasible"] else r["base"]


def main():
    rows, pairs, new_keys = [], [], set()
    for f in sorted(LIVE_SESSIONS.glob("*.json")):
        s = load_json(f)
        if "steps" not in s or s.get("fake") or s.get("aborted") or str(s.get("tag", "")).startswith("web"):   # web runs: demos
            continue
        if not s.get("finished"):
            if s["agent"].startswith("search/"):     # a crashed search run (re-run separately), not a result
                continue
            # an agent session that never submitted (old runs killed at the time limit) counts as a failure
            s["finished"] = {"latency": None, "cells": None, "feasible": False, "verified_before_submit": False,
                             "vs_best_of_36": None, "evaluations": len(s["evaluated"]), "routes": len(s["routed"]),
                             "new_designs": sum(1 for v in s["designs"].values() if v.get("source") == "live"),
                             "directives": [], "util": None, "unfinished": True}
        fin, ref = s["finished"], s["reference"] or {}
        tin, tout = tokens(s)
        rows.append({"kernel": s["kernel"], "level": s["level"], "agent": s["agent"], "session": s["session"],
                     "latency": fin["latency"], "cells": fin["cells"], "feasible": fin["feasible"],
                     "true_hot": (fin.get("true") or {}).get("hot"), "verified": fin["verified_before_submit"],
                     "best36": (ref.get("best_of_36") or {}).get("latency"), "best36_id": (ref.get("best_of_36") or {}).get("id"),
                     "base": (ref.get("base@65") or {}).get("latency"), "vs_best36": fin["vs_best_of_36"],
                     "evaluations": fin["evaluations"], "routes": fin["routes"], "new_designs": fin["new_designs"],
                     "flow_min": round(s["flow_seconds"] / 60, 1), "wall_min": round((s.get("wall_seconds") or 0) / 60, 1),
                     "tok_in": tin, "tok_out": tout, "directives": fin.get("directives") or [], "util": fin.get("util"),
                     "group": s.get("group", ""), "rep": s.get("tag", ""), "auto": bool(fin.get("auto_finished") or fin.get("unfinished")),
                     "iter_routes": fin.get("iter_routes", max(0, fin["routes"] - (1 if fin.get("verified_before_submit") else 0))),
                     "vtime_min": fin.get("vtime_min")})
        new_keys |= {d["key"] for d in s["designs"].values() if d.get("source") == "live"}
        for d in s["designs"].values():
            if "pred" in d and "true" in d:
                pairs.append({"agent": s["agent"], "kernel": s["kernel"], "pred_hot": d["pred"]["hot"], "true_hot": d["true"]["hot"],
                              "true_routable": d["true"]["routable"], "pred_routable": d["pred"]["hot"] <= MAX_HOT})
    rows.sort(key=lambda r: (r["agent"], ORDER.index(r["kernel"]) if r["kernel"] in ORDER else 99, r["level"]))
    out = ["# 真實閉迴圈（Agent 自己寫 pragma，每次 evaluate 真的跑 HLS → 合成 → 擺放）", "",
           f"共 {len(rows)} 個 session，新跑了 {len(new_keys)} 個不同設計（同一設計被兩個 session 用到只算一次）。「36 組最佳」= 原本事先跑好的 36 組設定裡，真實可繞線且延遲最低的那組。", "",
           "| 方法 | kernel | 資訊 | 交出延遲 | 36 組最佳 | 比 36 組最佳 | 可繞 | 評估 | 新跑設計 | 真實繞線 | 流程時間 | 輸入 token |",
           "|---|---|---|---:|---:|---:|:-:|---:|---:|---:|---:|---:|"]
    for r in rows:
        out.append(f"| {short(r['agent'])} | {NAMES.get(r['kernel'], r['kernel'])} | {r['level']} | {r['latency']} | {r['best36']} | "
                   f"{'-' if r['vs_best36'] is None else format(r['vs_best36'], '+.0%')} | {'✓' if r['feasible'] else ('未交卷' if r['latency'] is None else '✗')} | {r['evaluations']} | {r['new_designs']} | {r['routes']} | "
                   f"{r['flow_min']} 分 | {round(r['tok_in'] / 1000) if r['tok_in'] else '-'}k |")
    agg = {}
    for ag, lv in sorted({(family(r["agent"]), r["level"]) for r in rows}):
        rs = [r for r in rows if r["level"] == lv and family(r["agent"]) == ag]
        g = math.exp(sum(math.log(effective(r) / r["best36"]) for r in rs) / len(rs))
        agg.setdefault(ag, {})[lv] = {"n": len(rs), "feasible": sum(r["feasible"] for r in rs), "beats": sum(r["feasible"] and r["vs_best36"] is not None and r["vs_best36"] < 0 for r in rs),
                   "ties": sum(r["feasible"] and r["vs_best36"] == 0 for r in rs),
                   "worse": sum((not r["feasible"]) or (r["vs_best36"] or 0) > 0 for r in rs), "unfinished": sum(r["latency"] is None for r in rs),
                   "geomean_ratio": round(g, 3), "evaluations": round(sum(r["evaluations"] for r in rs) / len(rs), 2),
                   "routes": round(sum(r["routes"] for r in rs) / len(rs), 2)}
    out += ["", "| 方法 | 資訊 | 可繞 | 比 36 組最佳快／打平／慢（不可繞算慢） | 延遲 / 36 組最佳（幾何平均；不可繞以不加 pragma 計） | 平均評估 | 平均真實繞線 |", "|---|---|---:|---|---:|---:|---:|"]
    for ag, lv, a in [(ag, lv, a) for ag, d in agg.items() for lv, a in d.items()]:
        out.append(f"| {short(ag)} | {lv} | {a['feasible']}/{a['n']} | {a['beats']}／{a['ties']}／{a['worse']} | {a['geomean_ratio']} | {a['evaluations']} | {a['routes']} |")
    agree = sum(p["pred_routable"] == p["true_routable"] for p in pairs)
    out += ["", f"RouteVision 在 Agent／搜尋送去真實繞線的 {len(pairs)} 個設計上：「可不可繞」判斷一致 {agree}/{len(pairs)}。", "",
            "| 模型 | kernel | 預測熱點 | 真實熱點 | 真實可繞 |", "|---|---|---:|---:|:-:|"]
    for p in pairs:
        out.append(f"| {short(p['agent'])} | {NAMES.get(p['kernel'], p['kernel'])} | {p['pred_hot']} | {p['true_hot']} | {'✓' if p['true_routable'] else '✗'} |")
    out += ["", "交出的設計：", ""]
    for r in rows:
        out.append(f"- {short(r['agent'])} / {NAMES.get(r['kernel'], r['kernel'])} / {r['level']}：延遲 {r['latency']}，util {r['util']}，`{'; '.join(r['directives']) or '（無）'}`")
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "live_summary.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    save_json({"sessions": rows, "by_agent": agg, "pred_vs_true": pairs, "unique_new_designs": len(new_keys)}, RESULTS / "live_summary.json", indent=1)
    print("\n".join(out))
    groups_report(rows)


# ---------------------------------------------------------------------------------------------- experiment groups
def groups_report(rows, ref_group="D", n_boot=4000, seed=0):
    """Final-workflow experiment (five-group experiment §5) -> results/live_groups.md / .json.

    1st: routable submissions made by the agent itself (auto-submitted ones are listed apart).
    2nd: latency / best-of-36, paired by (kernel, repeat) against group D; a failure is capped at the worst successful
         latency of that kernel over all groups; bootstrap over repeats within each kernel -> 95% CI of D/X.
    3rd: real routes during the iterations (the route that confirms the submitted design is not counted)."""
    import random
    import statistics as st
    G = [r for r in rows if r.get("group")]
    if not G:
        return
    groups = sorted({r["group"] for r in G})
    cap = {}
    for k in {r["kernel"] for r in G}:
        ok = [r["latency"] / r["best36"] for r in G if r["kernel"] == k and r["feasible"]]
        cap[k] = max(ok) if ok else max(r["base"] / r["best36"] for r in G if r["kernel"] == k)
    score = lambda r: math.log(r["latency"] / r["best36"]) if r["feasible"] else math.log(cap[r["kernel"]])
    by = {(r["group"], r["kernel"], r["rep"]): r for r in G}
    out = ["# 最終 workflow 實驗（各組比較）", "",
           "| 組 | n | Agent 自己交卷且可繞 | 系統自動交卷 | 延遲 ÷ 36 組（幾何平均，失敗以該 kernel 最差成功值計） | 只算成功的 | 迭代中真實繞線 | 每次評估的繞線 | 評估 | 虛擬時間（分） | 輸入 token |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    summ = {}
    for g in groups:
        rs = [r for r in G if r["group"] == g]
        ok = [r for r in rs if r["feasible"]]
        own = sum(r["feasible"] and not r["auto"] for r in rs)
        summ[g] = {"n": len(rs), "own_feasible": own, "auto": sum(r["auto"] for r in rs),
                   "geo_capped": round(math.exp(st.mean(score(r) for r in rs)), 3),
                   "geo_success": round(math.exp(st.mean(math.log(r["latency"] / r["best36"]) for r in ok)), 3) if ok else None,
                   "iter_routes": round(st.mean(r["iter_routes"] for r in rs), 2),
                   "routes_per_eval": round(st.mean(r["routes"] / max(1, r["evaluations"]) for r in rs), 2),
                   "evaluations": round(st.mean(r["evaluations"] for r in rs), 2),
                   "vtime": round(st.mean(r["vtime_min"] for r in rs if r["vtime_min"] is not None), 1) if any(r["vtime_min"] is not None for r in rs) else None,
                   "tok_in": round(st.mean(r["tok_in"] for r in rs if r["tok_in"]) / 1000) if any(r["tok_in"] for r in rs) else None}
        a = summ[g]
        out.append(f"| {g} | {a['n']} | {own}/{a['n']} | {a['auto']} | {a['geo_capped']} | {a['geo_success']} | {a['iter_routes']} | "
                   f"{a['routes_per_eval']} | {a['evaluations']} | {a['vtime']} | {a['tok_in']}k |")
    rng = random.Random(seed)
    cmp_ = {}
    if ref_group in groups:
        out += ["", f"## {ref_group} 和各組配對比較（依 kernel × 重複配對；比值 < 1 = {ref_group} 較快）", "",
                "| 對照組 | 配對數 | 延遲比 D/X（失敗封頂） | 95% 信賴區間 | 只算兩邊都成功的配對 | 迭代繞線差 D−X（平均） |", "|---|---:|---:|---|---:|---:|"]
        for g in groups:
            if g == ref_group:
                continue
            per_k = {}
            for (gg, k, rep), r in by.items():
                if gg == ref_group and (g, k, rep) in by:
                    x = by[(g, k, rep)]
                    per_k.setdefault(k, []).append((score(r) - score(x), r["iter_routes"] - x["iter_routes"],
                                                    (math.log(r["latency"] / x["latency"]) if r["feasible"] and x["feasible"] else None)))
            pairs = [p for v in per_k.values() for p in v]
            if not pairs:
                continue
            mean_d = st.mean(p[0] for p in pairs)
            boots = []
            for _ in range(n_boot):
                smp = [p[0] for v in per_k.values() for p in (rng.choice(v) for _ in v)]
                boots.append(st.mean(smp))
            boots.sort()
            lo, hi = math.exp(boots[int(0.025 * n_boot)]), math.exp(boots[int(0.975 * n_boot) - 1])
            succ = [p[2] for p in pairs if p[2] is not None]
            cmp_[g] = {"pairs": len(pairs), "ratio": round(math.exp(mean_d), 3), "ci95": [round(lo, 3), round(hi, 3)],
                       "ratio_success_only": round(math.exp(st.mean(succ)), 3) if succ else None, "n_success_pairs": len(succ),
                       "iter_route_diff": round(st.mean(p[1] for p in pairs), 2),
                       "verdict": "D 較好" if hi < 1.0 else ("D 不輸" if hi < 1.10 else "無法判定 / D 可能較差")}
            c = cmp_[g]
            out.append(f"| {g} | {c['pairs']} | {c['ratio']} | {c['ci95'][0]}–{c['ci95'][1]}（{c['verdict']}） | "
                       f"{c['ratio_success_only']}（{c['n_success_pairs']} 對） | {c['iter_route_diff']:+} |")
        out += ["", "D 同時和 4 組比較（多重比較），信賴區間只當參考。"]
    out += ["", "## 每個 kernel 的延遲中位數（÷ 36 組；失敗以封頂值計）", "", "| 組 | " + " | ".join(NAMES[k] for k in ORDER if k in cap) + " |",
            "|---|" + "---:|" * len([k for k in ORDER if k in cap])]
    for g in groups:
        cells = []
        for k in [k for k in ORDER if k in cap]:
            v = [math.exp(score(r)) for r in G if r["group"] == g and r["kernel"] == k]
            nf = sum(not r["feasible"] for r in G if r["group"] == g and r["kernel"] == k)
            cells.append(f"{st.median(v):.2f}" + (f"（{nf} 失敗）" if nf else "") if v else "-")
        out.append(f"| {g} | " + " | ".join(cells) + " |")
    (RESULTS / "live_groups.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    save_json({"groups": summ, "vs_" + ref_group: cmp_, "cap": cap}, RESULTS / "live_groups.json", indent=1)
    print("\n".join(out))


if __name__ == "__main__":
    main()
