"""The optimisation environment the agent acts in: one kernel, one objective, one information level.

Every configuration in the design space has already been through the real flow (Vitis HLS -> Yosys ->
OpenROAD placement + global route), so a tool call returns the stored result of that flow instantly while the
session is charged the nominal cost of running it (COST in common.py). What the agent may see is controlled
by the information level, so the three levels differ only in information, never in the designs:
  hls       evaluate -> HLS report + cell count;                 real_route -> true congestion
  rv        evaluate -> + RouteVision predicted congestion map;   real_route -> true congestion
  rv_trace  evaluate -> + predicted hotspots traced to C lines;   real_route -> true congestion
Every call is logged with the agent's stated reason, so a session can be replayed round by round.
"""
import time
import uuid

from common import (COST, DB, LEVELS, MAX_HOT, OBJECTIVES, SESSIONS, load_json, objective_text, oracle, regret,
                    routable, save_json, score)

_DB = None


def db():
    global _DB
    if _DB is None:
        _DB = load_json(DB / "designs.json")
    return _DB


def grid(p):
    return "\n".join(" ".join(f"{v:.2f}" for v in row) for row in p)


class Session:
    def __init__(self, kernel, level="rv_trace", objective="min_latency", objective_text_override=None,
                 max_evaluations=8, agent="unknown", tag="", sid=None, out_dir=SESSIONS, assist=()):
        k = db()["kernels"].get(kernel)
        if k is None:
            raise ValueError(f"unknown kernel {kernel}; available: {sorted(db()['kernels'])}")
        if level not in LEVELS:
            raise ValueError(f"level must be one of {list(LEVELS)}")
        if objective not in OBJECTIVES and objective != "custom":
            raise ValueError(f"objective must be one of {list(OBJECTIVES)} or 'custom'")
        self.kernel, self.k, self.level, self.objective = kernel, k, level, objective
        self.assist = sorted(set(assist or ()))
        self.designs = {d["id"]: d for d in k["designs"]}
        self.text = objective_text_override or objective_text(objective, k["designs"])
        self.max_routes = OBJECTIVES.get(objective, {}).get("max_routes")
        self.max_evaluations = max_evaluations
        self.sid = sid or time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
        self.path = out_dir / f"{self.sid}.json"
        self.state = {"session": self.sid, "kernel": kernel, "level": level, "level_text": LEVELS[level],
                      "objective": objective, "objective_text": self.text, "agent": agent, "tag": tag,
                      "assist": self.assist,
                      "max_evaluations": max_evaluations, "max_routes": self.max_routes,
                      "started": time.strftime("%Y-%m-%d %H:%M:%S"), "steps": [], "evaluated": [], "routed": [],
                      "cost": 0, "finished": None}
        self._save()

    # ------------------------------------------------------------------ helpers
    def _save(self):
        save_json(self.state, self.path, indent=1)

    def _log(self, tool, args, rationale, result, cost=0):
        self.state["cost"] += cost
        self.state["steps"].append({"step": len(self.state["steps"]) + 1, "time": time.strftime("%H:%M:%S"),
                                    "tool": tool, "args": args, "rationale": rationale, "result": result,
                                    "cost": cost, "cost_total": self.state["cost"]})
        self._save()
        return result

    def _design(self, pragma, util):
        did = f"{pragma}@{round(float(util) * 100)}"
        d = self.designs.get(did)
        if d is None:
            raise ValueError(f"no design {did}; pragma must be one of {sorted({x['pragma'] for x in self.designs.values()})}"
                             f" and util one of {sorted({x['util'] for x in self.designs.values()})}")
        return d

    # ------------------------------------------------------------------ tools
    def task(self):
        pragmas = {}
        for d in self.designs.values():
            pragmas.setdefault(d["pragma"], d["directives"] or ["(no directives: Vitis defaults)"])
        src = "\n".join(f"{i:3d}| {l}" for i, l in enumerate(self.k["source"].splitlines(), 1))
        rules = [f"每次 evaluate 會跑 HLS + 合成 + 擺放（成本 {COST['evaluate']}），最多 {self.max_evaluations} 次。",
                 f"real_route 會跑真實繞線（成本 {COST['real_route']}），回傳真實壅塞；只能對 evaluate 過的設定使用。",
                 "完成時呼叫 finish，選定一個 evaluate 過的設定並說明理由；之後不能再呼叫工具。",
                 f"「真實繞線可行」= 沒有 overflow，且 8×8 共 64 個區塊中真實使用率 ≥ 0.6 的熱點區塊不超過 {MAX_HOT} 個。"]
        if self.level != "hls":
            rules.append("RouteVision 的預測是估計值，可能有誤；models_disagree_patches 是幾個模型意見不一致、"
                         "可能落在熱點門檻兩側的區塊數（有這項時）。")
        if self.max_routes is not None:
            rules.append(f"本次 real_route 最多只能用 {self.max_routes} 次。")
        t = {"kernel": self.kernel, "objective": self.text, "information_level": LEVELS[self.level],
             "rules": rules, "utilizations": sorted({d["util"] for d in self.designs.values()}),
             "pragma_sets": pragmas, "c_source": src}
        if "rag" in self.assist or "rag2" in self.assist:
            import assist
            t["lessons"] = (assist.lessons2 if "rag2" in self.assist else assist.lessons)(self.kernel, self.level)
        if "compact" in self.assist:
            import assist
            return assist.compact_task(t, self.level, self.max_evaluations, self.max_routes)
        return t

    def evaluate(self, pragma, util, rationale=""):
        if self.state["finished"]:
            return {"error": "session already finished"}
        d = self._design(pragma, util)
        if d["id"] not in self.state["evaluated"] and len(self.state["evaluated"]) >= self.max_evaluations:
            return self._log("evaluate", {"pragma": pragma, "util": util}, rationale,
                             {"error": f"evaluation budget used up ({self.max_evaluations}); call finish"})
        cost = 0 if d["id"] in self.state["evaluated"] else COST["evaluate"]
        if cost:
            self.state["evaluated"].append(d["id"])
        r = {"design": d["id"], "hls": d["hls"], "cells": d["cells"], "area_um2": d["area_um2"],
             "evaluations_left": self.max_evaluations - len(self.state["evaluated"])}
        if self.level in ("rv", "rv_trace"):
            p = d["pred"]
            r["routevision"] = {"predicted_hot_patches": p["hot"], "patches_near_threshold_0.5_0.6": p["near"],
                                "max_patch_util": p["max"], "util_map_8x8": grid(p["patches"])}
            if "uncertainty" in p:              # confidence gate: several RouteVision models disagree here
                r["routevision"]["models_disagree_patches"] = p["uncertainty"]["uncertain_patches"]
                r["routevision"]["max_patch_std_across_models"] = p["uncertainty"]["max_patch_std"]
        if self.level == "rv_trace":
            tr = d.get("trace", {}).get("pred")
            r["hotspot_trace"] = tr if tr else "（這個設定沒有溯源資料）"
        if "rag2" in self.assist:
            import assist
            r["experience"] = assist.info2(self.kernel, d, self.level)
        elif "rag" in self.assist:
            import assist
            r["experience"] = assist.similar(self.kernel, d, self.level)
        if "skill4" in self.assist:
            import assist
            r["ranking"] = assist.ranking(self.designs, self.state["evaluated"], self.state["routed"], self.level)
        self._log("evaluate", {"pragma": pragma, "util": util}, rationale, r, cost)
        if "compact" in self.assist:
            import assist
            return assist.compact_eval(r)
        return r

    def real_route(self, pragma, util, rationale=""):
        if self.state["finished"]:
            return {"error": "session already finished"}
        d = self._design(pragma, util)
        if d["id"] not in self.state["evaluated"]:
            return self._log("real_route", {"pragma": pragma, "util": util}, rationale,
                             {"error": "evaluate this design first"})
        if self.max_routes is not None and len(self.state["routed"]) >= self.max_routes and d["id"] not in self.state["routed"]:
            return self._log("real_route", {"pragma": pragma, "util": util}, rationale,
                             {"error": f"real_route budget used up ({self.max_routes})"})
        cost = 0 if d["id"] in self.state["routed"] else COST["real_route"]
        if cost:
            self.state["routed"].append(d["id"])
        t = d["true"]
        r = {"design": d["id"], "routable": routable(t), "true_hot_patches": t["hot"], "overflow": t["overflow"],
             "max_patch_util": t["max"], "usage_pct": t["usage_pct"], "util_map_8x8": grid(t["patches"])}
        if "skill4" in self.assist:
            import assist
            r["ranking"] = assist.ranking(self.designs, self.state["evaluated"], self.state["routed"], self.level)
        self._log("real_route", {"pragma": pragma, "util": util}, rationale, r, cost)
        if "compact" in self.assist:
            import assist
            return assist.compact_route(r)
        return r

    def finish(self, pragma, util, reason=""):
        if self.state["finished"]:
            return {"error": "session already finished"}
        d = self._design(pragma, util)
        if d["id"] not in self.state["evaluated"]:
            return self._log("finish", {"pragma": pragma, "util": util}, reason, {"error": "finish with an evaluated design"})
        fin = {"design": d["id"], "reason": reason, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        if self.objective in OBJECTIVES:
            ok, val, _ = score(self.objective, d, self.k["designs"])
            best = oracle(self.objective, self.k["designs"])
            _, bval, _ = score(self.objective, best, self.k["designs"])
            fin.update(feasible=ok, value=val, oracle=best["id"], oracle_value=bval,
                       regret=regret(self.objective, val, bval) if ok else None,
                       verified=d["id"] in self.state["routed"])
        self.state["finished"] = fin
        self._log("finish", {"pragma": pragma, "util": util}, reason, {"accepted": d["id"]})
        return {"accepted": d["id"], "message": "已記錄最終設定，本次優化結束。"}
