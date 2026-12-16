"""Non-LLM search baselines for the real closed loop (live.py): same tools, same budget, same scoring as the agents.

The search WRITES its own directives from the C source (it does not pick from the 36 fixed configurations):
  knobs   every labelled loop: none | pipeline II=1 | pipeline + unroll 2/4/8 | unroll 2/4/8/16 | full unroll
          (pruned only when pipelining / unrolling would replicate more than MAX_WORK loop bodies)
  arrays  partitions are DERIVED from the loop knobs (the usual rule): a dimension indexed by loops that run k-way in
          parallel is partitioned cyclic k, or complete when k >= its size
  util    explore at UTIL (0.65, the base setting); a design that turns out congested may be re-run at 0.55

Methods
  greedy  bottleneck-guided coordinate descent (AutoDSE-style): start from no directives; each step, in the loop nest
          with the largest HLS latency, apply the least aggressive escalation not tried yet; keep it only if the
          latency drops (policy rv: and RouteVision predicts <= MAX_HOT hot patches)
  random  uniform random configurations (seeded)
Routing / submit policy (both methods): keep RESERVE evaluations for re-runs at 0.55; route candidates fastest first
(policy rv: the predicted-routable ones first), at most MAX_ROUTES real routes; submit the first truly routable one.

    python physhls/agent/search_baseline.py --kernels gemm hist fft stencil fir edgecls --methods greedy random --seeds 3 --parallel 4
    LIVE_FAKE=1 python physhls/agent/search_baseline.py --kernels gemm --methods greedy --policies rv     # plumbing test on a PC
Sessions go to physhls/agent/sessions_live/ with agent = search/greedy or search/random/s<seed>; level = hls or rv.
"""
import argparse
import itertools
import random
import re
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import KERNELS, MAX_HOT                                   # noqa: E402
from live import LIVE_SESSIONS, UTIL_RANGE, LiveSession, hls_report, key_of, source_facts, validate   # noqa: E402

MAX_WORK = 256      # at most this many copies of a loop body from one pipeline / unroll
UTIL, UTIL_LOW = 0.65, UTIL_RANGE[0]
RESERVE = 2         # evaluations kept for re-running a congested design at UTIL_LOW
MAX_ROUTES = 3


# ---------------------------------------------------------------------------------------------- C source analysis
def _macros(kernel):
    text = (KERNELS / f"{kernel}.cpp").read_text()
    files = [text] + [(KERNELS / h).read_text() for h in re.findall(r'#include\s+"([^"]+)"', text) if (KERNELS / h).exists()]
    m = {}
    for t in files:
        for name, val in re.findall(r"^[ \t]*#define[ \t]+(\w+)[ \t]+(.+?)[ \t\r]*$", t, re.M):
            m[name] = val
    return m


def _eval(expr, macros):
    e = str(expr)
    for _ in range(6):
        e = re.sub(r"\b[A-Za-z_]\w*\b", lambda m: f"({macros[m.group(0)]})" if m.group(0) in macros else m.group(0), e)
    e = e.replace("/", "//")
    return int(eval(e, {"__builtins__": {}}))


def _match(t, i, open_, close):
    depth = 0
    for j in range(i, len(t)):
        if t[j] == open_:
            depth += 1
        elif t[j] == close:
            depth -= 1
            if depth == 0:
                return j
    return len(t) - 1


def _stmt_end(t, i):
    """End offset (exclusive) of the C statement starting at or after offset i."""
    while i < len(t) and t[i].isspace():
        i += 1
    if t.startswith("{", i):
        return _match(t, i, "{", "}") + 1
    m = re.match(r"(\w+)\s*:(?!:)", t[i:])
    if m and m.group(1) not in ("default",):
        return _stmt_end(t, i + m.end())
    if re.match(r"(for|while|if)\b", t[i:]):
        p = t.index("(", i)
        return _stmt_end(t, _match(t, p, "(", ")") + 1)
    return t.index(";", i) + 1


