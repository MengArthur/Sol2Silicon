"""Prompt rules, Skill and compact tool output for the real closed loop (live.py / run_live.py).

The 36-configuration helpers in assist.py assume a fixed list of pragma sets; these are written for an agent that
writes its own directives. Experiment groups (see five-group experiment):

  A  hls       no helpers                 LLM with the HLS report only
  B  rv_trace  no helpers                 + RouteVision prediction (with the confidence gate) + tracing
  C  hls       skill + compact            Skill and compact output, no RouteVision
  E  rv        skill + compact            no tracing
  D  rv_trace  skill + compact            the candidate final workflow
"""
from common import MAX_HOT

GROUPS = {"A": ("hls", ()), "B": ("rv_trace", ()), "C": ("hls", ("skill", "compact")),
          "E": ("rv", ("skill", "compact")), "D": ("rv_trace", ("skill", "compact"))}
GATE_HOT = 5            # predicted hot patches from which a design is treated as congested (if the models agree)


# ---------------------------------------------------------------------------------------------- prompt rules
def explore_rules(level):
    """Use the whole budget (every group). Rule 8 accepts a confident RouteVision 'congested' as a reason to stop."""
    pred = level != "hls"
    stop = "確認它更慢、真實不可繞或流程失敗" + ("，或 RouteVision 預測會塞而且模型意見一致（disagree 為 0）" if pred else "")
    return ("\n\n額外規則（探索）：\n"
            "6. 評估額度（evaluate 次數上限）是給你探索用的，提早停止不會加分；目標是在額度內找到延遲真正最低、而且真實可繞的設計。\n"
            "7. 還有額度時，不要因為「看起來已經到下限」就停。先想清楚那是不是只是目前迴圈結構的下限：\n"
            "   例如外層迴圈 II=1 時延遲約等於迭代次數，但還可以展開外層迴圈並配合陣列分割，一次處理好幾筆；也可以調整 util。\n"
            f"8. 至少要試過比目前最好設計更激進的方向，而且{stop}，才可以停止；\n"
            "   finish 的理由要寫出你試過哪些更激進的方向、結果如何，以及為什麼不再嘗試。\n"
            "9. 太激進的設計可能流程逾時或塞住，流程失敗也算一次評估，所以要逐步加大，不要一次跳到最大。\n"
            "10. 交出前要用 real_route 確認那個設計真實可繞。\n"
            "11. 每次工具回傳都有剩餘的評估次數和剩餘時間（分鐘）；時間快到時系統會拒絕新的評估，要留時間給最後的 real_route 和 finish。")


def skill_text(level):
    """Fixed optimisation procedure for an agent that writes its own directives (no kernel-specific answers)."""
    pred, tr = level != "hls", level == "rv_trace"
    t = ["", "", "【優化流程 Skill】",
         "1. 第一次 evaluate 不加 pragma、util 0.65，從 loops 找出延遲最大的迴圈（瓶頸）。",
         "2. 對瓶頸迴圈 pipeline -II 1；II 上不去或 warn 顯示記憶體埠不足時，對它讀寫的陣列做 cyclic 分割，因數和 unroll 一致。",
         "3. 逐步加大：unroll 2→4→8 或展開外層迴圈，一次加大一級，變快才保留；瓶頸換到別的迴圈就對新瓶頸重複。"]
    if pred:
        back = "照 trace 指到的陣列或迴圈調小那裡的分割或 unroll，或把 util 降到 0.55" if tr else "調小最近加大的分割或 unroll，或把 util 降到 0.55"
        t += ["4. 迭代中要不要真實繞線，由 rv 那一行決定（disagree = 模型意見不一致的格數）：",
              f"   - disagree 為 0 且 hot ≥ {GATE_HOT}：相信預測會塞，不要繞，退一步：{back}。",
              f"   - disagree 為 0 且 hot ≤ {MAX_HOT}：相信預測可繞，繼續往下改，不必繞。",
              "   - disagree 大於 0：預測不確定，先 real_route 確認，再決定要不要往這個方向疊加。"]
    else:
        t += ["4. 迭代中要不要真實繞線：cells 暴增、或加大後延遲改善變小時，先 real_route 確認可繞，再往下疊加。"]
    t += ["5. 只對「比目前已確認可繞的最快設計更快」的設計做 real_route。",
          "6. 每次回傳的 rank 是已評估設計依延遲由低到高排好的清單（含預測與真實繞線結果），照它決定下一步。",
          "7. 剩餘次數或時間快用完時停止加大；交卷前，交出的設計一定要 real_route 確認可繞；不可繞就換 rank 中下一個最快的再確認。"]
    return "\n".join(t)


