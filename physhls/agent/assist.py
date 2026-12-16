"""Token-level helpers for the agent (no fine-tuning): Skills, RAG and compact tool output.

  skill    a fixed decision procedure appended to the agent's prompt (like a Claude Code "skill")
  skill4   the final procedure (skill4_text, only the rule of the task) + a ranking helper in every result;
           skill / skill2 / skill3 are earlier versions kept for comparison
  skill3   the third version (see SKILL3)
  skill2   the second version (see SKILL2)
  rag2     revised retrieval: decision-oriented lessons + LOKO calibration of RouteVision by predicted-hotspot
           bin (rv levels) or 10 nearest past designs (hls level, where the agent has nothing else)
  rag      retrieval from an experience base built ONLY from the other kernels (leave-one-kernel-out, so the
           agent never sees the true routing results of the kernel it is optimising):
             - get_task gets a few short lessons (how often RouteVision's "0 / 1-4 / >4 hot" was right, which
               placement utilisation tends to route, ...)
             - evaluate gets the k most similar past designs and how many of them really routed
  compact  minimal tool output: no 8x8 maps, one-line RouteVision / trace summary, short rules
The session log always keeps the full result, so the web viewer replays these runs like any other.
"""
import math
import statistics as st

import numpy as np

from common import MAX_HOT, routable
from env import db

ASSISTS = ("skill", "skill2", "skill3", "skill4", "rag", "rag2", "compact")

# v2. v1 made the agent stop at the first routable design it verified (often a slow one) and threw away
# designs with > 4 predicted hotspots, although RouteVision over-predicts on some kernels. v2 encodes the
# procedure an engineer would follow: evaluations are cheap (1), routing is expensive (5), only the TRUE
# routing result is scored, so scan the fast candidates first, then verify top-down by latency and use the
# prediction only to order / skip, relative to the other candidates of the same kernel.
SKILL2 = """
【優化流程 Skill v2】
1. 使用率先只用 0.65（越低越容易繞）。用 evaluate 掃描 0.65 下平行度高的 pragma（完全分割、pipeline、展開較大者），跳過明顯慢的（base、不分割）；evaluate 便宜（成本 1），可用到 7–8 次。延遲以 evaluate 的結果為準，不要只憑名字猜。
2. 把評估過的設計依延遲由低到高排序。
3. 有 RouteVision 預測時，用「相對」而不是絕對門檻：RouteVision 在某些 kernel 會整體高估，預測 5–12 個熱點仍常可繞；只有預測熱點遠高於其他候選（例如 > 20）才跳過。預測熱點少、接近門檻少、模型沒分歧 → 較有把握。
4. 沒有繞線次數上限時：從最快的開始 real_route，不可繞就換下一個較慢的，第一個可繞的就是答案（它是已評估設計中最快的可繞設計），交出它。
5. 真實繞線只能 1 次時：在最快的 3–4 個候選中，選「延遲夠低且預測最乾淨」的去繞；可繞就交出。不可繞時，交出比它慢、但預測最乾淨（熱點 0、接近門檻少、無分歧）的最快設計。
6. 交出前確認：沒有比它更快、還沒驗證、也沒被明顯排除的候選；若還能繞線就先驗證那個。
"""

# v3 (final). v2 still (a) skipped the unmodified base design, which is the optimum of FFT, contradicting its
# own "do not judge latency by name"; (b) assumed more partitioning is faster, so the agent never evaluated
# edgecls' fastest design; (c) with one routing allowed always routed the cleanest prediction, not the fastest.
SKILL3 = """
【優化流程 Skill】
1. 使用率先只用 0.65（越低越容易繞）。
2. 掃描：用 evaluate 涵蓋 0.65 下「每一類」pragma，包含 base（不加 pragma 的基準版有時就是最快的可繞設計）；只差分割方式的變體也要各試一個，分割越多不一定越快。evaluate 便宜（成本 1），7–8 次都可以用。延遲以 evaluate 的結果為準，不要憑名字猜。
3. 排序：把評估過的設計依延遲由低到高排好。
4. 預測用「相對」比較：RouteVision 在部分 kernel 會整體高估、在部分 kernel 會漏報；只有預測熱點遠高於其他候選（例如 > 20）才跳過，預測 5–12 仍常可繞。
5. 沒有繞線次數上限：從最快的開始 real_route，不可繞就換下一個較慢的；第一個可繞的就是答案，交出它。
6. 繞線只能 1 次：若最快的候選預測不極端（≤ 12）、而且比預測最乾淨的候選快 1.5 倍以上，就把繞線用在最快的；否則用在最乾淨的。不可繞時，交出比它慢、預測最乾淨（熱點 0、接近門檻少、無分歧）的最快設計。
7. 交出前確認：沒有比它更快、還沒驗證、也沒被明顯排除的候選；還能繞線就先驗證那個。
"""