def _accesses(body, arrays):
    """[(array, offset, [set of identifiers per dimension])] for every indexed use of a known array."""
    out = []
    for name in arrays:
        for m in re.finditer(rf"\b{name}\s*\[", body):
            i, dims = m.end() - 1, []
            while i < len(body) and body[i] == "[":
                j = _match(body, i, "[", "]")
                dims.append(set(re.findall(r"\b[A-Za-z_]\w*\b", body[i + 1:j])))
                i = j + 1
                while i < len(body) and body[i] == " ":
                    i += 1
            out.append((name, m.start(), dims))
    return out


def analyse(kernel):
    """Loops (label, var, trip, parent, children, body span) and array accesses of the top function."""
    f = source_facts(kernel)
    t = (KERNELS / f"{kernel}.cpp").read_text()
    mac = _macros(kernel)
    loops = {}
    for m in re.finditer(r"\b(\w+)\s*:\s*\n\s*for\s*\(", t):
        lab = m.group(1)
        if lab not in f["labels"]:
            continue
        p = t.index("(", m.end() - 1)
        q = _match(t, p, "(", ")")
        h = re.match(r"\s*int\s+(\w+)\s*=\s*([^;]+);\s*\w+\s*(<=|<|>=|>)\s*([^;]+);", t[p + 1:q])
        a, b = _eval(h.group(2), mac), _eval(h.group(4), mac)
        trip = {"<": b - a, "<=": b - a + 1, ">": a - b, ">=": a - b + 1}[h.group(3)]
        loops[lab] = {"var": h.group(1), "trip": max(1, trip), "span": (q + 1, _stmt_end(t, q + 1)), "start": m.start()}
    for lab, L in loops.items():
        enclosing = [o for o, O in loops.items() if o != lab and O["span"][0] <= L["start"] < O["span"][1]]
        L["parent"] = max(enclosing, key=lambda o: loops[o]["start"]) if enclosing else None
        L["ancestors"] = enclosing
    for lab, L in loops.items():
        L["children"] = [c for c, C in loops.items() if C["parent"] == lab]

    def work(lab):          # loop bodies replicated when `lab` is pipelined (all inner loops fully unrolled)
        ch = loops[lab]["children"]
        return sum(loops[c]["trip"] * work(c) for c in ch) if ch else 1
    for lab in loops:
        loops[lab]["work"] = work(lab)
    sizes = {}
    for a, info in f["arrays"].items():
        sizes[a] = [_eval(x, mac) for x in re.findall(r"\[([^\]]+)\]", info["decl"])]
    acc = [(a, off, dims, [o for o, O in loops.items() if O["span"][0] <= off < O["span"][1]])
           for a, off, dims in _accesses(t, list(f["arrays"]))]
    return {"top": f["top"], "loops": loops, "sizes": sizes, "accesses": acc}


# ---------------------------------------------------------------------------------------------- configuration space
def options(L):
    o = ["none"]
    if L["work"] <= MAX_WORK:
        o.append("pipe")
        o += [f"pipe_u{k}" for k in (2, 4, 8) if k < L["trip"] and k * L["work"] <= MAX_WORK]
    o += [f"u{k}" for k in (2, 4, 8, 16) if k < L["trip"] and k <= MAX_WORK]
    if L["trip"] * L["work"] <= MAX_WORK:
        o.append("ufull")
    return o


def parallel(opt, L):
    """How many copies of the loop body run at once because of this loop's own option."""
    if opt.startswith("pipe_u") or (opt.startswith("u") and opt != "ufull"):
        return int(opt.split("u")[-1])
    return L["trip"] if opt == "ufull" else 1


def canonical(cfg, A):
    """Drop options of loops inside a pipelined loop (Vitis unrolls them fully anyway)."""
    out = {}
    for lab, opt in cfg.items():
        if opt == "none":
            continue
        if any(cfg.get(a, "none").startswith("pipe") for a in A["loops"][lab]["ancestors"]):
            continue
        out[lab] = opt
    return out