# ---------------------------------------------------------------------------------------------- compact output
def ranking(designs, evaluated, routed, level):
    out = []
    ok = [d for d in evaluated if not designs[d].get("failed") and designs[d].get("latency")]
    for did in sorted(ok, key=lambda i: designs[i]["latency"]):
        d = designs[did]
        s = f"{did} {d['latency']}"
        if level != "hls" and d.get("pred"):
            s += f" 預測{d['pred']['hot']}"
        if did in routed and d.get("true"):
            s += " ✓可繞" if d["true"]["routable"] else " ✗不可繞"
        out.append(s)
    return " < ".join(out) or "-"


def loops_line(loops, n=8):
    rows = sorted((l for l in loops if l.get("latency") is not None), key=lambda l: -l["latency"])[:n]
    return " | ".join(f"{l['loop']} {l.get('trip')}×→{l['latency']}" + (f" II{l['II']}" if l.get("II") else "") for l in rows) or "-"


def trace_line(tr, n=3):
    if not isinstance(tr, dict) or not tr.get("locations"):
        return "-"
    locs = [l for l in tr["locations"] if l["share"] >= 0.01][:n] or tr["locations"][:1]
    s = "; ".join(f"L{l['line']} {l['name'] if l['kind'] != 'line' else ''}".replace("  ", " ").strip() + f" {l['share']:.0%}" for l in locs)
    return s + f"（追到 {tr.get('traced_share', 0):.0%}）"


def compact_eval(r, rank=None):
    """r is the full evaluate result of live.py; errors pass through unchanged."""
    if "error" in r:
        return r
    h = r["hls"]
    out = {"d": r["design"], "lat": h.get("latency"), "cells": r.get("cells"), "DSP": h.get("DSP"),
           "剩": f"{r['evaluations_left']} 次・{r['time_left_min']} 分", "loops": loops_line(r.get("loops", []))}
    if r.get("hls_warnings"):
        out["warn"] = r["hls_warnings"][0][:140] + (f"（另 {len(r['hls_warnings']) - 1} 則）" if len(r["hls_warnings"]) > 1 else "")
    rv = r.get("routevision")
    if rv:
        out["rv"] = (f"hot {rv['predicted_hot_patches']} near {rv['patches_near_threshold_0.5_0.6']} "
                     f"disagree {rv.get('models_disagree_patches', '-')} max {rv['max_patch_util']:.2f}")
    if "hotspot_trace" in r:
        out["trace"] = trace_line(r["hotspot_trace"])
    if rank is not None:
        out["rank"] = rank
    return out


def compact_route(r, rank=None):
    if "error" in r:
        return r
    out = {"d": r["design"], "routable": r["routable"], "hot": r["true_hot_patches"], "overflow": r["overflow"],
           "剩": f"{r['time_left_min']} 分"}
    if rank is not None:
        out["rank"] = rank
    return out


SYNTAX = ("directive（一行一個，F=頂層函式，L=迴圈 label，A=陣列）：set_directive_pipeline [-II n] F/L；"
          "set_directive_unroll [-factor n] F/L（無 factor=完全展開）；"
          "set_directive_array_partition|array_reshape -type cyclic|block|complete [-factor n] [-dim d] F A；"
          "set_directive_loop_flatten|loop_merge F/L；set_directive_inline F；set_directive_dataflow F；空清單=不加 pragma。")


def compact_task(t, level, max_eval, budget_min):
    rules = [f"evaluate 真跑 HLS→合成→擺放，最多 {max_eval} 次（重複設定不計次）；real_route 真跑 global route；finish 交出 evaluate 過的設計。",
             f"可繞 = 無 overflow 且 64 格中熱點(≥0.6) ≤ {MAX_HOT}；計分只看真實結果。",
             f"util 0.55–0.85（越高越容易塞）；時間上限約 {budget_min} 分。"]
    if level != "hls":
        rules.append("rv = 預測熱點/接近門檻格/模型分歧格(disagree)/最大值，預測可能有誤。")
    if level == "rv_trace":
        rules.append("trace = 預測熱點對應的 C 行與比例，括號是溯源追到的比例。")
    src = "\n".join(l.split("|", 1)[0].strip() + "|" + l.split("|", 1)[1].rstrip().replace("    ", " ")
                    for l in t["c_source"].split("\n") if "|" in l and l.split("|", 1)[1].strip())
    return {"objective": t["objective"], "rules": rules, "syntax": SYNTAX, "top": t["top_function"],
            "loops": " ".join(f"{k}(L{v.replace('第 ', '').replace(' 行', '')})" for k, v in t["loop_labels"].items()),
            "arrays": "; ".join(t["arrays"].values()), "c": src}