# v4 (final). v3 put the "no routing limit" and "one routing" rules in one text; Haiku mixed them up (routed
# once and stopped in tasks without a limit) and mis-sorted candidates by latency. v4 (a) gives the agent only
# the rule of its own task and (b) adds a ranking helper: every evaluate / real_route result carries the
# evaluated designs sorted by latency with their prediction and verification status.
def skill4_text(level, max_routes):
    pred = level != "hls"
    t = ["【優化流程 Skill】",
         "1. 使用率先只用 0.65（越低越容易繞）。",
         "2. 掃描：evaluate 涵蓋 0.65 下每一類 pragma（包含 base；只差分割方式的變體也各試一個，分割越多不一定越快），"
         "7–8 次都可以用。延遲以 evaluate 的結果為準，不要憑名字猜。",
         "3. 每次 evaluate／real_route 都會附上 ranking：已評估設計依延遲由低到高排好，含預測熱點與真實繞線結果。照 ranking 決定，不要自己重排。"]
    if pred:
        t.append("4. 預測只用來排除極端的設計（預測熱點 > 20）。RouteVision 在部分 kernel 會整體高估（預測 5–20 仍常可繞），也會漏報。")
    if max_routes is None:
        t.append(f"{5 if pred else 4}. 本題真實繞線沒有次數上限：照 ranking 從最快、未排除的設計開始 real_route；"
                 "不可繞就驗證下一個；第一個可繞的就交出。不要略過比它快、還沒驗證的設計。")
    elif pred:
        t.append("5. 本題真實繞線只能 1 次：若 ranking 中最快的未排除設計比「預測最乾淨（熱點 0–1、無分歧）的最快設計」快 1.5 倍以上，"
                 "就繞最快的；否則繞最乾淨的。可繞就交出；不可繞就交出 ranking 中比它慢、預測最乾淨的最快設計（不用再繞）。")
    else:
        t.append("4. 本題真實繞線只能 1 次：繞 ranking 中最快的設計；可繞就交出，不可繞就交出 ranking 中下一個較快、cell 數沒有暴增的設計。")
    return "\n" + "\n".join(t) + "\n"


def ranking(designs_by_id, evaluated, routed, level):
    """The evaluated designs sorted by latency, with prediction and verification status (one line)."""
    out = []
    for did in sorted(evaluated, key=lambda i: designs_by_id[i]["hls"]["latency"] or 10 ** 9):
        d = designs_by_id[did]
        s = f"{did} {d['hls']['latency']}"
        if level != "hls":
            s += f" 預測{d['pred']['hot']}"
        if did in routed:
            s += " ✓可繞" if routable(d["true"]) else " ✗不可繞"
        out.append(s)
    return " < ".join(out)


SKILL = """
【優化流程 Skill：照這個流程做，可省下評估與真實繞線】
A. 先看 get_task：列出候選 pragma，依「平行度越高延遲越低、但越容易塞」排出由快到慢的順序；同一組 pragma，擺放使用率越低（0.65）越不容易塞。
B. 評估：先 evaluate 最快的 2–3 個候選（優先 0.65），不要一開始就把 8 次評估用完。
C. 有 RouteVision 預測時，依風險分三級：
   - 預測熱點 > 4 → 幾乎一定塞，直接放棄這組，不要繞線。
   - 預測熱點 0–4、且接近門檻的格數少、模型沒有分歧 → 低風險。
   - 預測熱點 0–4，但接近門檻很多或模型有分歧 → 中風險，預測可能漏報。
   沒有預測時，cell 數相對基準版暴增、或完全分割／大量展開的設定視為中高風險。
D. 真實繞線只花在「目前最快、且風險最低」的候選上；可行就停止並交出，不可行就換下一個較保守的候選。
E. 真實繞線有次數上限時：把唯一的一次留給最有把握的候選（低風險優先於最快）；交出沒驗證的設計時，只選低風險的。
F. 交出前確認：所選設定已 evaluate；最好有真實繞線證明可行。
"""


# ---------------------------------------------------------------- experience base (other kernels only)
def _base_cells(designs):
    b = [d["cells"] for d in designs if d["pragma"] == "base" and d["cells"]]
    return min(b) if b else min(d["cells"] for d in designs if d["cells"])


def _base_lat(designs):
    b = [d["hls"]["latency"] for d in designs if d["pragma"] == "base" and d["hls"]["latency"]]
    return min(b) if b else max(d["hls"]["latency"] for d in designs if d["hls"]["latency"])


def _feat(d, designs, with_pred):
    f = [d["util"] * 4, math.log2(max(d["cells"], 1) / _base_cells(designs)),
         math.log2(max(d["hls"]["latency"] or 1, 1) / _base_lat(designs)) / 2]
    if with_pred:
        p = d["pred"]
        f += [min(p["hot"], 20) / 4, p["near"] / 10, p.get("uncertainty", {}).get("uncertain_patches", 0) / 3, p["max"] * 5]
    return np.array(f, np.float32)