def directives(cfg, A):
    top, loops, lines = A["top"], A["loops"], []
    for lab in sorted(cfg, key=lambda l: loops[l]["start"]):
        opt = cfg[lab]
        if opt == "ufull":
            lines.append(f"set_directive_unroll {top}/{lab}")
        elif opt.startswith("u"):
            lines.append(f"set_directive_unroll -factor {opt[1:]} {top}/{lab}")
        if opt.startswith("pipe_u"):
            lines.append(f"set_directive_unroll -factor {opt[6:]} {top}/{lab}")
        if opt.startswith("pipe"):
            lines.append(f"set_directive_pipeline -II 1 {top}/{lab}")
    # derived array partitions: product of the parallelism of the loops whose variable indexes that dimension
    need = {}
    for arr, _, dims, enclosing in A["accesses"]:
        for d, ids in enumerate(dims, 1):
            par = 1
            for lab in enclosing:
                L = loops[lab]
                if L["var"] not in ids:
                    continue
                if any(cfg.get(a, "none").startswith("pipe") for a in L["ancestors"]):
                    par *= L["trip"]                     # fully unrolled inside a pipeline
                else:
                    par *= parallel(cfg.get(lab, "none"), L)
            if par > 1:
                need[(arr, d)] = max(need.get((arr, d), 1), par)
    for arr in sorted({a for a, _ in need}):
        dims = A["sizes"][arr]
        full = [d for d in range(1, len(dims) + 1) if need.get((arr, d), 1) >= dims[d - 1]]
        if len(dims) > 1 and len(full) == len(dims):          # every dimension complete -> one line, -dim 0
            lines.append(f"set_directive_array_partition -type complete -dim 0 {top} {arr}")
            continue
        for d in range(1, len(dims) + 1):
            par = need.get((arr, d), 1)
            if d in full:
                lines.append(f"set_directive_array_partition -type complete -dim {d} {top} {arr}")
            elif par > 1:
                lines.append(f"set_directive_array_partition -type cyclic -factor {min(par, 256)} -dim {d} {top} {arr}")
    return lines


def describe(cfg):
    return "、".join(f"{l}:{o}" for l, o in cfg.items()) or "不加任何 directive"


# ---------------------------------------------------------------------------------------------- search
class Search:
    def __init__(self, kernel, method, policy, seed=0, max_eval=12, sid=None, out_dir=LIVE_SESSIONS):
        self.A = analyse(kernel)
        self.kernel, self.method, self.policy, self.seed = kernel, method, policy, seed
        agent = f"search/{method}" + (f"/s{seed}" if method == "random" else "")
        self.S = LiveSession(kernel, "rv" if policy == "rv" else "hls", max_evaluations=max_eval, agent=agent,
                             tag=f"{method}-{policy}-s{seed}", sid=sid, out_dir=out_dir)
        self.S.state["baseline"] = {"method": method, "policy": policy, "seed": seed, "max_work": MAX_WORK,
                                    "util": UTIL, "reserve": RESERVE, "max_routes": MAX_ROUTES}
        self.res = {}        # design id -> evaluate result (successful ones)
        self.cfg_of = {}     # design id -> cfg

    def left(self):
        return self.S.max_evaluations - len(self.S.state["evaluated"])

    def evaluate(self, cfg, util, why):
        lines = directives(cfg, self.A)
        clean, err = validate(self.kernel, lines)
        if err:
            return None
        r = self.S.evaluate(clean, util, why)
        if "error" in r or not (r.get("hls") or {}).get("latency"):
            return None
        self.res[r["design"]], self.cfg_of[r["design"]] = r, cfg
        return r

    def ok_pred(self, r):
        return self.policy != "rv" or r["routevision"]["predicted_hot_patches"] <= MAX_HOT

    # -- greedy
    def greedy(self):
        cur = {}
        r = self.evaluate(cur, UTIL, "起點：不加任何 directive（Vitis 預設）。")
        tried = {key_of(self.kernel, directives(cur, self.A), UTIL)}
        loops = self.A["loops"]
        nxt = {"none": ["pipe", "u2"], "pipe": ["pipe_u2"], "pipe_u2": ["pipe_u4"], "pipe_u4": ["pipe_u8"],
               "u2": ["u4"], "u4": ["u8"], "u8": ["u16"], "u16": ["ufull"]}
        while r and self.left() > RESERVE:
            _, rep = hls_report(Path(self.S.state["designs"][r["design"]]["run"]), limit=None)   # every loop
            lat = {}
            for x in rep:                                   # flattened loops are reported as outer_inner
                for lab in loops:
                    if x["loop"] == lab or x["loop"].startswith(lab + "_"):
                        lat[lab] = max(lat.get(lab, 0), x.get("latency") or 0)

            def root(l):
                while loops[l]["parent"]:
                    l = loops[l]["parent"]
                return l
            moves = []
            for lab, L in loops.items():
                if any(cur.get(a, "none").startswith("pipe") for a in L["ancestors"]):
                    continue
                for o in nxt.get(cur.get(lab, "none"), []) + (["ufull"] if cur.get(lab, "none") == "none" else []):
                    if o not in options(L):
                        continue
                    cfg = canonical(dict(cur, **{lab: o}), self.A)
                    k = key_of(self.kernel, directives(cfg, self.A), UTIL)
                    if k in tried:
                        continue
                    aggressive = L["work"] * max(1, parallel(o, L)) if o.startswith("pipe") else parallel(o, L)
                    moves.append((-lat.get(root(lab), 0), aggressive, -lat.get(lab, 0), lab, o, cfg, k))
            if not moves:
                break
            moves.sort(key=lambda m: m[:3])
            _, _, _, lab, o, cfg, k = moves[0]
            tried.add(k)
            why = (f"瓶頸：迴圈巢 {root(lab)} 佔 {lat.get(root(lab), 0)} cycles；在其中選最溫和、還沒試過的加強："
                   f"{lab} → {o}（目前 {describe(cur)}；目前延遲 {r['hls']['latency']}）。")
            new = self.evaluate(cfg, UTIL, why)
            if new and new["hls"]["latency"] < r["hls"]["latency"] and self.ok_pred(new):
                cur, r = cfg, new
            # otherwise keep cur and try the next move
        self.route_and_finish()

    # -- random
    def random(self):
        rng = random.Random(f"{self.kernel}-{self.seed}")
        loops, seen = self.A["loops"], set()
        attempts = 0
        while self.left() > RESERVE and attempts < 500:
            attempts += 1
            cfg = canonical({lab: rng.choice(options(L)) for lab, L in loops.items()}, self.A)
            lines = directives(cfg, self.A)
            k = key_of(self.kernel, lines, UTIL)
            if k in seen or validate(self.kernel, lines)[1]:
                continue
            seen.add(k)
            self.evaluate(cfg, UTIL, f"隨機抽樣（seed {self.seed}）：{describe(cfg)}。")
        self.route_and_finish()

    # -- shared routing / submit policy
    def route_and_finish(self):
        order = sorted(self.res, key=lambda d: (not self.ok_pred(self.res[d]), self.res[d]["hls"]["latency"]))
        routes, i = 0, 0
        while i < len(order) and routes < MAX_ROUTES:
            d = order[i]
            i += 1
            r = self.res[d]
            why = (f"真實繞線確認：目前還沒確認的設計中延遲最低（{r['hls']['latency']} cycles）"
                   + (f"，RouteVision 預測 {r['routevision']['predicted_hot_patches']} 個熱點" if "routevision" in r else "") + "。")
            t = self.S.real_route(d, why)
            routes += 1
            if t.get("routable"):
                self.S.finish(d, f"第一個真實可繞線、且延遲最低的候選：{d}（{r['hls']['latency']} cycles）。")
                return
            if "error" not in t and r["util"] > UTIL_LOW and self.left() > 0:
                low = self.evaluate(self.cfg_of[d], UTIL_LOW, f"{d} 在 util {r['util']} 真實會塞（{t.get('true_hot_patches')} 個熱點），"
                                                             f"同樣 directive 改用 util {UTIL_LOW}（晶片放大）再試。")
                if low:
                    order.insert(i, low["design"])
        # nothing verified: submit the design least likely to congest (fewest cells), unverified
        if self.res:
            d = min(self.res, key=lambda d: (not self.ok_pred(self.res[d]), self.res[d].get("cells") or 1e12))
            self.S.finish(d, f"{MAX_ROUTES} 次真實繞線內沒找到可繞的設計；交出 cell 數最少的 {d}（未驗證）。")