def _cases(exclude):
    out = []
    for kn, k in db()["kernels"].items():
        if kn == exclude:
            continue
        for d in k["designs"]:
            out.append((kn, d, k["designs"]))
    return out


def lessons(kernel, level):
    """Short, kernel-independent lessons retrieved from the other kernels' finished designs."""
    cs = _cases(kernel)
    rate = lambda xs: f"{sum(routable(d['true']) for d in xs)}/{len(xs)}" if xs else "-"
    out = []
    for u in sorted({d["util"] for _, d, _ in cs}):
        out.append(f"其他 kernel 在使用率 {u}：可繞 {rate([d for _, d, _ in cs if d['util'] == u])}")
    by_k = {}
    for kn, d, ds in cs:
        by_k.setdefault(kn, ds)
    fastest_ok = []
    for kn, ds in by_k.items():
        ok = [d for d in ds if routable(d["true"])]
        if ok:
            fastest_ok.append(min(ok, key=lambda d: d["hls"]["latency"])["util"])
    out.append(f"其他 {len(by_k)} 個 kernel 的最佳可繞設計，使用率分別是 {sorted(fastest_ok)}")
    lat_rank = []
    for kn, ds in by_k.items():
        top = sorted(ds, key=lambda d: d["hls"]["latency"])[:3]
        lat_rank += top
    out.append(f"其他 kernel 延遲最低的 3 個設定中，可繞 {rate(lat_rank)}（最快的常常塞）")
    if level != "hls":
        ds = [d for _, d, _ in cs]
        h0 = [d for d in ds if d["pred"]["hot"] == 0]
        h0u = [d for d in h0 if d["pred"].get("uncertainty", {}).get("uncertain_patches", 0) > 0 or d["pred"]["near"] >= 10]
        out += [f"RouteVision 預測 0 熱點 → 實際可繞 {rate(h0)}；其中有模型分歧或接近門檻 ≥ 10 格的 → 可繞 {rate(h0u)}",
                f"預測 1–{MAX_HOT} 熱點 → 可繞 {rate([d for d in ds if 1 <= d['pred']['hot'] <= MAX_HOT])}",
                f"預測 > {MAX_HOT} 熱點 → 可繞 {rate([d for d in ds if d['pred']['hot'] > MAX_HOT])}"]
    return out


def similar(kernel, design, level, k=5):
    """k nearest designs of the OTHER kernels (same information the agent has) and their true outcome."""
    designs = db()["kernels"][kernel]["designs"]
    with_pred = level != "hls"
    q = _feat(design, designs, with_pred)
    cs = [(float(np.linalg.norm(_feat(d, ds, with_pred) - q)), kn, d) for kn, d, ds in _cases(kernel)]
    cs.sort(key=lambda x: x[0])
    top = cs[:k]
    ok = sum(routable(d["true"]) for _, _, d in top)
    ex = []
    for _, kn, d in top[:2]:
        s = f"{kn}/{d['id']}"
        if with_pred:
            s += f" 預測熱點{d['pred']['hot']}"
        s += f" → 真實熱點{d['true']['hot']}（{'可繞' if routable(d['true']) else '不可繞'}）"
        ex.append(s)
    return {"similar_past_designs_routable": f"{ok}/{k}", "examples": ex}


# ---------------------------------------------------------------- RAG v2 (leave-one-kernel-out)
BINS = [(0, 0), (1, 4), (5, 12), (13, 30), (31, 10 ** 6)]


def _bin(h):
    return next(f"{a}" if a == b else (f"{a}-{b}" if b < 10 ** 6 else f">{a - 1}") for a, b in BINS if a <= h <= b)