def one(kernel, method, policy, seed, max_eval, out_dir=LIVE_SESSIONS):
    sid = time.strftime("%m%d_%H%M%S_") + uuid.uuid4().hex[:4]
    s = Search(kernel, method, policy, seed, max_eval, sid, out_dir)
    t0 = time.time()
    try:
        getattr(s, method)()
    except Exception as e:          # a broken flow must not stop the batch
        s.S.state["error"] = f"{type(e).__name__}: {e}"
        s.S._save()
    s.S.state["wall_seconds"] = round(time.time() - t0)
    s.S._save()
    f = s.S.state.get("finished") or {}
    print(f"{time.strftime('%H:%M:%S')} {kernel:8s} {method:6s} s{seed} {policy:3s} -> latency {f.get('latency')} "
          f"feasible {f.get('feasible')} vs36 {f.get('vs_best_of_36')} evals {f.get('evaluations')} routes {f.get('routes')} "
          f"flow {round(s.S.state['flow_seconds'] / 60, 1)} min  [{sid}]{'  ERROR ' + s.S.state['error'] if s.S.state.get('error') else ''}",
          flush=True)
    return sid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernels", nargs="+", default=["gemm", "hist", "fft", "stencil", "fir", "edgecls"])
    ap.add_argument("--methods", nargs="+", default=["greedy", "random"], choices=["greedy", "random"])
    ap.add_argument("--policies", nargs="+", default=["hls", "rv"], choices=["hls", "rv"])
    ap.add_argument("--seeds", type=int, default=3, help="random-search seeds")
    ap.add_argument("--seed-list", type=int, nargs="+", help="run only these random seeds (re-running failed sessions)")
    ap.add_argument("--max-eval", type=int, default=12)
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--out", default=str(LIVE_SESSIONS), help="session folder (default sessions_live)")
    ap.add_argument("--show", action="store_true", help="print the knobs and a few derived directive sets, run nothing")
    a = ap.parse_args()
    if a.show:
        for k in a.kernels:
            A = analyse(k)
            n = 1
            for L in A["loops"].values():
                n *= len(options(L))
            print(f"== {k}: {len(A['loops'])} loops, {n:,} raw knob combinations")
            for lab, L in A["loops"].items():
                print(f"   {lab:10s} trip {L['trip']:4d} parent {str(L['parent']):10s} work {L['work']:5d} options {options(L)}")
            cfg = {lab: "pipe" for lab, L in A["loops"].items() if L["work"] <= MAX_WORK}
            print("   e.g. pipeline everywhere allowed ->", directives(canonical(cfg, A), A))
        return
    Path(a.out).mkdir(parents=True, exist_ok=True)
    jobs = []
    for m in a.methods:                         # greedy first: one session per kernel/policy, most informative
        for seed in ((a.seed_list or range(a.seeds)) if m == "random" else [0]):
            for k, p in itertools.product(a.kernels, a.policies):
                jobs.append((k, m, p, seed))
    print(f"{len(jobs)} search sessions, parallel {a.parallel}", flush=True)
    with ThreadPoolExecutor(a.parallel) as ex:
        list(ex.map(lambda j: one(*j, a.max_eval, a.out), jobs))


if __name__ == "__main__":
    main()