def lessons2(kernel, level):
    cs = _cases(kernel)
    by_k = {}
    for kn, d, ds in cs:
        by_k.setdefault(kn, ds)
    rate = lambda xs: f"{sum(routable(d['true']) for d in xs)}/{len(xs)}" if xs else "-"
    best = {}
    for kn, ds in by_k.items():
        ok = [d for d in ds if routable(d["true"])]
        if ok:
            best[kn] = (min(ok, key=lambda d: d["hls"]["latency"]), ds)
    out = [f"其他 kernel 各使用率的可繞比例：" + "，".join(f"{u} → {rate([d for _, d, _ in cs if d['util'] == u])}"
                                               for u in sorted({d['util'] for _, d, _ in cs})),
           f"其他 {len(best)} 個 kernel 的最佳可繞設計，使用率是 {sorted(b['util'] for b, _ in best.values())}"]
    sp, rk = [], []
    for kn, (b, ds) in best.items():
        base = [d["hls"]["latency"] for d in ds if d["pragma"] == "base"]
        if base:
            sp.append(base[0] / b["hls"]["latency"])
        lats = sorted({d["hls"]["latency"] for d in ds if d["util"] == b["util"]})
        rk.append(lats.index(b["hls"]["latency"]) + 1)
    out.append(f"最佳可繞設計比基準版快 {min(sp):.0f}–{max(sp):.0f} 倍（中位數 {st.median(sp):.0f} 倍）；"
               f"在同使用率的設計中是延遲第 {sorted(rk)} 快 → 最快的幾個值得先驗證，不要太早停在慢的設計")
    if level != "hls":
        ds = [d for _, d, _ in cs]
        out.append("RouteVision 預測熱點數 → 其他 kernel 實際可繞比例：" + "，".join(
            f"{_bin(a)} → {rate([d for d in ds if a <= d['pred']['hot'] <= b])}" for a, b in BINS))
        out.append(f"其他 kernel 最佳可繞設計的預測熱點分別是 {sorted(b['pred']['hot'] for b, _ in best.values())}"
                   "（RouteVision 在部分 kernel 會整體高估，要和同 kernel 的其他候選比較）")
    return out


def info2(kernel, design, level, k=10):
    """Per-design retrieved evidence from the other kernels."""
    if level != "hls":
        h = design["pred"]["hot"]
        a, b = next(x for x in BINS if x[0] <= h <= x[1])
        xs = [d for _, d, _ in _cases(kernel) if a <= d["pred"]["hot"] <= b]
        return f"預測 {_bin(h)} 熱點的過去設計可繞 {sum(routable(d['true']) for d in xs)}/{len(xs)}"
    designs = db()["kernels"][kernel]["designs"]
    cs = _cases(kernel)
    X = np.array([_feat(d, ds, False) for _, d, ds in cs])
    mu, sd = X.mean(0), X.std(0) + 1e-6
    q = (_feat(design, designs, False) - mu) / sd
    idx = np.argsort(np.linalg.norm((X - mu) / sd - q, axis=1))[:k]
    return f"最相似的 {k} 個過去設計可繞 {sum(routable(cs[i][1]['true']) for i in idx)}/{k}"


# ---------------------------------------------------------------- compact output
def trace_line(tr, n=2):
    if not isinstance(tr, dict) or not tr.get("locations"):
        return "-"
    locs = [l for l in tr["locations"] if l["share"] >= 0.01][:n] or tr["locations"][:1]
    return "; ".join(f"L{l['line']} {l['name'] if l['kind'] != 'line' else ''}".strip() + f" {l['share']:.0%}" for l in locs)


def compact_eval(r):
    out = {"d": r["design"], "lat": r["hls"]["latency"], "cells": r["cells"], "DSP": r["hls"].get("DSP"),
           "left": r["evaluations_left"]}
    rv = r.get("routevision")
    if rv:
        out["rv"] = (f"hot {rv['predicted_hot_patches']} near {rv['patches_near_threshold_0.5_0.6']} "
                     f"disagree {rv.get('models_disagree_patches', '-')} max {rv['max_patch_util']:.2f}")
    if "hotspot_trace" in r:
        out["trace"] = trace_line(r["hotspot_trace"])
    if "ranking" in r:
        out["ranking"] = r["ranking"]
    if "experience" in r:
        e = r["experience"]
        if isinstance(e, str):
            out["past"] = e
        else:
            out["similar"] = e["similar_past_designs_routable"]
    return out


def compact_route(r):
    out = {"d": r["design"], "routable": r["routable"], "hot": r["true_hot_patches"], "overflow": r["overflow"]}
    if "ranking" in r:
        out["ranking"] = r["ranking"]
    return out


def compact_task(t, level, max_eval, max_routes):
    rules = [f"evaluate 成本1，最多{max_eval}次；real_route 成本5，只能對 evaluate 過的；finish 交出 evaluate 過的設定。",
             f"可繞 = 無 overflow 且 64 格中熱點(≥0.6) ≤ {MAX_HOT}。"]
    if level != "hls":
        rules.append("rv = 預測熱點/接近門檻格/模型分歧格/最大值，可能有誤。")
    if level == "rv_trace":
        rules.append("trace = 預測熱點對應的 C 行與比例。")
    if max_routes is not None:
        rules.append(f"real_route 最多 {max_routes} 次。")
    src = "\n".join(f"{n.strip()}|{c[1:].rstrip().replace('    ', ' ')}" for n, c in
                    (l.split("|", 1) for l in t["c_source"].split("\n")) if c.strip())
    out = {"objective": t["objective"], "rules": rules, "utils": t["utilizations"],
           "pragmas": {k: "; ".join(v) for k, v in t["pragma_sets"].items()}, "c": src}
    if "lessons" in t:
        out["lessons"] = t["lessons"]
    return out
